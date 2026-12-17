import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from pipeline import DATA,align,clean,lex,mentions,prices
from research import metrics

@pytest.mark.skipif(not (DATA/'news.db').exists(),reason='Needs local snapshot')
def test_batch_watch(tmp_path,monkeypatch):
    import catalog,pipeline
    monkeypatch.setattr(catalog,'DATA',tmp_path)
    monkeypatch.setattr(pipeline,'ALIASES',pipeline.ALIASES.copy())
    original=catalog.saved()
    with pytest.raises(ValueError):
        catalog.forget_many(['BBCA','IHSG'])
    assert catalog.saved()==original
    app=AppTest.from_file('app.py',default_timeout=90).run()
    assert app.button(key='review_batch').disabled
    assert not any(w.key=='remove_IHSG' for w in app.checkbox)
    app.checkbox(key='pick_all').check().run()
    assert all(app.checkbox(key='remove_'+c).value for c in original)
    app.checkbox(key='remove_BBCA').uncheck().run()
    assert not app.checkbox(key='pick_all').value
    app.button(key='review_batch').click().run()
    app.button(key='cancel_batch').click().run()
    assert catalog.saved()==original
    app.button(key='review_batch').click().run()
    app.button(key='confirm_batch').click().run()
    assert not app.exception and list(catalog.saved())==['BBCA']
    app.checkbox(key='pick_all').check().run()
    app.button(key='review_batch').click().run()
    app.button(key='confirm_batch').click().run()
    assert not catalog.saved() and app.selectbox(key='symbol').options==['IHSG']

@pytest.mark.skipif(not (DATA/'news.db').exists(),reason='Needs local snapshot')
def test_remove_watch(tmp_path,monkeypatch):
    import catalog
    import pipeline
    monkeypatch.setattr(catalog,'DATA',tmp_path)
    monkeypatch.setattr(pipeline,'ALIASES',pipeline.ALIASES.copy())
    catalog.remember('SMDR','Samudera Indonesia Tbk.')
    catalog.remember('BIPI','Astrindo Nusantara Infrastruktur Tbk.')
    with pytest.raises(ValueError):
        catalog.forget('IHSG')
    app=AppTest.from_file('app.py',default_timeout=90).run()
    app.selectbox(key='symbol').select('SMDR').run()
    assert 'SMDR' in catalog.saved()
    app.checkbox(key='remove_SMDR').check().run()
    app.button(key='review_batch').click().run()
    app.button(key='confirm_batch').click().run()
    assert not app.exception
    assert app.selectbox(key='symbol').value=='IHSG'
    assert app.radio(key='page').value=='Ringkasan'
    assert 'SMDR' not in app.selectbox(key='symbol').options
    assert list(catalog.saved())==catalog.DEFAULTS[1:]+['BIPI']
    assert not catalog.forget('SMDR')
    catalog.remember('SMDR','Samudera Indonesia Tbk.')
    app.run()
    assert 'SMDR' in app.selectbox(key='symbol').options

@pytest.mark.skipif(not (DATA/'news.db').exists(),reason='Needs local snapshot')
def test_back_to_ihsg():
    app=AppTest.from_file('app.py',default_timeout=90).run()
    code='SMDR' if 'SMDR' in app.selectbox(key='symbol').options else 'BBCA'
    app.text_input(key='lookup').set_value(code).run()
    next(b for b in app.button if b.label=='Buka saham').click().run()
    assert app.selectbox(key='symbol').value==code
    app.radio(key='page').set_value('Berita').run()
    app.button(key='back_ihsg').click().run()
    assert not app.exception
    assert app.selectbox(key='symbol').value=='IHSG'
    assert app.radio(key='page').value=='Ringkasan'
    assert app.text_input(key='lookup').value==''
    assert not any(b.key=='back_ihsg' for b in app.button)

def test_search_and_persistence(tmp_path,monkeypatch):
    import catalog
    monkeypatch.setattr(catalog,'DATA',tmp_path)
    items={'BPFI':'Woori Finance','BPTR':'Batavia Prosperindo Trans','ICBP':'Indofood CBP'}
    assert catalog.search('bp',items)==['BPFI','BPTR','ICBP']
    assert catalog.search(' batavia ',items)==['BPTR']
    assert catalog.search('bptr.jk',items)==['BPTR']
    with pytest.raises(ValueError): catalog.remember('../BP','Invalid')
    catalog.remember('BPTR',items['BPTR'])
    catalog.remember('BPTR',items['BPTR'])
    assert catalog.saved()['BPTR']==items['BPTR']

