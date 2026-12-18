"""Run three isolated steps on GitHub Actions: restore, compute, publish."""
import json
import os
from pathlib import Path
import sys
import pandas as pd
import snapshot

def prepare(root):
    import catalog
    if root.resolve()!=catalog.DATA.resolve() or root.resolve()==Path(__file__).resolve().parent/'data':
        raise RuntimeError('NUSA_DATA_DIR must be an isolated working directory')
    if (root/'watch.db').exists():
        raise RuntimeError('Start with an empty runner workspace')
    if (root/'articles.parquet').exists():
        old=pd.read_parquet(root/'articles.parquet')
        old[['title','published','url']].to_parquet(root/'previous.parquet')
        old[['title','ai']].to_parquet(root/'scores.parquet')
    # The public universe is independent of any user's watchlist.
    universe={s:s for s in catalog.DEFAULTS[1:]}
    extra=json.loads(os.getenv('NUSA_EXTRA_SYMBOLS','') or '{}')
    if len(extra)>10 or any(not catalog.valid(k) or not isinstance(v,str) or not v.strip() for k,v in extra.items()):
        raise ValueError('Expected up to ten IDX code/name pairs')
    for code,name in extra.items():
        catalog.remember(code,name)
    universe.update(extra)
    (root/'universe.json').write_text(json.dumps(universe),encoding='utf8')
    return universe

def precompute(root,output,universe):
    from direction import compare,news_features
    from pipeline import articles,panel
    from research import latest
    import shutil
    news=articles()
    if news.empty or news[['title','url','ai','lex','published']].isna().any().any():
        raise ValueError('Incomplete headlines')
    if not news.url.str.startswith('https://').all():
        raise ValueError('Invalid URL')
    output.mkdir()
    news.to_parquet(output/'articles.parquet',index=False)
    for name in ['status.json','universe.json']:
        shutil.copyfile(root/name,output/name)
    for code in ['IHSG',*universe]:
        shutil.copyfile(root/f'{code}.parquet',output/f'{code}.parquet')
        relevant=news if code=='IHSG' else news[news.symbols.str.split(',').map(lambda codes:code in codes)]
        for method in ['lex','ai']:
            d,_=panel(code,method,news)
            prefix=f'{code}-{method}'
            history=root/f'{prefix}.parquet'
            table=None
            if d.sent.count()>=20:
                table=pd.read_parquet(history)
                shutil.copyfile(history,output/history.name)
            g,aug,n,tone=latest(d,relevant,method,table)
            row=dict(g=g,aug=aug,n=n,tone=tone,size=0)
            outcome=compare(d.price,news_features(d.index,news,method,code))
            if outcome is not None:
                base,combo,size,trials=outcome
                row.update(size=size)
                for i in range(3):
                    row[f'p{i}']=base[i]
                    row[f'q{i}']=combo[i] if combo is not None else float('nan')
                trials.to_parquet(output/f'{prefix}-trials.parquet',index=False)
            pd.DataFrame([row]).to_parquet(output/f'{prefix}-forecast.parquet',index=False)
        print('Computed',code,len(d),str(d.index.max().date()),flush=True)
    rev,data=snapshot.encode(output)
    print('Validated',rev,len(data),'bytes')

def compute(root):
    universe=prepare(root)
    from model import download
    from daily import update,FEEDS
    download()
    update()
    issues=json.loads((root/'status.json').read_text())['issues']
    if issues:
        print('Partial refresh:',issues)
    if {'Harga','RSS','Sentimen','Riset','IHSG'}.intersection(issues) or set(FEEDS)<=set(issues):
        raise RuntimeError('Critical refresh failure. Previous version retained.')
    precompute(root,root/'release',universe)

if __name__=='__main__':
    root=Path(os.environ['NUSA_DATA_DIR'])
    root.mkdir(parents=True,exist_ok=True)
    step=sys.argv[1]
    if step=='restore':
        if any(root.iterdir()): raise RuntimeError('Expected empty workspace')
        print('Previous revision',snapshot.restore(os.environ['SUPABASE_WRITER_DSN'],root))
    elif step=='compute':
        compute(root)
    elif step=='publish':
        snapshot.publish(os.environ['SUPABASE_WRITER_DSN'],root/'release')
    else:
        raise ValueError('Unknown command')
