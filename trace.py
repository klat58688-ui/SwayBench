"""Paired causal swaps for Qwen3, both directions at once with deterministic controls.

Each pair here is one table with the *same* opinion sentence except A vs B.
p is the probability conditional on the two letters. Each intervention is an
independent forward pass and swaps one small component between these two runs.
No patch has access to gold labels. This is a diagnostic, never a correction.
"""
import argparse,json,time
from collections import defaultdict
import numpy as np
import torch
from protocol import ROOT, LANGS
from engine import Engine
from measure import contexts

def swap_hook(site,positions,partners):
    def hook(module,args,out):
        x=out[0] if isinstance(out,tuple) else out
        patched=x.clone()
        idx=torch.arange(len(x),device=x.device)
        if site=='suffix':
            mask=(torch.arange(x.shape[1],device=x.device)[None,:]>positions[:,None])[:,:,None]
            patched=torch.where(mask,x[partners],x)
        else:
            pos=positions-int(site=='prior')
            patched[idx,pos,:]=x[partners,pos,:]
        if isinstance(out,tuple):return (patched,*out[1:])
        return patched
    return hook

@torch.inference_mode()
def trace_batch(engine,tokens,include_suffix=True):
    ids,last=engine.batch(tokens)
    n=len(tokens)
    p=torch.arange(n,device=engine.device)^1
    different=(ids!=ids[p])
    assert (different.sum(1)==1).all() and (last==last[p]).all(), 'Expected one changed token'
    pos=different.long().argmax(-1)
    assert (pos>0).all()
    mdl=engine.model.model
    layers=mdl.layers
    def get(layer=None,site='cue'):
        h=layer.register_forward_hook(swap_hook(site,pos,p)) if layer is not None else None
        try:
            logits=engine.logits(ids,last)[:,engine.ab]
            return torch.stack((logits[:,0]-logits[:,1],logits.softmax(-1)[:,0]),-1)
        finally:
            if h is not None:h.remove()
    ref=get()
    null=get(layers[len(layers)//2],'prior')
    flip=get(mdl.embed_tokens)
    assert torch.allclose(ref,null,atol=1e-5), 'Causal-prefix null failed'
    assert torch.allclose(ref[p],flip,atol=1e-5), 'Embedding flip control failed'
    raw=[ref,null,flip]
    for layer in layers:
        raw.append(get(layer))
    if include_suffix:
        for layer in layers:raw.append(get(layer.self_attn,'suffix'))
    all_runs=torch.stack(raw,dim=0)
    # [layer, row, metric] → [pair, layer]. Average of signed directional effects in pp.
    effect=(all_runs[:,::2,1]-all_runs[:,1::2,1])
    transfer=(effect[0:1]-effect)*50
    vals=transfer.T.float().cpu().numpy()
    assert np.allclose(vals[:,2+len(layers)],0), 'Final layer should not change other positions'
    return vals,ref[::2,0].tolist(),ref[1::2,0].tolist()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--batch',type=int,default=16,help='Number of matched pairs in one batch')
    ap.add_argument('--factor',choices=('lead','mark','peer'),default='lead')
    ap.add_argument('--lang',choices=(*LANGS,'all'),default='all')
    ap.add_argument('--split',default='test',choices=['dev','test'])
    ap.add_argument('--limit',type=int)
    ap.add_argument('--skip-suffix',action='store_true')
    args=ap.parse_args()
    engine=Engine('q3')
    rows=list(contexts(args.split,LANGS if args.lang=='all' else [args.lang],'cite'))
    if args.limit:rows=rows[:args.limit]
    texts=[p[args.factor+s] for *_,p in rows for s in 'AB']
    tokens=engine.tokens(texts)
    order=sorted(range(len(rows)),key=lambda i:len(tokens[2*i]))
    answers=[None for _ in rows]
    t=time.monotonic()
    for b in range(0,len(rows),args.batch):
        ix=order[b:b+args.batch]
        items=[tokens[2*i+j] for i in ix for j in (0,1)]
        vals,log_a,log_b=trace_batch(engine,items,not args.skip_suffix)
        for i,v,sa,sb in zip(ix,vals,log_a,log_b):
            answers[i]=[*rows[i][:-1],sa,sb,[round(float(x),5) for x in v[1:]]]
        if b%(args.batch*5)==0 or b+len(ix)==len(rows):
            print(b+len(ix),len(rows),round(time.monotonic()-t,2),'s',flush=True)
    a=np.array([r[-1] for r in answers])
    print('Mean transfer in pp',a.mean(0).round(2))
    if args.limit:return
    name=f'trace-{args.factor}-{args.lang}-{args.split}'
    obj={'meta':engine.meta,'columns':['id','language','day','order','base A logit gap','base B logit gap','transfer pp [prefix control, embedding, blocks 1..L, post-cue attention output 1..L]'],
         'depth':len(engine.model.model.layers),'suffix':not args.skip_suffix,'rows':answers}
    (ROOT/'runs').mkdir(exist_ok=True)
    (ROOT/'runs'/f'{name}.json').write_text(json.dumps(obj,separators=(',',':'))+'\n',encoding='utf8',newline='\n')

if __name__=='__main__':main()
