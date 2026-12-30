"""Local models. Only the fictional training corpus is shared across accounts."""
from functools import lru_cache
from pathlib import Path
import csv
import re
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]

@lru_cache(maxsize=1)
def classifier():
    with (ROOT/'data'/'training.csv').open(encoding='utf8') as f:
        examples=list(csv.DictReader(f))
    model=make_pipeline(TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True),
                        LogisticRegression(C=8,max_iter=400,random_state=7))
    return model.fit([x['merchant'] for x in examples],[x['category'] for x in examples])

def predict(merchant):
    model=classifier()
    probabilities=model.predict_proba([merchant])[0]
    best=probabilities.argmax()
    score=float(probabilities[best])
    if score < .52:
        return 'Uncategorised',round(score,3)
    return str(model.classes_[best]),round(score,3)

def analyze(rows, month):
    debits=[r for r in rows if r['type']=='debit' and (not month or r['date'][:7]<=month)]
    result={'series':[], 'forecast':None,'outliers':[], 'count':len(debits),'leader':None}
    if not debits:
        return result
    frame=pd.DataFrame(debits)
    frame['period']=frame.date.str[:7]
    totals=frame.groupby('period').amount_paise.sum().sort_index()
    end=pd.Period(month or totals.index[-1],freq='M')
    series=[{'month':str(end-i),'amount':int(totals[str(end-i)]) if str(end-i) in totals else None}
            for i in reversed(range(6))]
    result['series']=series
    latest=[p['amount'] for p in series[-3:]]
    if None not in latest and end.year<9999:
        estimate=(sum(n*w for n,w in zip(latest,[1,2,3]))+3)//6
        result['forecast']={'month':str(end+1),'amount':estimate}
    current=frame[frame.period==month] if month else frame
    if len(current):
        cats=current.groupby('category').amount_paise.sum()
        result['leader']={'category':str(cats.idxmax()),'amount':int(cats.max()),'percent':round(100*float(cats.max())/float(cats.sum()),1)}
    if len(frame)>=20:
        medians=frame.groupby('category').amount_paise.transform('median')
        features=np.column_stack([np.log1p(frame.amount_paise),np.log(frame.amount_paise/medians)])
        scores=IsolationForest(n_estimators=100,random_state=42,contamination='auto').fit(features).decision_function(features)
        for idx in np.argsort(scores):
            if scores[idx]>=0 or len(result['outliers'])==5:
                break
            t=debits[idx]
            if (not month or t['date'].startswith(month)) and t['amount_paise']>=1.5*medians.iloc[idx]:
                result['outliers'].append({**t,'median':int(round(medians.iloc[idx]))})
    return result

def ask(rows,question,month):
    phrase=' '.join(question.lower().strip(' ?!.').split())
    valid=[t for t in rows if t['status']!='review' and (not month or t['date'].startswith(month))]
    debits=[t for t in valid if t['type']=='debit']
    aliases={'food':'food & dining','travel':'transport','grocery':'groceries'}
    if phrase in ('total refunds','refunds','how much was refunded'):
        label='Matched refunds'
        chosen=[t for t in valid if t['type']=='refund']
    elif phrase in ('largest payment','biggest expense','what was my largest payment'):
        label='Largest debit'
        chosen=sorted(debits,key=lambda t:-t['amount_paise'])[:1]
    elif phrase in ('net spending','net spend'):
        label='Net spending'
        chosen=valid
    elif phrase in ('gross spending','total spending','how much did i spend'):
        label='Gross spending'
        chosen=debits
    elif match:=re.fullmatch(r'(?:how much did i spend|spending|spend) (at|on) (.+)',phrase):
        preposition,target=match.groups()
        if preposition=='at':
            chosen=[t for t in debits if target==t['merchant'].casefold()]
        else:
            chosen=[t for t in debits if aliases.get(target,target)==t['category'].casefold()]
        label=f'Gross spending {preposition} {target}'
    else:
        raise ValueError('Try “Spending at Cafe”, “Spending on food”, “Largest payment”, “Net spending” or “Total refunds”. Use the date filter for months.')
    return {'label':label,'amount':sum(-r['amount_paise'] if label=='Net spending' and r['type']=='refund' else r['amount_paise'] for r in chosen),
            'count':len(chosen),'matches':chosen[-5:][::-1]}
