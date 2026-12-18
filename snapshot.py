"""Private Supabase Postgres transport. No SQL credentials in the bundle."""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

LIMIT=32*1024**2
ALLOWED=re.compile(r'(?:articles\.parquet|status\.json|universe\.json|[A-Z]{4,5}(?:-(?:lex|ai)(?:-trials|-forecast)?)?\.parquet)')

def encode(root):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for file in sorted(Path(root).iterdir()):
            if ALLOWED.fullmatch(file.name) and file.is_file():
                z.write(file,file.name)
    body=out.getvalue()
    if len(body)>LIMIT: raise ValueError('Snapshot exceeds 32 MiB')
    return hashlib.sha256(body).hexdigest(),body

def unpack(root,revision,body):
    if not body or len(body)>LIMIT or hashlib.sha256(body).hexdigest()!=revision:
        raise ValueError('Invalid snapshot checksum')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names=set(z.namelist())
        if not {'universe.json','status.json','articles.parquet','IHSG.parquet'}<=names:
            raise ValueError('Incomplete snapshot')
        if len(names)!=len(z.infolist()) or any(not ALLOWED.fullmatch(k) for k in names):
            raise ValueError('Unexpected snapshot entry')
        if sum(f.file_size for f in z.infolist())>LIMIT*4:
            raise ValueError('Unpacked snapshot too large')
        universe=json.loads(z.read('universe.json'))
        if any(not re.fullmatch('[A-Z]{4,5}',s) or s+'.parquet' not in names for s in universe):
            raise ValueError('Incomplete market data')
        for name in names:
            (Path(root)/name).write_bytes(z.read(name))

def connect(dsn):
    import psycopg
    return psycopg.connect(dsn,connect_timeout=15,sslmode='require',prepare_threshold=None)

def revision(dsn):
    with connect(dsn) as db:
        row=db.execute('select revision from nusa.snapshot where id=1').fetchone()
        return row[0] if row else None

def restore(dsn,root):
    with connect(dsn) as db:
        row=db.execute('select revision,payload from nusa.snapshot where id=1',binary=True).fetchone()
    if row:
        unpack(root,*row)
        return row[0]

def publish(dsn,root):
    rev,body=encode(root)
    with connect(dsn) as db:
        db.execute("""insert into nusa.snapshot(id,revision,payload) values(1,%s,%s)
          on conflict (id) do update set revision=excluded.revision,
          payload=excluded.payload,published_at=now()""",(rev,body))
    if revision(dsn)!=rev: raise RuntimeError('Publish verification failed')
    print('Published',rev,len(body),'bytes')
