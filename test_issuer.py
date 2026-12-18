import pandas as pd
import pytest

import pipeline
from issuer import is_petrindo, sentiment_text


@pytest.mark.parametrize('title,matched,score', [
    ('IDX:CUAN',True,0),
    ('CUAN',True,0),
    ('cuan',False,1),
    ('BREN-CUAN Salah Harga',True,0),
    ('Petrindo Jaya Kreasi (CUAN) gelar RUPS',True,0),
    ('Dirut CUAN beli saham',True,0),
    ('Anak usaha CUAN lakukan ekspansi',True,0),
    ('Saham CUAN anjlok',True,-1),
    ('CUAN naik 5%',True,1),
    ('Saham CUAN bikin investor panen cuan',True,1),
    ('Petrindo (CUAN) turun, investor lain raih cuan',True,0),
    ('Dari Hobi Jadi Cuan',False,1),
    ('Gerakan CUAN dan Green Policing',False,1),
    ('Panen CUAN dari saham BBCA',False,1),
    ('IHSG anjlok, peluang cuan dari emas',False,0),
    ('CUAN.JK melemah',True,-1),
    ('BEI depak CUAN dari LQ45',True,0),
    ('HRUM dan CUAN ekspansi',True,0),
    ('CUAN dari saham lain',False,1),
    ('Acuan suku bunga',False,0),
])
def test_cuan(title,matched,score):
    assert is_petrindo(title)==matched
    assert pipeline.lex(title)==score


def test_cuan_sources_preserve_titles(monkeypatch):
    import ondemand
    from daily import news_url
    from urllib.parse import parse_qs,urlparse
    monkeypatch.setattr(pipeline,'ALIASES',{'CUAN':'CUAN'})
    titles=['Panen cuan dari saham lain','Saham CUAN turun','Petrindo gelar RUPS']
    rows=pd.DataFrame({'title':titles,'url':['https://example.org/'+str(i) for i in range(3)],
                       'published':pd.date_range('2026-01-01',periods=3)})
    cleaned=pipeline.clean(rows)
    assert cleaned.symbols.tolist()==['','CUAN','CUAN']
    news=ondemand.stories(rows,'CUAN','CUAN',[])
    assert news.title.tolist()==titles[1:]
    assert news.lex.tolist()==[-1,0]
    assert 'Petrindo' in parse_qs(urlparse(news_url('CUAN','CUAN')).query)['q'][0]
    assert sentiment_text('Saham CUAN bikin cuan')=='Saham Petrindo bikin cuan'


def test_cuan_old_ai_cache(tmp_path,monkeypatch):
    import model
    monkeypatch.setattr(pipeline,'DATA',tmp_path)
    title='Saham CUAN turun'
    rows=pd.DataFrame([dict(title=title,url='https://example.org',published=pd.Timestamp('2026-01-01'))])
    rows[['title']].assign(ai=1).to_parquet(tmp_path/'scores.parquet')
    seen=[]
    monkeypatch.setattr(model,'predict',lambda titles:seen.extend(titles) or [-1])
    for ai in [True,True,False]:
        pipeline.merge_articles(rows,ai)
        record=pipeline.articles().iloc[0]
        assert record.title==title and record.ai==-1
    assert seen==['Saham Petrindo turun']
