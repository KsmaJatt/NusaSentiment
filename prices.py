from pathlib import Path
import pandas as pd
import requests
import time
from catalog import DEFAULTS,saved,fallback,valid

DATA = Path(__file__).resolve().parent / 'data'
DATA.mkdir(exist_ok=True)
SYMBOLS = ['IHSG',*saved()]

def fetch(symbol):
    code = '^JKSE' if symbol == 'IHSG' else symbol+'.JK'
    now=pd.Timestamp.now(tz='Asia/Jakarta')
    end=int((now.normalize()+pd.Timedelta(days=int(now.hour>=18))).timestamp())
    try:
        r = requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}',
            params=dict(period1=1609459200,period2=end,interval='1d'),
            headers={'User-Agent':'Mozilla/5.0'},timeout=20)
        r.raise_for_status()
        a = r.json()['chart']['result'][0]
        dates = pd.to_datetime(a['timestamp'],unit='s',utc=True).tz_convert('Asia/Jakarta').tz_localize(None).normalize()
        q=a['indicators']['quote'][0]
        return pd.DataFrame(dict(date=dates,price=q['close'],open=q.get('open'),
            high=q.get('high'),low=q.get('low'),volume=q.get('volume'),
            adj=a['indicators']['adjclose'][0]['adjclose']))
    except (requests.RequestException,KeyError,TypeError,ValueError):
        import yfinance as yf
        p = yf.Ticker(code).history(start='2021-01-01',end=pd.Timestamp(end,unit='s',tz='Asia/Jakarta').strftime('%Y-%m-%d'),auto_adjust=False)
        return pd.DataFrame(dict(date=p.index.tz_localize(None),price=p.Close.values,adj=p['Adj Close'].values,
            open=p.Open.values,high=p.High.values,low=p.Low.values,volume=p.Volume.values))

def store_prices(s,p):
    if s!='IHSG' and not valid(s): raise ValueError('Kode tidak valid')
    p=p.dropna(subset=['date','price','adj']).drop_duplicates('date').sort_values('date')
    p=p[(p.price>0)&(p.adj>0)]
    dest=DATA/f'{s}.parquet'
    if p.empty or (dest.exists() and not pd.read_parquet(dest).date.isin(p.date).all()):
        raise ValueError('Riwayat harga kosong atau tidak lengkap')
    p.to_parquet(dest.with_suffix('.tmp'))
    dest.with_suffix('.tmp').replace(dest)
    return p

def add_prices(s):
    if not valid(s): raise ValueError('Kode tidak valid')
    try:
        return store_prices(s,fetch(s))
    except Exception:
        return store_prices(s,fallback(s))

def refresh():
    errors=[]
    for s in SYMBOLS:
        try:
            p=store_prices(s,fetch(s))
            print(s,len(p),p.date.max(),flush=True)
        except Exception as e:
            errors.append(s)
            print(s,'cache preserved',e,flush=True)
        time.sleep(.6)
    return errors

if __name__=='__main__':
    refresh()