@pytest.mark.skipif(not (DATA/'news.db').exists(),reason='Needs local snapshot')
def test_ihsg_only(tmp_path,monkeypatch):
    import catalog, pipeline, sqlite3
    monkeypatch.setattr(catalog,'DATA',tmp_path)
    monkeypatch.setattr(pipeline,'ALIASES',pipeline.ALIASES.copy())
    with sqlite3.connect(tmp_path/'watch.db') as db:
        db.execute('CREATE TABLE watch(code TEXT PRIMARY KEY,name TEXT)')
        db.execute("INSERT INTO watch VALUES ('SMDR','Samudera Indonesia')")
    assert len(catalog.saved())==11
    for code in catalog.saved():
        if code!='BBCA': catalog.forget(code)
    app=AppTest.from_file('app.py',default_timeout=90).run()
    app.selectbox(key='symbol').select('BBCA').run()
    app.checkbox(key='pick_all').check().run()
    app.button(key='review_batch').click().run()
    app.button(key='confirm_batch').click().run()
    assert not app.exception and not catalog.saved()
    assert app.selectbox(key='symbol').options==['IHSG']
    assert 'BBCA' not in pipeline.ALIASES
    app.radio(key='page').set_value('Perbandingan').run()
    assert not app.exception and app.info
    catalog.remember('BBCA','Bank Central Asia')
    app.run()
    assert app.selectbox(key='symbol').options==['IHSG','BBCA']

def test_alternative_price(tmp_path,monkeypatch):
    import prices
    monkeypatch.setattr(prices,'DATA',tmp_path)
    monkeypatch.setattr(prices,'fetch',lambda code: (_ for _ in ()).throw(TimeoutError()))
    monkeypatch.setattr(prices,'fallback',lambda code:pd.DataFrame(dict(date=[pd.Timestamp('2026-05-29')],price=[72],adj=[72],source=['IDX-Dataset'])))
    prices.add_prices('BPTR')
    assert pd.read_parquet(tmp_path/'BPTR.parquet').source.iloc[0]=='IDX-Dataset'

def test_news_window_and_pairing():
    from direction import compare,news_features
    idx=pd.bdate_range('2021-01-01',periods=360)
    t=idx[-2]
    n=pd.DataFrame({'url':['https://example.org']*3+['https://www.kaggle.com/x'],
        'title':['IHSG']*4,'symbols':['BBCA','BBCA','BBRI','BBCA'],
        'published':[t+pd.Timedelta(hours=19),t+pd.Timedelta(hours=20),t,t],
        'lex':[1,-1,-1,-1]})
    f=news_features(idx,n,'lex','BBCA')
    assert f.loc[t,'headlines']==1 and f.loc[t,'tone']==1
    assert f.iloc[-1].headlines==3 and f.iloc[-1].tone==pytest.approx(-1/3)
    assert f.iloc[-3].covered==0
    c=pd.Series(np.random.default_rng(42).integers(90,101,len(idx)),index=idx)
    assert compare(c,f)[1] is None
    f['covered']=1
    f['tone']=np.sin(np.arange(len(idx)))
    _,p,_,paired=compare(c,f)
    assert p.sum()==pytest.approx(1) and len(paired)>0
    assert paired.date.is_unique and paired.end.iloc[-1]==idx[-1]
    assert paired[['up_news','down_news','flat_news']].sum(axis=1).round(6).eq(1).all()

def test_direction_no_lookahead():
    from direction import dataset, estimate, forecast
    close=pd.Series(np.random.default_rng(21).integers(90,101,400),index=pd.bdate_range('2021-01-01',periods=400))
    x,y=dataset(close)
    assert y.tail(5).isna().all()
    assert y.iloc[350]==np.sign(close.iloc[355]-close.iloc[350])
    p,_,size=estimate(x,y,350)
    assert size==286 and p.sum()==pytest.approx(1) and (p>=0).all()
    close.iloc[351:]=1000
    assert estimate(*dataset(close),350)[0]==pytest.approx(p)
    assert forecast(close.iloc[:300]) is None
    _,_,trials=forecast(close)
    assert trials.end.iloc[-1]==close.index[-1]
    assert trials.date.iloc[1:].tolist()==trials.end.iloc[:-1].tolist()

def test_rss(monkeypatch,tmp_path):
    import daily
    monkeypatch.setattr(daily,'saved',lambda: {'SMDR':'Samudera Indonesia Tbk.'})
    xml=b"""<rss><channel><item><title>IHSG naik - Publisher</title>
    <source>Publisher</source><link>https://example.org/a</link>
    <pubDate>Fri, 03 Jan 2025 18:00:00 GMT</pubDate></item>
    <item><title>BBCA</title><link>https://example.org/b</link></item></channel></rss>"""
    monkeypatch.setattr(daily,'DATA',tmp_path)
    response=type('Feed',(),dict(content=xml,raise_for_status=lambda self:None))()
    monkeypatch.setattr(daily.requests,'get',lambda *a,**k:response)
    assert daily.collect()==daily.collect()==[]
    cache=tmp_path/'rss.parquet'
    frame=pd.read_parquet(cache)
    assert frame.title.tolist()==['IHSG naik']
    assert frame.published.iloc[0]==pd.Timestamp('2025-01-04 01:00')
    response.content=b'broken'
    assert set(daily.collect())==set(daily.FEEDS)|{'SMDR'}
    pd.testing.assert_frame_equal(frame,pd.read_parquet(cache))

