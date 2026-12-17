import numpy as np
import pandas as pd
from pipeline import panel,DATA,articles,SYMBOLS

def garch_forecast(returns):
    from arch import arch_model
    train=returns.iloc[-250:]*100
    if len(train)<250 or not np.isfinite(train).all() or train.std()==0:
        return np.nan
    fit=arch_model(train,mean='Zero',p=1,q=1,rescale=False).fit(disp='off',show_warning=False)
    if fit.convergence_flag: return np.nan
    return np.sqrt(fit.forecast(horizon=5).variance.iloc[-1].mean()*252)

def adjust(g,sent,past):
    from sklearn.linear_model import Ridge
    if len(past)<15 or not np.isfinite(sent): return np.nan
    x=np.column_stack([past.sent.clip(lower=0),(-past.sent).clip(lower=0)])
    model=Ridge(alpha=1,fit_intercept=False).fit(x,np.log(past.actual.clip(lower=.001)/past.GARCH))
    return g*np.exp(model.predict([[max(sent,0),max(-sent,0)]])[0])

def latest(d,headlines,method,history):
    cutoff=d.index[-1]
    scores=headlines.loc[headlines.published>=cutoff,method].dropna()
    past=history[history.end<=cutoff] if history is not None else pd.DataFrame()
    g=garch_forecast(d.ret)
    return g,adjust(g,scores.mean(),past),len(scores),scores.mean()

def backtest(d):
    rows=[]
    for t in d.index[d.sent.notna()]:
        i=d.index.get_loc(t)
        if i<251 or i+5>len(d): continue
        g=garch_forecast(d.ret.iloc[:i])
        if not np.isfinite(g): continue
        rows.append((t,d.index[i+4],g,d.future.iloc[i-1],d.sent.iloc[i]))
    a=pd.DataFrame(rows,columns=['date','end','GARCH','actual','sent'])
    a['positive']=a.sent.clip(lower=0)
    a['negative']=(-a.sent).clip(lower=0)
    a['augmented']=np.nan
    for i,row in a.iterrows():
        past=a[a.end<row.date]
        a.loc[i,'augmented']=adjust(row.GARCH,row.sent,past)
    return a

def metrics(a):
    test=a.dropna()
    out=[]
    for name in ['GARCH','augmented']:
        ratio=(test.actual.clip(lower=.001)/test[name])**2
        out.append([name,len(test),(test.actual-test[name]).abs().mean(),(ratio-np.log(ratio)-1).mean()])
    return pd.DataFrame(out,columns=['Model','N','MAE','QLIKE'])

def evaluate(method):
    from sklearn.metrics import f1_score
    n=articles()
    path=DATA/'labels.csv'
    if not path.exists():
        n.sample(min(100,len(n)),random_state=42)[['url','title']].assign(label='').to_csv(path,index=False)
    labels=pd.read_csv(path).dropna(subset=['label'])
    if not labels.label.isin([-1,0,1]).all(): raise ValueError('Use -1, 0, 1')
    matched=n.merge(labels[['url','label']],on='url',validate='one_to_one')
    if matched.label.nunique()==3:
        return len(matched),f1_score(matched.label,matched[method],average='macro')
    return len(matched),None

if __name__=='__main__':
    for method in ['lex','ai']:
        if method not in articles(): continue
        print(method,evaluate(method))
        for s in SYMBOLS:
            if not (DATA/f'{s}.parquet').exists(): continue
            d,_=panel(s,method)
            if d.sent.count()<20: continue
            table=backtest(d)
            dest=DATA/f'{s}-{method}.parquet'
            table.to_parquet(dest.with_suffix('.tmp'))
            dest.with_suffix('.tmp').replace(dest)
            print(s,metrics(table))
