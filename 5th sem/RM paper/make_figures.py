from pathlib import Path
import json
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve

root = Path(__file__).resolve().parent
out = root / 'analysis'
d = pd.read_csv(out / 'source_test_predictions.csv')
r = json.loads((out / 'source_experiment_results.json').read_text())['results']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
colors = {'xgb_core':'#6A8EA1','xgb_history':'#315A73','xgb_risk_diagnostic':'#C65D3A',
          'logistic_history':'#8E9D69','forest_history':'#B78C54'}
labels = {'xgb_core':'XGBoost core','xgb_history':'XGBoost + past behavior',
          'xgb_risk_diagnostic':'XGBoost + label-rule fields (diagnostic)',
          'logistic_history':'Logistic + past behavior','forest_history':'Random forest + past behavior'}

fig, ax = plt.subplots(figsize=(7.2,3.2),dpi=180)
for k in ['logistic_history','forest_history','xgb_core','xgb_history','xgb_risk_diagnostic']:
    p, rec, _ = precision_recall_curve(d.is_fraud,d[k])
    ax.plot(rec,p,color=colors[k],lw=2 if k.startswith('xgb') else 1.4,
            label=f"{labels[k]}  AP {r[k]['test']['average_precision']:.3f}")
ax.axhline(d.is_fraud.mean(),color='#777',ls='--',lw=1,label=f"Prevalence {d.is_fraud.mean():.3f}")
ax.set(xlabel='Recall',ylabel='Precision',xlim=(0,1),ylim=(0,0.24))
ax.grid(alpha=.15)
ax.legend(frameon=False,loc='upper right',fontsize=8)
fig.tight_layout()
fig.savefig(out/'figure_1_precision_recall.png',bbox_inches='tight')
plt.close(fig)

names=['XGB core','XGB + history','XGB + label-rule fields']
keys=['xgb_core','xgb_history','xgb_risk_diagnostic']
fig,ax=plt.subplots(figsize=(7.2,3.9),dpi=180)
vals=[r[k]['test']['top5_fraud'] for k in keys]
bars=ax.bar(names,vals,color=[colors[k] for k in keys],width=.58)
for bar,v in zip(bars,vals):
    ax.text(bar.get_x()+bar.get_width()/2,v+.5,f'{v}/124',ha='center',va='bottom',fontweight='bold')
ax.set(ylabel='Fraud labels in the 150 highest risk alerts',ylim=(0,28))
ax.grid(axis='y',alpha=.15)
ax.set_axisbelow(True)
fig.text(.01,.005,'Test set: 3,000 transactions; 124 fraud-labelled. Review capacity: 5% (150 alerts).',fontsize=8,color='#444')
fig.tight_layout(rect=[0,.04,1,1])
fig.savefig(out/'figure_2_review_capacity.png',bbox_inches='tight')
plt.close(fig)
