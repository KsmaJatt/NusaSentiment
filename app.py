import json
from direction import compare, news_features
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

from pipeline import DATA,SYMBOLS,articles,panel,prices
from research import metrics,evaluate,latest
from catalog import DEFAULTS,directory,saved,search,valid,build,forget_many
from pipeline import reload_aliases
from instruments import local_news,register

from html import escape
from pathlib import Path
st.set_page_config(page_title='NusaSentiment · IDX',layout='wide',page_icon=':material/finance:')
from plotly.subplots import make_subplots
with st.container(key='topline',horizontal=True,horizontal_alignment='distribute',vertical_alignment='center'):
    st.html('<div class="brand"><svg width="27" height="27" viewBox="0 0 28 28"><path fill="currentColor" d="M1 27V11L7 6V27ZM11 22V5L17 0V17ZM21 27V13L27 8V27Z"/></svg>Nusa<b>Sentiment</b></div>',width='content')
    dark=st.toggle('Mode gelap',value=True,key='dark',bind='query-params')
green,red,gray,blue=('#24c995','#ff6476','#9aaac1','#72a6ff') if dark else ('#008766','#ce344d','#65758c','#2865d6')
ink,muted,grid,surface=('#e9eef7','#a2afc2','#293447','#141c29') if dark else ('#182436','#54677e','#dfe5ed','#ffffff')
bg='#0b111c' if dark else '#eff3f8'
css=Path(__file__).with_name('design.css').read_text(encoding='utf8')
tokens=f':root{{--bg:{bg};--surface:{surface};--ink:{ink};--muted:{muted};--grid:{grid};--up:{green};--down:{red};--blue:{blue};--canvas:{"invert(.91) hue-rotate(180deg)" if dark else "none"};}}'
st.html('<style>'+tokens+css+'</style>')
labels={1:'Positif',0:'Netral',-1:'Negatif'}
colors={1:green,0:gray,-1:red}
pages=['Ringkasan','Sentimen','Volatilitas','Berita','Perbandingan','Lab riset','Metodologi']
cloud=globals().get('CLOUD_ROOT')
dynamic={}
if cloud:
    import ondemand
    from functools import partial
    DATA=cloud
    dynamic=st.session_state.setdefault('session_quotes',{})
    from pipeline import prices as stored_prices
    def prices(code):
        return dynamic[code][0] if code in dynamic else stored_prices(code,root=cloud)
    panel=partial(panel,root=cloud)
    daily_codes=json.loads((cloud/'universe.json').read_text(encoding='utf8'))
    hidden=st.session_state.setdefault('hidden_symbols',set())
    catalog={**daily_codes,**ondemand.directory()}
    for k in daily_codes:
        dynamic.pop(k,None)
    custom={k:catalog.get(k,k) for k in [*daily_codes,*dynamic] if k not in hidden}
    if st.session_state.get('symbol','IHSG') not in ['IHSG',*custom]:
        st.session_state.symbol='IHSG'
else:
    catalog=directory()
    custom=saved()
available=[s for s in ['IHSG',*custom] if s in dynamic or (DATA/f'{s}.parquet').exists()]
if not available or not cloud and not (DATA/'news.db').exists():
    st.warning('Data lokal belum lengkap. Jalankan python pipeline.py --refresh lalu python research.py.')
    st.stop()
status_path=DATA/'status.json'
def version():
    return tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in
                 [status_path,DATA/'news.db',DATA/'watch.db',*[DATA/f'{k}.parquet' for k in ['IHSG',*custom]]])

@st.fragment(run_every='60s')
def monitor(snapshot):
    if version()!=snapshot:
        st.rerun()

if not cloud: monitor(version())
raw=articles(cloud)
def select_watchlist(codes):
    for code in codes:
        st.session_state['remove_'+code]=st.session_state.pick_all
    st.session_state.pop('review_remove',None)

def clear_review():
    st.session_state.pop('review_remove',None)

def remove_watch(codes):
    if cloud:
        hidden.update(codes)
        for code in codes: dynamic.pop(code,None)
        count=len(codes)
    else:
        count=forget_many(codes)
    clear_review()
    st.session_state.pick_all=False
    for code in codes:
        st.session_state.pop('remove_'+code,None)
    if count:
        if not cloud: reload_aliases()
        st.session_state.removed=f'{count} saham'
    if st.session_state.get('symbol') in codes:
        st.session_state.open_code='IHSG'
        st.session_state.window_IHSG='Terkini'
        st.session_state.pop('period_chart',None)

