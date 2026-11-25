# UPI fraud research: reproducibility package

This package accompanies **Testing What a Synthetic UPI Fraud Detector Learns from Transaction and Behavioral Signals** (18 November 2026).

## Data and provenance

`data/source_transactions.csv` is the 20,000-row synthetic `transactions.csv` from `iamgokulchowdary/UPI-Fraud-Detection-System` on GitHub. Its Git blob SHA-1 is `1acf1d37abf4868696a65de6115499bd731b3d4c`. The repository describes the data as synthetic and CC0. No real UPI transaction or bank data are included.

## Reproduce the experiment

Use Python 3.13.1 with pandas 2.3.3, NumPy 2.4.6, scikit-learn 1.8.0, XGBoost 3.1.3, and Matplotlib. From the extracted package directory:

```sh
python run_final_experiment.py
python make_figures.py
```

The first command creates `analysis/source_experiment_results.json` and `analysis/source_test_predictions.csv`; the second creates the two paper figures. Training time varies by machine, but model predictions and reported ranking results should be reproducible with the fixed random seed. The scripts use a 70/15/15 chronological split and select the F1 threshold on validation data only.

## Interpretation

The `xgb_risk_diagnostic` model intentionally includes fields named by the source repository as inputs to its synthetic label rule. It is a test of dependence on that rule, **not** an independently validated fraud detector. The data cannot establish real-world fraud prevention, operational latency, or a novel commercial product.