def test_text():
    assert lex('IHSG anjlok')==-1 and lex('IHSG naik')==1 and lex('IHSG')==0
    assert mentions('BBCA dan Bank Mandiri')=='BBCA,BMRI'
    assert mentions('BRIGHT')==''
    row=dict(title='BBCA naik',published=pd.Timestamp('2025-01-03 09:00'),url='https://example.org')
    n=clean(pd.DataFrame([row,row]))
    assert len(n)==1
    sessions=pd.to_datetime(['2025-01-03','2025-01-06'])
    assert align(n,sessions,'BBCA','lex').session.iloc[0]==sessions[1]
    assert align(n,sessions,'BBRI','lex').empty
    assert align(n,sessions[:1],'IHSG','lex').empty

def test_returns(tmp_path,monkeypatch):
    monkeypatch.setattr('pipeline.DATA',tmp_path)
    x=np.exp(np.arange(31)*.01)
    pd.DataFrame(dict(date=pd.date_range('2020-01-01',periods=len(x)),adj=x,price=x)).to_parquet(tmp_path/'X.parquet')
    d=prices('X')
    assert d.ret.iloc[1]==pytest.approx(.01)
    assert d.vol.iloc[-1]==pytest.approx(0)
    assert d.future.iloc[0]==pytest.approx(np.sqrt(252))
    assert d.future.tail(5).isna().all()

def test_loss():
    a=pd.DataFrame(dict(actual=[10],GARCH=[10],augmented=[20]))
    m=metrics(a)
    assert m.MAE.tolist()==[0,10] and m.QLIKE.iloc[0]==0

@pytest.mark.skipif(not (DATA/'news.db').exists(),reason='Needs local snapshot')
def test_pages():
    app=AppTest.from_file('app.py',default_timeout=90).run()
    assert not app.exception
    for page in app.radio[0].options:
        app.radio[0].set_value(page).run()
        assert not app.exception,page
        if page=='Lab riset':
            assert len(app.metric)==9 and app.metric[0].value.endswith('%')
            assert app.dataframe[0].value['Model'].iloc[0]=='Harga saja'
    app.radio[0].set_value('Berita').run()
    app.selectbox[2].select('Arsip 2026').run()
    next(w for w in app.text_input if w.label=='Cari kata dalam judul').set_value('ihsg').run()
    assert not app.exception
    app.selectbox[0].select('BBNI').run()
    app.selectbox[1].select('lex').run()
    app.selectbox[2].select('Arsip 2026').run()
    assert not app.exception and app.info
    app.selectbox[2].select('2021–2025').run()
    assert not app.exception

def test_no_future_training():
    from research import backtest
    ret=pd.Series(np.random.default_rng(42).normal(0,.01,290),index=pd.bdate_range('2020-01-01',periods=290))
    d=pd.DataFrame(dict(ret=ret,future=15.,sent=np.nan))
    d.loc[d.index[251:],'sent']=.5
    a=backtest(d)
    first=a.dropna().iloc[0]
    assert len(a[a.end<first.date])==15
    d.loc[d.index>=first.date-pd.Timedelta(days=1),'future']=90.
    d.loc[first.date:,'ret']=.1
    b=backtest(d)
    assert b.dropna().iloc[0].augmented==pytest.approx(first.augmented)

def test_latest_forecast(monkeypatch):
    import research
    monkeypatch.setattr(research,'garch_forecast',lambda r:20.)
    cutoff=pd.Timestamp('2026-01-05')
    d=pd.DataFrame({'ret':[.01]},index=[cutoff])
    news=pd.DataFrame({'published':[cutoff-pd.Timedelta(days=1),cutoff],'lex':[-1,1]})
    history=pd.DataFrame({'end':[cutoff]*15,'actual':[22.]*15,'GARCH':[20.]*15,'sent':[1.]*15})
    g,aug,n,tone=research.latest(d,news,'lex',history)
    assert g==20 and aug>g and n==1 and tone==1
    assert np.isnan(research.latest(d,news.iloc[:1],'lex',history)[1])
    history.loc[14,'end']=cutoff+pd.Timedelta(days=1)
    assert np.isnan(research.latest(d,news,'lex',history)[1])

def test_outage(tmp_path,monkeypatch):
    import prices as p
    monkeypatch.setattr(p,'SYMBOLS',['X'])
    monkeypatch.setattr(p,'DATA',tmp_path)
    monkeypatch.setattr(p,'fetch',lambda _: (_ for _ in ()).throw(TimeoutError()))
    dest=tmp_path/'X.parquet'
    dest.write_bytes(b'old')
    p.refresh()
    assert dest.read_bytes()==b'old'
