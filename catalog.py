"""Local IDX directory, separate from the user's saved instruments."""
import csv
import os
import io
import json
import re
import sqlite3
import zipfile
from pathlib import Path
import pandas as pd
import requests

DATA=Path(os.environ.get('NUSA_DATA_DIR',Path(__file__).resolve().parent/'data'))
DATA.mkdir(exist_ok=True)
DEFAULTS='IHSG BBCA BBRI BMRI BBNI TLKM ASII GOTO ANTM ADRO UNVR'.split()
ARCHIVE='https://codeload.github.com/Pholenk/IDX-Dataset/zip/refs/heads/main'

def valid(code):
    return bool(re.fullmatch('[A-Z]{4,5}',code)) and code!='IHSG'

def watch_db():
    db=sqlite3.connect(DATA/'watch.db')
    if db.execute('PRAGMA user_version').fetchone()[0]==0:
        with db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('PRAGMA user_version').fetchone()[0]==0:
                db.execute('CREATE TABLE IF NOT EXISTS watch(code TEXT PRIMARY KEY,name TEXT)')
                names=directory()
                db.executemany('INSERT OR IGNORE INTO watch VALUES (?,?)',
                               [(s,names.get(s,s)) for s in DEFAULTS[1:]])
                db.execute('PRAGMA user_version=1')
    return db

def saved():
    with watch_db() as db:
        entries=dict(db.execute('SELECT code,name FROM watch ORDER BY code'))
    return {s:entries[s] for s in dict.fromkeys([*DEFAULTS[1:],*entries]) if s in entries}

def remember(code,name):
    if not valid(code):
        raise ValueError('Kode BEI tidak valid atau sudah tersedia')
    with watch_db() as db:
        db.execute('INSERT OR IGNORE INTO watch VALUES (?,?)',(code,name))

def forget(code):
    return forget_many([code])==1

def forget_many(codes):
    codes=list(dict.fromkeys(codes))
    if any(not valid(code) for code in codes):
        raise ValueError('IHSG tidak dapat dihapus.')
    with watch_db() as db:
        return db.executemany('DELETE FROM watch WHERE code=?',[(code,) for code in codes]).rowcount

def directory():
    path=DATA/'directory.json'
    return json.loads(path.read_text(encoding='utf8')) if path.exists() else {}

def build():
    path=DATA/'idx.zip'
    if not zipfile.is_zipfile(path):
        with requests.get(ARCHIVE,stream=True,timeout=240) as response:
            response.raise_for_status()
            tmp=path.with_suffix('.part')
            with tmp.open('wb') as out:
                for block in response.iter_content(1048576):out.write(block)
            if not zipfile.is_zipfile(tmp): raise ValueError('Invalid ZIP')
            tmp.replace(path)
    entries={}
    with zipfile.ZipFile(path) as z:
        for file in z.namelist():
            code=Path(file).stem
            if '/stocks/csv/' not in file or not file.endswith('.csv') or not valid(code): continue
            with z.open(file) as stream:
                row=next(csv.DictReader(io.TextIOWrapper(stream,encoding='utf-8-sig')),None)
                if row and row['Ticker'].upper()==code:
                    entries[code]=row['Name']
    if not entries: raise ValueError('Direktori kosong')
    (DATA/'directory.json').write_text(json.dumps(entries,ensure_ascii=False),encoding='utf8')
    return entries

def search(query,entries):
    key=query.strip().upper().removesuffix('.JK')
    if not key: return []
    hits=[s for s,name in entries.items() if key in s or key in name.upper()]
    return sorted(hits,key=lambda s:(s!=key,not s.startswith(key),s))

def fallback(code):
    if not valid(code): raise ValueError('Invalid ticker')
    with zipfile.ZipFile(DATA/'idx.zip') as z:
        file=next(f for f in z.namelist() if f.endswith('/stocks/csv/'+code+'.csv'))
        with z.open(file) as stream:
            df=pd.read_csv(stream,dtype={'Ticker':str},usecols=['Ticker','Date','Open','High','Low','Close','Volume'])
    df=df[df.Ticker.str.upper()==code].copy()
    df.columns=df.columns.str.lower()
    df['date']=pd.to_datetime(df.date)
    df['price']=df['adj']=df.close
    df['source']='IDX-Dataset'
    return df[['date','open','high','low','price','adj','volume','source']]

def company(name):
    return re.sub(r'\s+Tbk\.?$','',name,flags=re.I).strip()

if __name__=='__main__':
    entries=build()
    print(len(entries),[(s,entries[s]) for s in search('BP',entries)[:6]])
