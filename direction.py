"""Five-session close direction using price and optional evening news."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZON = 5
MIN_TRAIN = 250
CLASSES = np.array([-1, 0, 1])


def dataset(close):
    if not close.index.is_monotonic_increasing or not close.index.is_unique:
        raise ValueError('Expected unique, ordered trading sessions')
    log = np.log(close.where(close > 0))
    returns = log.diff()
    x = pd.DataFrame({f'r{k}': log.diff(k) for k in [1, 5, 20, 60]})
    for k in [5, 20]:
        x[f'std{k}'] = returns.rolling(k).std()
    x['trend'] = log - log.rolling(20).mean()
    y = np.sign(close.shift(-HORIZON) - close)
    return x, y


def estimate(x, y, origin):
    # The last eligible label ends exactly on the forecast date.
    train = x.iloc[:origin-HORIZON+1].dropna()
    labels = y.loc[train.index].dropna()
    if len(labels) < MIN_TRAIN or labels.nunique() < 2 or x.iloc[origin].isna().any():
        return None
    model = make_pipeline(StandardScaler(), LogisticRegression(C=.05, max_iter=500))
    model.fit(train.loc[labels.index], labels)
    probabilities = np.zeros(3)
    probabilities[model.classes_.astype(int)+1] = model.predict_proba(x.iloc[[origin]])[0]
    baseline = labels.value_counts(normalize=True).reindex(CLASSES,fill_value=0).to_numpy()
    return probabilities, baseline, len(labels)


def news_features(index, headlines, method, symbol):
    if symbol=='IHSG':
        keep=~headlines.url.str.contains('kaggle.com',regex=False)|headlines.title.str.contains(r'\bIHSG\b',case=False)
    else:
        keep=headlines.symbols.str.split(',').map(lambda codes:symbol in codes).astype(bool)
    n=headlines.loc[keep,['published','url',method]].dropna().copy()
    # Date-only records are usable only after their publication day.
    n['available']=n.published + pd.to_timedelta(n.url.str.contains('kaggle.com',regex=False).astype(int),unit='D')
    n=n.sort_values('available')
    cutoff=index+pd.Timedelta(hours=19)
    left=n.available.searchsorted(cutoff-pd.Timedelta(days=7),side='right')
    right=n.available.searchsorted(cutoff,side='right')
    cumulative=np.r_[0.,n[method].cumsum().to_numpy()]
    count=right-left
    return pd.DataFrame({'tone':(cumulative[right]-cumulative[left])/np.maximum(count,1),
                         'covered':(count>0).astype(int),'headlines':count},index=index)


def forecast(close, news=None):
    if len(close) < MIN_TRAIN + HORIZON + 60:
        return None
    x, y = dataset(close)
    if news is not None:
        x=x.join(news[['tone','covered']])
    last = len(close)-1
    current = estimate(x,y,last)
    if current is None:
        return None
    rows = []
    for i in range(last-HORIZON, max(0,last-101*HORIZON), -HORIZON):
        if i < MIN_TRAIN + HORIZON + 59:
            break
        pair = estimate(x,y,i)
        if pair is None or pd.isna(y.iloc[i]):
            continue
        p,base,_ = pair
        actual = CLASSES == y.iloc[i]
        rows.append(dict(date=close.index[i],end=close.index[i+HORIZON],
                         down=p[0],flat=p[1],up=p[2],actual=int(y.iloc[i]),
                         correct=int(actual[p.argmax()]),baseline_correct=int(actual[base.argmax()]),
                         brier=np.sum((p-actual)**2),baseline_brier=np.sum((base-actual)**2)))
    return current[0],current[2],pd.DataFrame(rows[::-1])


def compare(close, news):
    price=forecast(close)
    if price is None:
        return None
    combined=forecast(close,news)
    if combined is None or price[2].empty or combined[2].empty:
        return price[0],None,price[1],pd.DataFrame()
    paired=price[2].merge(combined[2][['date','end','actual','up','down','flat','correct','brier']],
                          on=['date','end','actual'],suffixes=('','_news'),validate='one_to_one')
    paired['headlines']=paired.date.map(news.headlines)
    paired['trained_news']=paired.date.map(news.covered.iloc[60:].cumsum().shift(HORIZON)).fillna(0)
    enough=news.covered.iloc[60:-HORIZON].sum()>=15
    return price[0],combined[0] if enough else None,price[1],paired[paired.trained_news>=15]
