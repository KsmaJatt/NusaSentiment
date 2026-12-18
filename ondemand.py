"""On-demand IDX data. Only public data is cached across Streamlit sessions."""
import json
import re
from pathlib import Path
from xml.etree.ElementTree import ParseError

import pandas as pd
import requests
import streamlit as st

from catalog import company, valid
from daily import news_url, now, parse
from issuer import is_petrindo
from pipeline import lex, price_features
from prices import fetch
from research import backtest, latest


def directory():
    return json.loads(Path(__file__).with_name('idx_names.json').read_text(encoding='utf8'))


@st.cache_data(ttl=1800, max_entries=64, show_spinner=False)
def quote(code):
    if not valid(code):
        raise ValueError('Gunakan kode saham BEI yang valid.')
    try:
        frame=fetch(code).dropna(subset=['date','price','adj']).drop_duplicates('date')
        current=now()
        cutoff=current.normalize()+pd.Timedelta(days=int(current.hour>=18))
        frame=frame[(frame.date<cutoff)&(frame.price>0)&(frame.adj>0)]
        if not frame.empty:
            return price_features(frame),current
    except Exception as exc:
        raise ValueError(f'Harga {code}.JK belum dapat diambil dari Yahoo Finance. Coba lagi nanti.') from exc
    raise ValueError(f'Tidak ada riwayat harga {code}.JK di Yahoo Finance. Periksa kode saham.')


@st.cache_data(ttl=1800, max_entries=64, show_spinner=False)
def headlines(code,name):
    try:
        response=requests.get(news_url(code,name,365),timeout=10)
        response.raise_for_status()
        return list(parse(response.content,match=lambda title: True))
    except (requests.RequestException,ParseError):
        return None


def stories(raw,code,name,rows):
    pattern=re.compile(r'\b(?:'+re.escape(code)+'|'+re.escape(company(name) or code)+r')\b',re.I)
    fields=['title','published','url']
    frame=raw[fields].copy()
    if rows:
        frame=pd.concat([frame,pd.DataFrame(rows)[fields]],ignore_index=True)
    keep=frame.title.map(is_petrindo).astype(bool) if code=='CUAN' else frame.title.str.contains(pattern)
    frame=frame[keep].sort_values('published')
    frame=frame.drop_duplicates('url').drop_duplicates('title').copy()
    frame['symbols']=code
    frame['lex']=frame.title.map(lex).astype(int)
    return frame.reset_index(drop=True)


@st.cache_data(max_entries=32,show_spinner='Menghitung volatilitas dan menguji data historis…')
def volatility(frame,news):
    history=backtest(frame) if frame.sent.count()>=20 else None
    if history is not None and history.empty:
        history=None
    return history,latest(frame,news,'lex',history)
