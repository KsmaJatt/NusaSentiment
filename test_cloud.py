import hashlib
import io
import json
import zipfile

import pytest
from streamlit.testing.v1 import AppTest

from catalog import DATA
import snapshot


def test_bundle(tmp_path):
    for name in ['articles.parquet','IHSG.parquet','status.json','watch.db','labels.csv','secrets.toml']:
        (tmp_path/name).write_bytes(b'test')
    (tmp_path/'universe.json').write_text('{}')
    rev,body=snapshot.encode(tmp_path)
    dest=tmp_path/'dest'
    dest.mkdir()
    snapshot.unpack(dest,rev,body)
    assert {f.name for f in dest.iterdir()}=={'articles.parquet','IHSG.parquet','status.json','universe.json'}
    with pytest.raises(ValueError):
        snapshot.unpack(dest,'bad',body)
    buf=io.BytesIO(body)
    with zipfile.ZipFile(buf,'a') as z: z.writestr('../bad','bad')
    data=buf.getvalue()
    with pytest.raises(ValueError):
        snapshot.unpack(dest,hashlib.sha256(data).hexdigest(),data)


@pytest.mark.skipif(not (DATA/'release'/'universe.json').exists(),reason='Run after cloud_job.py compute')
def test_streamlit_cloud(monkeypatch):
    rev,body=snapshot.encode(DATA/'release')
    monkeypatch.setattr(snapshot,'revision',lambda dsn:rev)
    def restore(dsn,folder):
        snapshot.unpack(folder,rev,body)
        return rev
    monkeypatch.setattr(snapshot,'restore',restore)
    def session():
        app=AppTest.from_file('cloud_app.py',default_timeout=120)
        app.secrets['SUPABASE_READER_DSN']='test-only'
        app.run()
        assert not app.exception and not app.error
        return app
    app=session()
    for name in app.radio(key='page').options:
        app.radio(key='page').set_value(name).run()
        assert not app.exception,name
        if name=='Lab riset':
            assert len(app.metric)>=6
    app.radio(key='page').set_value('Ringkasan').run()
    app.checkbox(key='remove_BBCA').check().run()
    app.button(key='review_batch').click().run()
    app.button(key='confirm_batch').click().run()
    assert 'BBCA' not in app.selectbox(key='symbol').options
    assert 'BBCA' in session().selectbox(key='symbol').options
    assert 'BBCA' in json.loads((DATA/'release'/'universe.json').read_text())
