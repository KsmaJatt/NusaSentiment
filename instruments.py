import pandas as pd
import requests
from xml.etree.ElementTree import ParseError
from catalog import DEFAULTS, directory, saved, remember, valid
from daily import news_url, parse
from pipeline import DATA, archive, clean, reload_aliases, mentions, lex
from prices import add_prices


def register(code):
    if not valid(code):
        raise ValueError('Gunakan kode emiten BEI.')
    name=directory().get(code)
    warnings=[]
    try:
        add_prices(code)
    except Exception:
        if not name:
            raise ValueError('Kode belum terverifikasi. Periksa kode BEI atau coba lagi nanti.')
        warnings.append('Harga tidak tersedia. Hanya berita yang dapat ditampilkan.')
    name=name or code
    remember(code,name)
    reload_aliases()
    frames=[]
    path=DATA/f'news-{code}.parquet'
    if path.exists():
        frames.append(pd.read_parquet(path))
    if (DATA/'kaggle.zip').exists():
        frames.append(archive())
    try:
        response=requests.get(news_url(code,name,365),timeout=15)
        response.raise_for_status()
        rows=list(parse(response.content))
        if rows:
            frames.append(pd.DataFrame(rows))
    except (requests.RequestException,ParseError):
        warnings.append('RSS belum dapat dijangkau. Pembaruan harian akan mencoba lagi.')
    if frames:
        news=clean(pd.concat(frames,ignore_index=True))
        news=news[news.symbols.str.split(',').map(lambda codes:code in codes)]
        if len(news):
            news[['published','title','url']].to_parquet(path.with_suffix('.tmp'))
            path.with_suffix('.tmp').replace(path)
    return warnings


def local_news(raw,code):
    if code=='IHSG': return raw
    reload_aliases()
    path=DATA/f'news-{code}.parquet'
    raw=raw.copy()
    raw['symbols']=raw.title.map(mentions)
    if code=='CUAN':
        raw['lex']=raw.title.map(lex)
        raw=raw.drop(columns=['ai'],errors='ignore')
    if path.exists():
        extra=clean(pd.read_parquet(path))
        extra=extra[~extra.url.isin(raw.url)&~extra.title.isin(raw.title)]
        if len(extra):
            raw=pd.concat([raw,extra],ignore_index=True)
            raw=raw.drop(columns=['ai'],errors='ignore')
    return raw
