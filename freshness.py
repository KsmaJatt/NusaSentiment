"""Decide whether the restored snapshot needs a full refresh."""
import json
import os
from pathlib import Path

import pandas as pd
import requests

from cloud_job import target_universe


def latest_close(code,cutoff):
    symbol='^JKSE' if code=='IHSG' else code+'.JK'
    response=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}',
        params={'range':'1mo','interval':'1d'},headers={'User-Agent':'Mozilla/5.0'},timeout=8)
    response.raise_for_status()
    result=response.json()['chart']['result'][0]
    dates=pd.to_datetime(result['timestamp'],unit='s',utc=True).tz_convert('Asia/Jakarta')
    closes=result['indicators']['quote'][0]['close']
    return max(day.date() for day,close in zip(dates,closes,strict=True)
               if day.date()<=cutoff and close is not None and close>0)


def refresh_reason(root,now):
    universe,_=target_universe()
    path=root/'universe.json'
    if not path.exists() or json.loads(path.read_text(encoding='utf8'))!=universe:
        return 'New or changed symbol list'
    cutoff=(now.normalize()-pd.Timedelta(days=int(now.hour<18))).date()
    for code in ['IHSG',*universe]:
        file=root/f'{code}.parquet'
        if not file.exists():
            return f'Missing prices for {code}'
        last=pd.read_parquet(file,columns=['date']).date.max()
        if pd.isna(last):
            return f'Empty prices for {code}'
        if last.date()>=cutoff:
            continue
        try:
            latest=latest_close(code,cutoff)
        except (requests.RequestException,KeyError,IndexError,ValueError,TypeError) as exc:
            return f'Cannot verify {code} ({type(exc).__name__}), retry with full pipeline'
        if last.date()<latest:
            return f'{code} has prices through {last.date()}, available through {latest}'
        if code=='IHSG':
            # An unchanged index provides the exchange cutoff on non-trading days.
            cutoff=last.date()
    return None


def main():
    mode=os.getenv('REFRESH_MODE','auto')
    reason=(refresh_reason(Path(os.environ['NUSA_DATA_DIR']),pd.Timestamp.now(tz='Asia/Jakarta'))
            if mode=='auto' else f'Manual {mode}')
    message='Refresh: '+reason if reason else 'Skipped: prices are current for all tracked symbols.'
    print(message)
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        print('refresh='+str(bool(reason)).lower(),file=output)
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as summary:
        print(message,file=summary)


if __name__=='__main__':
    main()