def watch_controls(entries):
    codes=tuple(reversed(entries))
    selected=tuple(k for k in codes if st.session_state.get('remove_'+k))
    st.session_state.pick_all=len(selected)==len(codes)
    st.checkbox('Pilih semua',key='pick_all',on_change=select_watchlist,args=(codes,))
    with st.container(height=min(300,48*len(codes)+20)):
        for code in codes:
            st.checkbox(code,key='remove_'+code,help=entries[code],on_change=clear_review)
    if selected and st.session_state.get('review_remove')==selected:
        st.write('Hapus dari pantauan?')
        st.write(', '.join(selected))
        st.caption('Perubahan hanya berlaku dalam sesi ini.' if cloud else 'Pembaruan saham ini akan berhenti. Riwayat lokal tetap tersimpan.')
        st.button(f'Ya, hapus {len(selected)} saham',key='confirm_batch',on_click=remove_watch,args=(selected,),type='primary')
        st.button('Batal',key='cancel_batch',on_click=clear_review)
    else:
        clear_review()
        st.button(f'Hapus pilihan ({len(selected)})',icon=':material/delete:',disabled=not selected,
                  key='review_batch',on_click=st.session_state.update,args=({'review_remove':selected},))

if 'open_code' in st.session_state:
    st.session_state.symbol=st.session_state.pop('open_code')
    st.session_state.page='Ringkasan'
    st.session_state.pop('lookup',None)
with st.sidebar:
    st.html('<div class="section">Cari saham BEI</div>')
    query=st.text_input('Cari kode atau perusahaan',placeholder='BP, BBCA, Bank Central…',key='lookup',label_visibility='collapsed').strip()
    st.caption(f'{len(custom)} saham + IHSG · {len(catalog)} kode dalam direktori')
    if cloud: st.caption('Pantauan berlaku selama sesi ini. Cari nama atau masukkan kode lengkap, misalnya BUVA.JK.')
    if 'removed' in st.session_state:
        st.success(st.session_state.pop('removed')+' dihapus dari pantauan.')
    with st.expander('Kelola daftar pantauan'):
        st.caption('IHSG selalu tersedia. Saham yang dihapus bisa ditambahkan lagi lewat pencarian.')
        if not custom:
            st.caption('Hanya IHSG yang dipantau.')
        else:
            watch_controls(custom)
    if not cloud and not catalog and st.button('Unduh direktori BEI'):
        with st.spinner('Mengambil arsip IDX…'):
            try:
                build()
                st.rerun()
            except Exception:
                st.error('Direktori tidak tersedia. Coba lagi nanti.')
    if query:
        hits=search(query,{**catalog,**custom})
        typed=query.upper().removesuffix('.JK')
        if valid(typed) and typed not in hits:
            hits.append(typed)
        if hits:
            code=st.selectbox('Hasil pencarian',hits,format_func=lambda k:k+' · '+catalog.get(k,custom.get(k,'Cek Yahoo .JK')))
            st.caption(catalog.get(code,custom.get(code,'Kode di luar arsip. Harga akan diverifikasi di Yahoo Finance.')))
            if st.button('Buka saham' if code in available else 'Tambahkan dan buka',type='primary'):
                try:
                    with st.spinner('Memuat harga dan berita…'):
                        if cloud:
                            if code not in daily_codes:
                                dynamic[code]=ondemand.quote(code)
                            hidden.discard(code)
                            notices=[]
                        else:
                            notices=[] if code in available else register(code)
                    st.session_state.open_code=code
                    st.session_state.notices=notices
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        else:
            st.caption('Tidak ada kecocokan. Coba nama lain atau kode saham BEI lengkap.')
    for msg in st.session_state.pop('notices',[]):
        st.warning(msg)
    st.html('<div class="section">Navigasi</div>')
    page=st.radio('Navigasi',pages,label_visibility='collapsed',key='page')
    st.divider()
    st.html('<div class="section">Filter pasar</div>')
    s=st.selectbox('Indeks atau emiten',list(dict.fromkeys([*available,*custom])),key='symbol')
    live=s in dynamic
    if live:
        with st.spinner(f'Memuat data {s}…'):
            try:
                dynamic[s]=ondemand.quote(s)
            except ValueError as exc:
                st.warning(str(exc)+' Menampilkan harga terakhir dalam sesi ini.')
            rows=ondemand.headlines(s,custom[s])
            raw=ondemand.stories(raw,s,custom[s],rows)
        if rows is None:
            st.warning('Google News tidak tersedia. Hanya berita dari arsip yang ditampilkan.')
        st.caption('Data sesuai permintaan · Yahoo Finance dan Google News · cache 30 menit. Sentimen dihitung dengan leksikon.')
    elif not cloud: raw=local_news(raw,s)
    if s!='IHSG':
        st.caption(catalog.get(s,custom.get(s,s)))
    if s=='CUAN':
        st.caption('CUAN · Judul disaring berdasarkan konteks Petrindo. Kode saham tidak menambah skor positif. Kata “cuan” yang berarti keuntungan tetap dinilai.')
    if not live and 'ai' not in raw and s in custom:
        st.caption('Leksikon aktif sambil menunggu pemrosesan AI harian.')
    method=st.selectbox('Model sentimen',['ai','lex'] if 'ai' in raw else ['lex'],format_func=lambda m:'IndoRoBERTa' if m=='ai' else 'Leksikon')
    if s in available:
        full,news=panel(s,method,raw,frame=prices(s) if live else None)
    else:
        full,news=panel('IHSG',method)
    dates=panel('IHSG',method)[1].session if 'IHSG' in available else news.session
    lo,hi=full.index.min(),full.index.max()
    default=(max(lo,dates.min()),min(hi,dates.max())) if len(dates) and dates.max()>=lo and dates.min()<=hi else (lo,hi)
    mode=st.selectbox('Periode',['Terkini','Arsip 2026','Arsip 2024–25','Semua harga','2021–2025','Kustom'],key='window_'+s)
    start,end=default
    if mode=='Terkini': start,end=full.index[max(0,len(full)-60)],hi
    if mode=='Arsip 2026':
        period=dates[(dates.dt.year==2026)&(dates.dt.month<=4)]
        start,end=period.min(),period.max()
    if mode=='Arsip 2024–25': end=dates[dates.dt.year<=2025].max()
    if mode=='Semua harga': start,end=lo,hi
    if mode=='2021–2025': start,end=lo,pd.Timestamp('2025-12-31')
    if mode=='Kustom':
        chosen=st.date_input('Tanggal sesi',value=default,min_value=lo,max_value=hi)
        if len(chosen)!=2: st.stop()
        start,end=map(pd.Timestamp,chosen)
    if s in available: st.caption(f'Harga sampai {hi:%d %b %Y}  ·  WIB')
    if not raw.empty: st.caption(f'Berita terakhir {raw.published.max():%d %b %Y %H:%M} WIB')
    if live:
        st.caption(f'Harga diambil · {dynamic[s][1]:%d/%m/%Y %H:%M} WIB')
    elif status_path.exists():
        status=json.loads(status_path.read_text())
        st.caption('Pembaruan terakhir · '+status['time']+' WIB')
        if status.get('news_time'):
            st.caption('Pembaruan berita saja · '+status['news_time']+' WIB')
        if status['issues']: st.warning('Kendala pembaruan · '+', '.join(status['issues']))
    st.caption('Riset historis • Bukan rekomendasi investasi')
