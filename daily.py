"""One local refresh, also callable by Windows Task Scheduler."""
import contextlib
import json
import os
import re
from pathlib import Path
import runpy
import traceback
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

import pandas as pd
import requests
from pipeline import DATA, ingest, mentions, refresh
from catalog import DEFAULTS,saved,company
from urllib.parse import urlencode

FEEDS={
    'ANTARA':'https://www.antaranews.com/rss/ekonomi-bursa.xml',
    'CNBC':'https://www.cnbcindonesia.com/market/rss',
    'Google News':'https://news.google.com/rss/search?'
}

def now():
    return pd.Timestamp.now(tz='Asia/Jakarta').tz_localize(None)

def parse(content, match=None):
    for item in ElementTree.fromstring(content).findall('.//item'):
        url=(item.findtext('link') or '').strip()
        title=(item.findtext('title') or '').strip()
        source=item.findtext('source')
        if source:
            title=title.removesuffix(' - '+source)
        if not url.startswith('https://') or not (match(title) if match else mentions(title) or re.search(r'\bIHSG\b|indeks harga saham gabungan',title,re.I)):
            continue
        try:
            stamp=pd.Timestamp(parsedate_to_datetime(item.findtext('pubDate') or '')).tz_convert('Asia/Jakarta').tz_localize(None)
        except (TypeError,ValueError,OverflowError):
            continue
        if stamp<=now():
            yield dict(title=title,url=url,published=stamp)

def news_url(code,name,days=7):
    if code=='CUAN':
        code,name='Petrindo','Petrindo Jaya Kreasi'
    query=f'"{code}" OR "{company(name) or code}" when:{days}d'
    return 'https://news.google.com/rss/search?'+urlencode(dict(q=query,hl='id',gl='ID',ceid='ID:id'))

def collect():
    path=DATA/'rss.parquet'
    frames=[pd.read_parquet(path)] if path.exists() else []
    issues=[]
    watch=saved()
    custom={s:news_url(s,name) for s,name in watch.items() if s not in DEFAULTS}
    query=' OR '.join(['IHSG',*(s for s in watch if s in DEFAULTS)])+' when:2d'
    google=FEEDS['Google News']+urlencode(dict(q=query,hl='id',gl='ID',ceid='ID:id'))
    for name,url in {**FEEDS,'Google News':google,**custom}.items():
        try:
            r=requests.get(url,timeout=25)
            r.raise_for_status()
            rows=list(parse(r.content))
            print(name,len(rows))
            if not rows and name in custom:
                continue
            if not rows:
                raise ValueError('No matching items')
            frames.append(pd.DataFrame(rows))
        except Exception as exc:
            print(name,exc)
            issues.append(name)
    if frames:
        news=pd.concat(frames,ignore_index=True).sort_values('published').drop_duplicates('url').drop_duplicates('title')
        news.to_parquet(path.with_suffix('.tmp'))
        path.with_suffix('.tmp').replace(path)
        print('RSS',len(news),news.published.max())
    return issues

def update():
    issues=[]
    for name,job in [('Harga',refresh),('RSS',collect),('Sentimen',lambda:ingest(True)),
                     ('Riset',lambda:runpy.run_path(str(Path(__file__).with_name('research.py')),run_name='__main__'))]:
        try:
            result=job()
            if isinstance(result,list):
                issues.extend(result)
        except Exception:
            traceback.print_exc()
            issues.append(name)
    status=DATA/'status.json'
    status.with_suffix('.tmp').write_text(json.dumps(dict(time=now().strftime('%d/%m/%Y %H:%M'),issues=issues)))
    status.with_suffix('.tmp').replace(status)
    return int(bool(issues))

if __name__=='__main__':
    import msvcrt
    os.chdir(DATA.parent)
    with (DATA/'daily.lock').open('a+b') as lock,(DATA/'daily.log').open('a',encoding='utf8',buffering=1) as log:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
            print('Start',now())
            code=update()
            print('End',now(),code)
            raise SystemExit(code)
