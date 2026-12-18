import json

import pandas as pd
import pytest

import freshness


@pytest.fixture
def market(tmp_path,monkeypatch):
    monkeypatch.setenv('NUSA_EXTRA_SYMBOLS','')
    universe,_=freshness.target_universe()
    (tmp_path/'universe.json').write_text(json.dumps(universe))
    for code in ['IHSG',*universe]:
        pd.DataFrame({'date':[TODAY.normalize().tz_localize(None)]}).to_parquet(tmp_path/f'{code}.parquet')
    return tmp_path


TODAY=pd.Timestamp('2026-12-18 19:30',tz='Asia/Jakarta')


def test_current_and_holiday(market,monkeypatch):
    calls=[]
    def last(code,cutoff):
        calls.append(code)
        return TODAY.date()
    monkeypatch.setattr(freshness,'latest_close',last)
    assert freshness.refresh_reason(market,TODAY) is None
    assert not calls
    assert freshness.refresh_reason(market,TODAY+pd.Timedelta(days=1)) is None
    assert calls==['IHSG']
    monkeypatch.setenv('NUSA_EXTRA_SYMBOLS','{"BUVA":"Bukit Uluwatu Villa"}')
    assert freshness.refresh_reason(market,TODAY)


def test_lagging_symbol(market,monkeypatch):
    pd.DataFrame({'date':[pd.Timestamp('2026-12-17')]}).to_parquet(market/'BBCA.parquet')
    monkeypatch.setattr(freshness,'latest_close',lambda code,cutoff: TODAY.date())
    assert 'BBCA' in freshness.refresh_reason(market,TODAY)
    assert freshness.refresh_reason(market,TODAY-pd.Timedelta(hours=2)) is None


def test_new_session_and_timeout(market,monkeypatch):
    tomorrow=TODAY+pd.Timedelta(days=3)
    monkeypatch.setattr(freshness,'latest_close',lambda code,cutoff: tomorrow.date())
    assert 'IHSG' in freshness.refresh_reason(market,tomorrow)
    def timeout(*args):
        raise freshness.requests.Timeout()
    monkeypatch.setattr(freshness,'latest_close',timeout)
    assert 'Cannot verify' in freshness.refresh_reason(market,tomorrow)


def test_news_preserves_market_files(tmp_path,monkeypatch):
    import daily,cloud_job,model,pipeline
    monkeypatch.setattr(daily,'collect',lambda:[])
    monkeypatch.setattr(model,'download',lambda:None)
    monkeypatch.setattr(pipeline,'ingest',lambda ai:None)
    monkeypatch.setattr(pipeline,'articles',lambda:pd.DataFrame([dict(title='IHSG naik',published=TODAY,url='https://example.org',ai=1,lex=1)]))
    (tmp_path/'status.json').write_text('{"issues":[],"time":"original"}')
    for name in ['IHSG.parquet','BBCA-ai-forecast.parquet','BBCA-ai-trials.parquet']:
        (tmp_path/name).write_bytes(b'unchanged')
    cloud_job.news_only(tmp_path)
    out=tmp_path/'release'
    for name in ['IHSG.parquet','BBCA-ai-forecast.parquet','BBCA-ai-trials.parquet']:
        assert (out/name).read_bytes()==b'unchanged'
    assert json.loads((out/'status.json').read_text())['time']=='original'
    assert len(pd.read_parquet(out/'articles.parquet'))==1