if page=='Ringkasan' and mode=='Terkini':
    periods={'1M':21,'3M':60,'6M':126,'1Y':252,'3Y':756,'Semua':len(full)}
    span=st.session_state.get('period_chart') or '3M'
    start=full.index[max(0,len(full)-periods[span])]
def back_to_ihsg():
    st.session_state.update(symbol='IHSG',page='Ringkasan',lookup='',
                            window_IHSG='Terkini')
    st.session_state.pop('period_chart',None)

if s!='IHSG' and 'IHSG' in available:
    st.button('Kembali ke IHSG',icon=':material/arrow_back:',key='back_ihsg',
              on_click=back_to_ihsg,type='tertiary')

if s not in available:
    st.title(s+' · Berita dan sentimen')
    st.warning('Harga belum tersedia. Grafik dan prediksi dinonaktifkan. Cari ulang kode untuk mencoba lagi.')
    subset=raw[raw.symbols.str.split(',').map(lambda codes:s in codes).astype(bool)].sort_values('published',ascending=False)
    if subset.empty: st.info('Belum ada berita yang cocok.')
    else:
        st.metric('Sentimen rata-rata seluruh arsip',f'{subset[method].mean():+.2f}')
        for row in subset.head(30).itertuples():
            st.caption(f'{row.published:%d %b %Y} · {labels[getattr(row,method)]}')
            st.link_button(row.title,row.url)
    st.stop()
d=full.loc[start:end]
n=news[news.session.between(start,end)].sort_values('published',ascending=False)
pending=raw.iloc[:0].copy()
if mode=='Terkini' and page in ['Ringkasan','Berita']:
    pending=raw[raw.published.dt.normalize()>=hi].copy()
    if s!='IHSG':
        pending=pending[pending.symbols.str.split(',').map(lambda codes:s in codes).astype(bool)]
    pending=pending.sort_values('published',ascending=False)
    pending['score']=pending[method]
title='Ringkasan pasar' if page=='Ringkasan' else page
months='Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des'.split()
def date_id(date):
    return f'{date.day} {months[date.month-1]} {date.year}'
st.html(f'<div class="mast"><h1>{title}</h1><div class="meta"><strong>{s}</strong>{date_id(start)} – {date_id(end)}</div></div>')
if 'source' in full and full.source.iloc[-1]=='IDX-Dataset':
    st.warning(f'Arsip IDX-Dataset sampai {date_id(hi)}. Harga belum disesuaikan untuk aksi korporasi. Data historis saja.')
    if page=='Lab riset':
        st.info('Prediksi dinonaktifkan sampai harga Yahoo tersedia.')
        st.stop()
