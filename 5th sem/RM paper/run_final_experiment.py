"""Chronological, label-mechanism-aware benchmark for the supplied UPI study.

Source CSV: GitHub blob 1acf1d37abf4868696a65de6115499bd731b3d4c
in iamgokulchowdary/UPI-Fraud-Detection-System (synthetic transactions).
No post-outcome fields or fraud labels enter any predictor. Risk-derived
features are deliberately included in one *diagnostic* model only.
"""
from __future__ import annotations

import json
import time
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)
df = pd.read_csv(ROOT / "data" / "source_transactions.csv", parse_dates=["timestamp"])
df = df.sort_values(["timestamp", "transaction_id"], kind="mergesort").reset_index(drop=True)
assert len(df) == 20_000 and int(df.is_fraud.sum()) == 763
assert df.transaction_id.is_unique and (df.amount > 0).all()

# Current-row values plus *strictly past* behavioral summaries. If multiple
# transactions have the same timestamp, the stable transaction_id tie-break
# defines the simulated arrival order. No fraud labels or post-transaction
# balance/status are used.
senders: dict[str, deque] = {}
receivers: dict[str, deque] = {}
last_sender: dict[str, pd.Timestamp] = {}
prior_sum: dict[str, float] = {}
prior_n: dict[str, int] = {}
seen_pairs: set[tuple[str, str]] = set()
history = []
for row in df.itertuples(index=False):
    s = senders.setdefault(row.user_id, deque())
    r = receivers.setdefault(row.receiver_id, deque())
    cutoff = row.timestamp - pd.Timedelta(hours=24)
    while s and s[0][0] < cutoff:
        s.popleft()
    while r and r[0][0] < cutoff:
        r.popleft()
    previous = last_sender.get(row.user_id)
    past_mean = prior_sum.get(row.user_id, 0.0) / prior_n[row.user_id] if row.user_id in prior_n else np.nan
    history.append((len(s), sum(v for _, v in s), len(r),
                    (row.timestamp - previous).total_seconds() / 60 if previous is not None else np.nan,
                    past_mean, int((row.user_id, row.receiver_id) in seen_pairs)))
    s.append((row.timestamp, row.amount))
    r.append((row.timestamp, row.amount))
    last_sender[row.user_id] = row.timestamp
    prior_sum[row.user_id] = prior_sum.get(row.user_id, 0.0) + row.amount
    prior_n[row.user_id] = prior_n.get(row.user_id, 0) + 1
    seen_pairs.add((row.user_id, row.receiver_id))

hist_cols = ["sender_count_24h", "sender_amount_24h", "receiver_count_24h",
             "sender_minutes_since_prior", "sender_prior_mean", "known_sender_receiver"]
df[hist_cols] = pd.DataFrame(history, columns=hist_cols)
df["log_amount"] = np.log1p(df.amount)
df["hour_sin"] = np.sin(2 * np.pi * df.timestamp.dt.hour / 24)
df["hour_cos"] = np.cos(2 * np.pi * df.timestamp.dt.hour / 24)
df["weekend"] = df.timestamp.dt.dayofweek.ge(5).astype(int)

core_num = ["log_amount", "hour_sin", "hour_cos", "weekend"]
core_cat = ["receiver_type", "transaction_type", "payment_app", "device_type", "user_city_tier"]
hist_num = core_num + hist_cols
risk_num = hist_num + ["new_device_flag", "ip_location_mismatch", "failed_attempts_last_24h",
                       "transaction_velocity", "amount_deviation_score", "is_night_transaction"]
risk_cat = core_cat + ["user_kyc_status"]

def preprocess(nums, cats):
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)),
                          ("scale", StandardScaler())]), nums),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cats),
    ])

def model(kind, nums, cats, pos_weight):
    if kind == "logistic":
        estimator = LogisticRegression(max_iter=1500, class_weight="balanced", random_state=42)
    elif kind == "forest":
        estimator = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                           class_weight="balanced_subsample", random_state=42, n_jobs=-1)
    else:
        estimator = XGBClassifier(n_estimators=220, max_depth=3, learning_rate=.05,
                                  subsample=.9, colsample_bytree=.9, reg_lambda=3,
                                  scale_pos_weight=pos_weight, objective="binary:logistic",
                                  eval_metric="logloss", random_state=42, n_jobs=4)
    return Pipeline([("prep", preprocess(nums, cats)), ("model", estimator)])

