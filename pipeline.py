import hashlib
import re
import sqlite3
import sys
import requests
import numpy as np
import pandas as pd
from issuer import is_petrindo, sentiment_text
from prices import DATA,SYMBOLS,refresh
from catalog import DEFAULTS,saved,company

URL='https://data.mendeley.com/public-files/datasets/xtckdsgpzt/files/577a5690-df62-472e-b9e5-d966cc56f95a/file_downloaded'
SHA='13a27ec0cdd5e390532476c040f41ce5576ff7e244ac7334c2042b78e1d3a34f'
ALIASES=dict(zip(DEFAULTS[1:],['BCA|Bank Central Asia','BRI|Bank Rakyat Indonesia','Bank Mandiri','BNI|Bank Negara Indonesia','Telkom Indonesia|Telkom','Astra International','GoTo Gojek Tokopedia','Alamtri Resources','Antam|Aneka Tambang','Unilever Indonesia']))
POS=set('menguat naik melesat terbang meroket hijau untung laba rebound pulih positif cuan melonjak melejit cetak rekor bullish mengilap'.split())
NEG=set('ambruk anjlok merah turun longsor jeblok rugi melemah negatif koreksi rontok lesu jatuh terjun ambles terkoreksi tertekan merosot bearish'.split())

def lex(text):
    words=re.findall(r'\w+',sentiment_text(text).lower())
    return int(np.sign(sum((w in POS)-(w in NEG) for w in words)))

BASE_ALIASES=ALIASES.copy()

def reload_aliases():
    global ALIASES
    aliases={}
    for code,name in saved().items():
        aliases[code]=BASE_ALIASES.get(code,re.escape(company(name) or code))
    ALIASES=aliases

reload_aliases()

def mentions(text):
    return ','.join(s for s,a in ALIASES.items() if (is_petrindo(text) if s=='CUAN' else re.search(rf'\b({s}|{a})\b',text,re.I)))

def clean(d):
    d=d.dropna(subset=['title','url','published']).copy()
    d['title']=d.title.str.replace(r'\s+',' ',regex=True).str.strip()
    d=d[d.title.ne('') & d.url.str.startswith('https://')].sort_values('published')
    d=d.drop_duplicates('url').drop_duplicates('title').copy()
    d['symbols']=d.title.map(mentions)
    d['lex']=d.title.map(lex)
    return d[['title','url','published','symbols','lex']].reset_index(drop=True)

def archive():
    ref='triagungj/cnbc-indonesia-stock-news-sentiment-dataset'
    path=DATA/'kaggle.zip'
    if not path.exists():
        r=requests.get('https://www.kaggle.com/api/v1/datasets/download/'+ref,timeout=60)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest()!='3103adc96c416b4fba87255d0c960a88ff4ffc9a0e0cb29688093c70a7cf16f0':
            raise ValueError('Kaggle snapshot changed')
        path.write_bytes(r.content)
    d=pd.read_csv(path).rename(columns={'judul':'title'})
    d=d[d.title.str.contains(r'\bIHSG\b',case=False)|d.title.map(mentions).ne('')].copy()
    d['published']=pd.to_datetime(d.tanggal,format='%Y/%m/%d')
    d['url']='https://www.kaggle.com/datasets/'+ref+'#row-'+d.index.astype(str)
    return d

def ingest(ai=False):
    previous=DATA/'previous.parquet'
    if previous.exists():
        d=pd.read_parquet(previous)
    else:
        d=pd.concat([seed_articles(),archive()],ignore_index=True)
    return merge_articles(d,ai)

def seed_articles():
    path=DATA/'news.csv'
    if not path.exists():
        r=requests.get(URL,timeout=90)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest()!=SHA: raise ValueError('Unexpected source revision')
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SHA: raise ValueError('Invalid news file')
    d=pd.read_csv(path)
    d['published']=pd.to_datetime(d.publish_date,format='%d %B %Y %H:%M',errors='coerce')
    return d[['published','url','title']]

def merge_articles(d,ai):
    if (DATA/'extra.csv').exists():
        extra=pd.read_csv(DATA/'extra.csv')
        extra['published']=pd.to_datetime(extra.published,format='%Y-%m-%d %H:%M')
        d=pd.concat([d,extra],ignore_index=True)
    if (DATA/'rss.parquet').exists():
        d=pd.concat([d,pd.read_parquet(DATA/'rss.parquet')],ignore_index=True)
    for extra_path in DATA.glob('news-*.parquet'):
        d=pd.concat([d,pd.read_parquet(extra_path)],ignore_index=True)
    n=clean(d)
    cache=DATA/'scores.parquet'
    model_titles=n.title.map(sentiment_text)
    if cache.exists():
        previous=pd.read_parquet(cache).set_index('title')
        inputs=previous['model_input'] if 'model_input' in previous else previous.index.to_series()
        n['ai']=n.title.map(previous.ai).where(model_titles.eq(n.title.map(inputs)))
    if ai:
        from model import predict
        if 'ai' not in n:
            n['ai']=np.nan
        missing=n.ai.isna()
        if missing.any():
            n.loc[missing,'ai']=predict(model_titles[missing].tolist())
        n['ai']=n.ai.astype(int)
        n[['title','ai']].assign(model_input=model_titles).to_parquet(cache.with_suffix('.tmp'))
        cache.with_suffix('.tmp').replace(cache)
    elif 'ai' in n and n.ai.isna().any():
        n=n.drop(columns='ai')
    with sqlite3.connect(DATA/'news.db') as con:
        n.to_sql('incoming',con,if_exists='replace',index=False)
        con.execute('BEGIN IMMEDIATE')
        con.execute('DROP TABLE IF EXISTS articles')
        con.execute('ALTER TABLE incoming RENAME TO articles')
    print(len(n),n.published.min(),n.published.max(),n.lex.value_counts().to_dict())
    if 'ai' in n: print(n.ai.value_counts())

def articles(root=None):
    if root is not None: return pd.read_parquet(root/'articles.parquet')
    with sqlite3.connect(DATA/'news.db') as con:
        return pd.read_sql('SELECT * FROM articles',con,parse_dates=['published'])

def prices(s,root=None):
    return price_features(pd.read_parquet((root or DATA)/f'{s}.parquet'))

def price_features(frame):
    d=frame.set_index('date').sort_index()
    d['ret']=np.log(d.adj).diff()
    d['vol']=d.ret.rolling(20).std()*np.sqrt(252)*100
    d['future']=np.sqrt(d.ret.pow(2).rolling(5).mean().shift(-5)*252)*100
    return d

def align(n,index,s,method):
    # Strictly after publication day, even for pre-open stories.
    if s!='IHSG': n=n[n.symbols.str.split(',').map(lambda codes:s in codes).astype(bool)]
    else: n=n[~n.url.str.contains('kaggle.com',regex=False)|n.title.str.contains(r'\bIHSG\b',case=False)]
    n=n.copy()
    n['score']=n[method]
    loc=index.searchsorted(n.published.dt.normalize(),side='right')
    n['session']=index.append(pd.DatetimeIndex([pd.NaT]))[loc]
    return n[n.published.dt.normalize()>=index.min()].dropna(subset=['session'])

def panel(s,method='lex',headlines=None,root=None,frame=None):
    d=prices(s,root) if frame is None else frame
    n=align(articles(root) if headlines is None else headlines,d.index,s,method)
    stats=n.groupby('session').score.agg(sent='mean',count='size')
    return d.join(stats),n

if __name__=='__main__':
    if '--refresh' in sys.argv: refresh()
    ingest('--ai' in sys.argv)