elif s in custom:
    st.caption(f'{s} · {custom[s]} · Yahoo Finance · {date_id(hi)}')
if live and (pd.Timestamp.now(tz='Asia/Jakarta').tz_localize(None).normalize()-hi).days>14:
    st.warning('Harga terakhir lebih dari 14 hari lalu. Periksa status perdagangan emiten.')
    if page=='Lab riset':
        st.info('Prediksi dinonaktifkan karena harga tidak mutakhir.')
        st.stop()
if d.empty:
    st.info('Tidak ada sesi perdagangan dalam rentang ini.')
    st.stop()
if not len(n) and page in pages[:4]:
    hint=f' Ada {len(news)} judul di luar periode. Pilih Semua harga untuk melihatnya.' if len(news) else ''
    st.info('Tidak ada berita yang sudah dipasangkan dengan sesi dalam periode ini.'+hint)

def chart(fig,height=355):
    fig.update_layout(height=height,margin=dict(l=24,r=59,t=16,b=38),paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',hovermode='x unified',legend=dict(orientation='h',y=-.18),font_color=muted,hoverlabel=dict(bgcolor=surface,font_color=ink,bordercolor=grid),colorway=[green,blue,red,'#ae802a','#775c86','#528e96'],separators=',.')
    fig.update_yaxes(gridcolor=grid,zerolinecolor=grid)
    fig.update_xaxes(gridcolor=grid,zerolinecolor=grid,automargin=True)
    fig.update_yaxes(automargin=True)
    st.plotly_chart(fig,width='stretch',theme=None,config={'displaylogo':False})

def line(x,y,name,color):
    return go.Scatter(x=x,y=y,name=name,line=dict(width=2.4,color=color),hovertemplate='%{y:,.2f}')

def bars(frame):
    f=frame.dropna(subset=['sent'])
    return go.Bar(x=f.index,y=f.sent,name='Sentimen',marker_color=[colors[np.sign(v)] for v in f.sent])

def feed(rows):
    stories=[]
    for row in rows.itertuples():
        stamp=date_id(row.published)+(' · Kaggle' if 'kaggle.com' in row.url else row.published.strftime(' · %H:%M WIB'))
        stories.append(f'<article class="story"><div class="stamp">{stamp}<span style="color:{colors[row.score]}">{labels[row.score]}</span></div><a href="{escape(row.url,quote=True)}" target="_blank" rel="noopener noreferrer">{escape(row.title)}</a></article>')
    if stories:
        st.html(''.join(stories))

def number(x):
    return f'{x:,.2f}'.translate(str.maketrans(',.','.,'))

if page=='Berita' and len(pending):
    with st.expander(f'{len(pending)} berita menunggu sesi berikutnya'):
        feed(pending)
if page=='Ringkasan':
    def select_symbol(code):
        st.session_state.symbol=code
    main,side=st.columns([2.35,1],gap='small')
    with main:
        with st.container(key='market'):
            last=d.price.iloc[-1]
            change=100*(last/d.price.iloc[0]-1)
            color=green if change>0 else red if change<0 else gray
            unit='poin' if s=='IHSG' else 'IDR'
            st.html(f'<div class="symbol">{s} <small>IDX &nbsp; · &nbsp; 1D</small></div><div class="quote">{number(last)} <small>{unit}</small> <span style="color:{color}">{number(change) if change<=0 else "+"+number(change)}%</span><small> periode</small></div>')
            candle={'open','high','low'}.issubset(d.columns) and d[['open','high','low']].notna().all().all()
            with st.container(horizontal=True,vertical_alignment='center',horizontal_alignment='distribute',key='tools'):
                if mode=='Terkini':
                    st.segmented_control('Rentang grafik',list(periods),default='3M',required=True,key='period_chart',label_visibility='collapsed')
                else:
                    st.caption(f'{len(d)} sesi perdagangan')
                kind=st.segmented_control('Jenis grafik',['Candle','Garis'] if candle else ['Garis'],default='Candle' if candle else 'Garis',required=True,label_visibility='collapsed')
            volume='volume' in d and d.volume.fillna(0).gt(0).any()
            f=make_subplots(rows=2 if volume else 1,cols=1,shared_xaxes=True,vertical_spacing=.03,row_heights=[.82,.18] if volume else [1])
            x=d.index.strftime('%d %b %Y')
            if kind=='Candle':
                f.add_trace(go.Candlestick(x=x,open=d.open,high=d.high,low=d.low,close=d.price,name=s,
                    increasing=dict(line=dict(color=green,width=1.2),fillcolor=green),
                    decreasing=dict(line=dict(color=red,width=1.2),fillcolor=red)),1,1)
                low,high=d.low.min(),d.high.max()
            else:
                trace=line(x,d.price,s,blue)
                trace.update(mode='lines' if len(d)>1 else 'markers',fill='tozeroy',fillcolor='rgba(65,135,255,.09)')
                f.add_trace(trace,1,1)
                low,high=d.price.min(),d.price.max()
            if volume:
                positive=d.price>=d.open if candle else d.price.diff()>=0
                f.add_trace(go.Bar(x=x,y=d.volume,marker_color=np.where(positive,green,red),opacity=.55,name='Volume'),2,1)
                f.update_yaxes(nticks=3,tickformat='.2s',row=2,col=1)
            pad=max((high-low)*.08,high*.001)
            f.update_yaxes(range=[low-pad,high+pad],tickformat=',.0f',row=1,col=1)
            f.update_yaxes(side='right',fixedrange=True)
            f.add_hline(y=last,line_dash='dot',line_color=color,line_width=1,row=1,col=1)
            f.update_xaxes(type='category',rangeslider_visible=False,tickmode='array',tickvals=x[::max(1,int(np.ceil(len(x)/5)))],ticktext=d.index.strftime('%d %b' if len(d)<252 else '%b %y')[::max(1,int(np.ceil(len(x)/5)))],tickangle=0,showspikes=True,spikemode='across',spikecolor=muted)
            f.update_layout(showlegend=False,dragmode='zoom')
            chart(f,370)
            vol=number(d.vol.iloc[-1])+'%' if pd.notna(d.vol.iloc[-1]) else '—'
            st.html(f'<div class="facts"><span>Volatilitas 20 sesi <b>{vol}</b></span><span>Sentimen <b>{number(n.score.mean()) if len(n) else "—"}</b></span><span>Berita <b>{len(n)}</b></span></div>')
        st.subheader('Sentimen berita')
        st.caption(f'{len(n)} judul dari {d.sent.count()} sesi dengan berita · '+('IndoRoBERTa' if method=='ai' else 'Leksikon'))
        if len(n):
            counts=n.score.value_counts().reindex([1,0,-1],fill_value=0)
            segments=''.join(f'<div style="background:{colors[k]};flex:{v}"></div>' for k,v in counts.items() if v)
            legend=''.join(f'<div><span style="color:{colors[k]}">●</span> {labels[k]} &nbsp;<b>{v}</b> ({v/len(n):.0%})</div>' for k,v in counts.items())
            st.html(f'<div class="bar">{segments}</div><div class="mix">{legend}</div>')
            f=go.Figure(bars(d))
            f.update_layout(showlegend=False)
            f.update_yaxes(range=[-1.1,1.1],side='right')
            f.update_xaxes(range=[d.index[0]-pd.Timedelta(hours=12),d.index[-1]+pd.Timedelta(hours=12)],nticks=6)
            chart(f,155)
    with side:
        with st.container(key='watch'):
            st.html(f'<div class="watchhead">Daftar pantauan</div><div class="stamp">Perubahan satu sesi · {date_id(end)}</div>')
            for code in available:
                px=prices(code).loc[:end,'price'].tail(2)
                if len(px)<2: continue
                delta=100*(px.iloc[-1]/px.iloc[0]-1)
                tone=green if delta>0 else red if delta<0 else gray
                with st.container(horizontal=True,vertical_alignment='center',horizontal_alignment='distribute',key='watch_'+code):
                    st.button(code,key='pick_'+code,on_click=select_symbol,args=(code,),type='tertiary',disabled=code==s)
                    st.html(f'<div class="watchvalue">{number(px.iloc[-1])}<b style="color:{tone}">{number(delta) if delta<=0 else "+"+number(delta)}%</b></div>',width='content')
        st.subheader('Berita terbaru' if mode=='Terkini' else 'Berita periode ini')
        if len(pending):
            st.caption(f'{len(pending)} judul menunggu sesi berikutnya dan belum masuk statistik.')
            feed(pending.head(5))
        elif len(n):
            feed(n.head(5))
        else:
            st.caption('Belum ada judul untuk pilihan ini.')
elif page=='Sentimen' and len(n):
    st.subheader('Rata-rata harian · −1 hingga +1')
    chart(go.Figure(bars(d)))
    f=go.Figure()
    for i,label in labels.items():
        counts=n[n.score==i].groupby('session').size()
        f.add_bar(x=counts.index,y=counts.values,name=label,marker_color=colors[i])
    st.subheader('Jumlah judul per sesi')
    chart(f.update_layout(barmode='stack'))
elif page=='Volatilitas':
    f=go.Figure(line(d.index,d.vol,'20 sesi · tahunan (%)',blue))
    high=d[d.vol>d.vol.quantile(.9)]
    f.add_scatter(x=high.index,y=high.vol,mode='markers',marker_color=red,name='Di atas persentil 90 periode')
    chart(f)
    st.subheader('Return log harian (%)')
    chart(go.Figure(go.Bar(x=d.index,y=100*d.ret,marker_color=np.where(d.ret<0,red,green))))
elif page=='Berita' and len(n):
    q=st.text_input('Cari kata dalam judul')
    selected=st.multiselect('Nada berita',list(labels.values()),list(labels.values()))
    items=n[n.title.str.contains(q,case=False,regex=False)&n.score.map(labels).isin(selected)]
    st.caption(f'{len(items)} judul • CNBC Indonesia, ANTARA dan Google News. Untuk 2024–25, tautan membuka dataset Kaggle.')
    if len(items):
        p=st.number_input('Halaman',1,max(1,(len(items)+9)//10))
        feed(items.iloc[(p-1)*10:p*10])
elif page=='Perbandingan':
    if len(available)<2:
        st.info('Tambahkan saham lewat pencarian untuk membandingkannya dengan IHSG.')
    choices=st.multiselect('Pilih minimal dua instrumen',available,list(dict.fromkeys([s]+available[:4])))
    if len(choices)>=2:
        frame=pd.concat({k:prices(k).adj for k in choices},axis=1).loc[start:end].dropna()
        if len(frame)<3:
            st.info('Sesi bersama belum cukup.')
        else:
            f=go.Figure()
            for k in choices: f.add_scatter(x=frame.index,y=100*frame[k]/frame[k].iloc[0],name=k)
            st.subheader('Kinerja sejak sesi bersama pertama · basis 100')
            chart(f)
            corr=np.log(frame).diff().corr()
            st.subheader('Korelasi return harian')
            chart(go.Figure(go.Heatmap(x=choices,y=choices,z=corr.values,zmin=-1,zmax=1,colorscale=[red,surface,green],texttemplate='%{z:.2f}')),440)
elif page=='Lab riset':
    st.subheader(f'{s} · Prediksi lima sesi berikutnya')
    path=DATA/f'{s}-{method}.parquet'
    results=None
    if path.exists() and (cloud or path.stat().st_mtime>=max((DATA/'news.db').stat().st_mtime,(DATA/f'{s}.parquet').stat().st_mtime)):
        results=pd.read_parquet(path)
    relevant=raw if s=='IHSG' else raw[raw.symbols.str.split(',').map(lambda codes:s in codes).astype(bool)]
    if live:
        results,(g,aug,count,tone)=ondemand.volatility(full,relevant)
    elif cloud:
        forecast_row=pd.read_parquet(DATA/f'{s}-{method}-forecast.parquet').iloc[0]
        g,aug,count,tone=forecast_row.g,forecast_row.aug,int(forecast_row.n),forecast_row.tone
    else:
        g,aug,count,tone=latest(full,relevant,method,results)
    st.caption(f'Harga terakhir {hi:%d %b %Y}. Filter periode hanya berlaku untuk uji historis volatilitas.')
    @st.cache_data(max_entries=32,show_spinner='Menguji model arah harga…')
    def direction_forecast(close,features):
        return compare(close,features)
    with st.container():
        st.subheader('Probabilitas arah harga')
        features=news_features(full.index,raw,method,s)
        if cloud and not live:
            outcome=None
            if forecast_row['size']:
                base=forecast_row[['p0','p1','p2']].to_numpy()
                combo=forecast_row[['q0','q1','q2']].to_numpy()
                trials=pd.read_parquet(DATA/f'{s}-{method}-trials.parquet')
                outcome=base,None if np.isnan(combo).any() else combo,int(forecast_row['size']),trials
        else:
            outcome=direction_forecast(full.price,features)
        source='IndoRoBERTa' if method=='ai' else 'Leksikon'
        if outcome is None:
            st.info('Belum cukup riwayat harga untuk melatih model arah.')
        else:
            price,combo,size,trials=outcome
            recent=int(features.headlines.iloc[-1])
            st.write(f'Penutupan sesi ke-5 dibandingkan dengan {full.price.iloc[-1]:,.2f} '+('poin' if s=='IHSG' else 'rupiah per saham'))
            for name,probs in [('Harga saja',price),('Harga + sentimen · '+source,combo)]:
                if probs is None:
                    st.info('Model gabungan menunggu minimal 15 sesi latih dengan berita dan satu periode uji lengkap.')
                    continue
                st.markdown('**'+name+'**')
                down,flat,up=probs
                a,b,c=st.columns(3)
                a.metric('▲ Naik',f'{up:.1%}')
                b.metric('▼ Turun',f'{down:.1%}')
                c.metric('Tetap',f'{flat:.1%}')
            st.caption(f'{size:,} contoh latih · {recent} judul dalam 7 hari hingga {hi:%d %b %Y} pukul 19.00 WIB. Estimasi dapat berubah saat data diperbarui.')
            if not recent:
                st.info('Tidak ada berita terbaru yang cocok. Model gabungan memakai indikator ketiadaan berita.')
            st.subheader('Perbandingan akurasi arah')
            if method=='ai':
                st.caption('IndoRoBERTa pernah dilatih pada arsip Kaggle 2024–25. Hasil retrospektif ini dapat bias. Pilih Leksikon untuk pembanding tanpa pelatihan pada arsip tersebut.')
            if len(trials):
                only_news=st.checkbox('Hanya periode dengan berita',value=True,key='direction_news_only')
                scored=trials[trials.headlines>0] if only_news else trials
                if len(scored):
                    st.caption(f'{len(scored)} dari {len(trials)} periode berpasangan · {scored.date.min():%d %b %Y} – {scored.end.max():%d %b %Y} · lima sesi tanpa tumpang tindih')
                    delta=100*(scored.correct_news.mean()-scored.correct.mean())
                    st.write(f'Selisih akurasi model gabungan terhadap harga saja **{delta:+.2f} poin persentase**')
                    rows=[]
                    for name,correct,loss in [('Harga saja','correct','brier'),('Harga + '+source,'correct_news','brier_news'),('Frekuensi historis','baseline_correct','baseline_brier')]:
                        rows.append({'Model':name,'Akurasi':f'{scored[correct].mean():.2%}','Benar':f'{scored[correct].sum()} / {len(scored)}','Brier':round(scored[loss].mean(),4)})
                    st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
                    if len(scored)<30:
                        st.warning('Sampel kecil. Selisih akurasi dapat berubah tajam dengan beberapa hasil baru.')
                    if scored.brier_news.mean()>=scored.baseline_brier.mean():
                        st.caption('Skor Brier model gabungan belum mengungguli frekuensi historis.')
                    with st.expander('Metode dan hasil tiap periode'):
                        st.write('Kedua regresi logistik dilatih ulang pada tanggal dan target yang sama. Model harga memakai perubahan harga 1, 5, 20 dan 60 sesi, volatilitas dan tren. Model gabungan menambah rata-rata sentimen dan indikator ada berita. Judul tanpa jam baru dihitung mulai hari berikutnya.')
                        st.caption('Maksimal 100 periode terakhir. Perbandingan dimulai setelah 15 sesi latih dengan berita. Akurasi memakai kelas paling mungkin. Brier lebih rendah lebih baik. Tetap berarti harga sama persis. Kelas tanpa contoh mendapat 0%. Kalibrasi belum terverifikasi.')
                        st.dataframe(scored[['date','end','headlines','up','up_news','actual','correct','correct_news']],hide_index=True,width='stretch')
                        st.download_button('Unduh perbandingan CSV',scored.to_csv(index=False),f'{s}-{method}-arah.csv')
                else:
                    st.info('Tidak ada periode uji dengan berita. Nonaktifkan filter di atas untuk melihat semua periode berpasangan.')
            else:
                st.info('Belum ada periode uji berpasangan yang memenuhi syarat.')
    st.subheader('Volatilitas lima sesi')
    a,b,c=st.columns(3)
    a.metric('GARCH · tahunan',f'{g:.2f}%' if np.isfinite(g) else '—')
    b.metric('GARCH + sentimen · tahunan',f'{aug:.2f}%' if np.isfinite(aug) else '—')
    c.metric(f'Sentimen · {count} judul',f'{tone:+.2f}' if count else '—')
    if not np.isfinite(g):
        st.warning('GARCH belum dapat diestimasi. Periksa 250 return terakhir dan konvergensi model.')
    elif not count:
        st.info('Belum ada berita baru yang cocok. Prediksi menggunakan harga saja.')
    elif not np.isfinite(aug):
        st.info('Koreksi sentimen menunggu riwayat uji terkini dengan minimal 15 target selesai. Prediksi GARCH tetap tersedia.')
    st.caption('Volatilitas menunjukkan besarnya fluktuasi dalam skala tahunan. Koreksi sentimen dapat berubah saat berita masuk.')
    st.divider()
    st.subheader('Uji historis · prediksi vs aktual')
    if method=='ai': st.warning('Model bahasa dilatih dengan arsip Kaggle 2024–25. Hasil AI bersifat retrospektif, termasuk saat koreksi Ridge belajar dari arsip tersebut. Gunakan leksikon sebagai pembanding independen.')
    st.caption('Uji berjalan dengan riwayat sebelum periode terpilih. Target mencakup sesi berita dan empat sesi setelahnya. Nilai MAE dan QLIKE lebih kecil lebih baik.')
    if results is not None:
        sample=results[results.date.between(start,end)]
        if len(sample)>=10 and sample.sent.std()>0:
            import statsmodels.api as sm
            fit=sm.OLS(sample.actual,sm.add_constant(sample.sent)).fit(cov_type='HAC',cov_kwds={'maxlags':4})
            st.write(f'Regresi eksploratif · N={len(sample)} · koefisien sentimen {fit.params.sent:.2f} · p HAC {fit.pvalues.sent:.3f}')
            st.caption('Target bisa berakhir setelah batas tanggal filter. HAC menggunakan empat lag observasi berita.')
        if sample.dropna().empty and not results.dropna().empty:
            last=results.dropna().iloc[-1]
            st.info(f'Belum ada pasangan prediksi dan aktual dalam filter. Uji perlu lima sesi harga sejak sesi berita. Uji terakhir dimulai {last.date:%d %b %Y} dan selesai {last.end:%d %b %Y}.')
            if st.checkbox('Tampilkan seluruh riwayat uji di luar filter',value=True):
                sample=results
                st.caption('Tabel, grafik dan CSV berikut mencakup seluruh riwayat.')
        test=sample.dropna()
        if len(test):
            st.dataframe(metrics(test),hide_index=True,width='stretch')
            f=go.Figure()
            for k,col in zip(['actual','GARCH','augmented'],[gray,blue,green]): f.add_trace(line(test.date,test[k],k,col))
            chart(f)
            st.download_button('Unduh hasil CSV',test.to_csv(index=False),'backtest.csv')
        elif results.dropna().empty: st.info('Data pelatihan belum cukup untuk perbandingan kedua model.')
    else: st.info('Belum ada hasil terkini. Butuh minimal 20 sesi berita dan eksekusi research.py.')
    st.warning('Sampel pendek dan target bertumpang tindih. Hasil eksploratif, tanpa kesimpulan kausal.')
    if (DATA/'labels.csv').exists():
        total,f1=evaluate(method)
        st.write(f'Anotasi manual seluruh arsip · {total} judul · Macro F1 '+(f'{f1:.3f}' if f1 is not None else 'belum tersedia untuk tiga kelas'))
elif page=='Metodologi':
    st.markdown("""
### Data dan waktu
Harga penutupan dari Yahoo Finance, dalam poin untuk IHSG dan rupiah untuk saham. Return memakai harga disesuaikan. [Arsip Mendeley 2026](https://doi.org/10.17632/xtckdsgpzt.1) berisi berita bertag IHSG. [Arsip Kaggle 2024–25](https://www.kaggle.com/datasets/triagungj/cnbc-indonesia-stock-news-sentiment-dataset) hanya memiliki tanggal dan judul. Tautan Kaggle membuka dataset. Untuk indeks, kami ambil semua berita Mendeley dan judul Kaggle yang menyebut IHSG. Emiten hanya mendapat berita bila kode atau alias muncul di judul. Satu judul bisa menyebut beberapa emiten.

Waktu publikasi diasumsikan WIB. Semua berita masuk sesi harga pertama setelah tanggal publikasi. Grafik memakai tanggal sesi. Berita setelah sesi terakhir menunggu pembaruan harga.

### Pengukuran
[Leksikon lokal atau IndoRoBERTa finansial](https://huggingface.co/will702/indo-roBERTa-financial-sentiment-v2) memberi label −1, 0, +1 per judul. Model menilai nada seluruh judul. Rata-rata ringkasan berbobot judul, grafik berbobot sesi. Label belum tentu mencerminkan dampak pada emiten.

Volatilitas historis = simpangan baku 20 return log × √252 × 100. Target = akar rata-rata kuadrat lima return × √252 × 100. GARCH(1,1) memakai 250 return sebelum sesi. Augmented mengoreksi log rasio target terhadap prediksi GARCH dengan regresi Ridge atas sentimen positif dan negatif. Hanya target yang sudah selesai digunakan untuk pelatihan.

### Batas interpretasi
Berita dapat merespons harga. Cakupan arsip terbatas dan ketiadaan judul tidak menjamin ketiadaan peristiwa. Model bahasa belum divalidasi terhadap anotasi manusia di sampel ini.
""")
    st.markdown('Direktori dan cadangan harga dari [IDX-Dataset oleh Bramanditya Adi Prabowo](https://github.com/Pholenk/IDX-Dataset) · ODbL. Daftar historis bisa memuat emiten yang tidak lagi aktif. Kode di luar direktori dapat dicari langsung.')
    if cloud:
        st.caption('Emiten tambahan memakai berita yang dimuat saat dibuka. Direktori historis bukan daftar pencatatan aktif.')
    else:
        st.dataframe(pd.DataFrame({'Instrumen':available,'Judul di seluruh arsip':[len(panel(k,method,raw)[1]) for k in available]}),hide_index=True)