def metric(y, p, threshold):
    yp = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, yp, labels=[0, 1]).ravel()
    k = max(1, int(round(.05 * len(y))))
    top = np.argsort(-p, kind="mergesort")[:k]
    top_tp = int(np.asarray(y)[top].sum())
    return {"n": int(len(y)), "fraud": int(np.sum(y)),
            "average_precision": float(average_precision_score(y, p)),
            "roc_auc": float(roc_auc_score(y, p)),
            "brier": float(brier_score_loss(y, p)),
            "threshold": float(threshold),
            "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
            "precision": float(precision_score(y, yp, zero_division=0)),
            "recall": float(recall_score(y, yp, zero_division=0)),
            "f1": float(f1_score(y, yp, zero_division=0)),
            "fpr": float(fp / (fp + tn)),
            "top5_reviewed": k, "top5_fraud": top_tp,
            "top5_precision": top_tp / k,
            "top5_recall": top_tp / int(np.sum(y))}

a, b = 14_000, 17_000
train, val, test = df.iloc[:a], df.iloc[a:b], df.iloc[b:]
pos_weight = float((train.is_fraud == 0).sum() / train.is_fraud.sum())
specs = {
    "logistic_history": ("logistic", hist_num, core_cat),
    "forest_history": ("forest", hist_num, core_cat),
    "xgb_core": ("xgb", core_num, core_cat),
    "xgb_history": ("xgb", hist_num, core_cat),
    "xgb_risk_diagnostic": ("xgb", risk_num, risk_cat),
}
results = {}
preds = test[["transaction_id", "timestamp", "is_fraud", "amount"]].copy()
for name, (kind, nums, cats) in specs.items():
    cols = nums + cats
    pipe = model(kind, nums, cats, pos_weight)
    start = time.perf_counter()
    pipe.fit(train[cols], train.is_fraud)
    training_seconds = time.perf_counter() - start
    pv = pipe.predict_proba(val[cols])[:, 1]
    # Set threshold entirely on validation set by F1, with deterministic
    # tie-breaking toward the higher threshold.
    thresholds = np.unique(pv)
    f1s = np.array([f1_score(val.is_fraud, pv >= t, zero_division=0) for t in thresholds])
    threshold = float(thresholds[np.flatnonzero(f1s == f1s.max())[-1]])
    start = time.perf_counter()
    pt = pipe.predict_proba(test[cols])[:, 1]
    batch_seconds = time.perf_counter() - start
    results[name] = {"train_seconds": training_seconds, "test_batch_seconds": batch_seconds,
                     "validation": metric(val.is_fraud, pv, threshold),
                     "test": metric(test.is_fraud, pt, threshold)}
    preds[name] = pt

audit = {
    "rows": int(len(df)), "fraud": int(df.is_fraud.sum()),
    "date_range": [str(df.timestamp.min()), str(df.timestamp.max())],
    "duplicates": int(df.transaction_id.duplicated().sum()),
    "negative_supplied_recency": int(df.time_since_last_txn_min.lt(0).sum()),
    "missing_supplied_recency": int(df.time_since_last_txn_min.isna().sum()),
    "missing_velocity": int(df.transaction_velocity.isna().sum()),
    "missing_deviation": int(df.amount_deviation_score.isna().sum()),
    "splits": {name: {"n": len(part), "fraud": int(part.is_fraud.sum()),
                      "first": str(part.timestamp.min()), "last": str(part.timestamp.max())}
               for name, part in (("train", train), ("validation", val), ("test", test))},
    "user_count": int(df.user_id.nunique()),
    "receiver_count": int(df.receiver_id.nunique()),
    "direct_signal_fraud_rate": {
        name: {str(k): {"n": int(len(g)), "fraud": int(g.is_fraud.sum()), "rate": float(g.is_fraud.mean())}
               for k, g in df.groupby(name)}
        for name in ("new_device_flag", "ip_location_mismatch", "is_night_transaction")},
}

preds.to_csv(OUT / "source_test_predictions.csv", index=False)
with (OUT / "source_experiment_results.json").open("w") as f:
    json.dump({"audit": audit, "results": results}, f, indent=2)
print(json.dumps({"audit": audit, "test_results": {k: v["test"] for k, v in results.items()}}, indent=2))
