from prices import DATA
import requests
import os

REPO='will702/indo-roBERTa-financial-sentiment-v2'
ROOT=DATA/'model'

def download():
    ROOT.mkdir(exist_ok=True)
    rev='7074c3266956be9893ac181e834136f026ce733a'
    (ROOT/'revision').write_text(rev)
    for name in ['config.json','merges.txt','model.safetensors','special_tokens_map.json','tokenizer.json','tokenizer_config.json','vocab.json']:
        path=ROOT/name
        if path.exists(): continue
        with requests.get(f'https://huggingface.co/{REPO}/resolve/{rev}/{name}',stream=True,timeout=120) as response:
            response.raise_for_status()
            tmp=ROOT/'download.part'
            with tmp.open('wb') as out:
                for chunk in response.iter_content(1024*256): out.write(chunk)
            tmp.replace(path)
            print(name,path.stat().st_size,flush=True)

def predict(titles):
    os.environ['USE_TF']='0'
    import torch
    from transformers import AutoTokenizer,AutoModelForSequenceClassification
    torch.set_num_threads(4)
    tok=AutoTokenizer.from_pretrained(ROOT,local_files_only=True)
    net=AutoModelForSequenceClassification.from_pretrained(ROOT,use_safetensors=True,local_files_only=True).eval()
    assert net.config.id2label=={0:'positive',1:'neutral',2:'negative'}
    scores=[]
    with torch.inference_mode():
        for i in range(0,len(titles),16):
            batch=tok(titles[i:i+16],padding=True,truncation=True,max_length=128,return_tensors='pt')
            p=net(**batch).logits.softmax(-1)
            scores.extend([([1,0,-1][int(row.argmax())]) for row in p])
    return scores

if __name__=='__main__': download()
