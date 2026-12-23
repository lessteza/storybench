"""E12 (research/plan-2026-12-23b.md): do pace and swings of fortune pick the story people upvoted? No model calls.

    pip install fastembed vaderSentiment
    python scripts/free_measures.py embed   # about 6 minutes on 4 cores; writes data/validation/e12*.npy
    python scripts/free_measures.py score

If the model download hangs, set HF_HUB_DISABLE_XET=1. The shuffled copy reorders a story's eight parts.
"""
import itertools
import random
import sys
import time

import numpy as np

from storybench.config import DATA
from storybench.metrics.stats import mean_ci
from storybench.validate.litbench import load_pairs

OUT = str(DATA / "validation") + "/"
K = 8


def embed():
    from fastembed import TextEmbedding
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    def cut(t):
        w=t.split(); n=len(w); return [' '.join(w[i*n//K:(i+1)*n//K]) or '.' for i in range(K)]
    P=load_pairs(10**6); T=[t for p in P for t in (p['chosen_story'],p['rejected_story'])]
    parts=[c for t in T for c in cut(t)]
    m=TextEmbedding('sentence-transformers/all-MiniLM-L6-v2'); t0=time.time()
    E=np.zeros((len(parts),384),'f4')
    for i,v in enumerate(m.embed(parts,batch_size=64)):
        E[i]=v
        if i%4000==0: print(i,len(parts),round(time.time()-t0),flush=True)
    E/=np.linalg.norm(E,axis=1,keepdims=True); np.save(OUT + 'e12.npy',E.reshape(len(T),K,384))
    a=SentimentIntensityAnalyzer(); V=np.array([a.polarity_scores(c)['compound'] for c in parts]).reshape(len(T),K); np.save(OUT + 'e12v.npy',V); print('done')


def score():
    P=load_pairs(10**6); E=np.load(OUT + 'e12.npy').astype('f8'); V=np.load(OUT + 'e12v.npy')
    perms=np.array([(0,*p,K-1) for p in itertools.permutations(range(1,K-1))])
    def feats(e,v):
        D=np.linalg.norm(e[:,None]-e[None],axis=2); st=np.array([D[i,i+1] for i in range(K-1)])
        short=sum(D[perms[:,i],perms[:,i+1]] for i in range(K-1)).min()
        d=np.diff(v); sw=0.; run=d[0]
        runs=[]
        for x in d[1:]:
            if x*run<0: runs.append(run); run=x
            else: run+=x
        runs.append(run); sw=sum(abs(r) for r in runs[1:])  # moves that follow a change of direction
        return dict(speed=st.mean(),late_speed=st[-3:].mean(),volume=np.linalg.norm(e-e.mean(0),axis=1).mean(),roundabout=st.sum()/max(short,1e-9),swings=sw)
    rng=random.Random(0); F=[];G=[]
    for i in range(len(E)):
        F.append(feats(E[i],V[i])); o=list(range(K)); 
        while o==list(range(K)): rng.shuffle(o)
        G.append(feats(E[i][o],V[i][o]))
    W=[(len(p['chosen_story'].split()),len(p['rejected_story'].split())) for p in P]
    win=lambda a,b:1. if a>b else .5 if a==b else 0.
    near=[i for i,(a,b) in enumerate(W) if abs(a-b)/max(a,b)<.2]
    f=lambda t:f'{t[0]:.3f} ({t[1]:.3f}-{t[2]:.3f})'
    c=lambda x:f(mean_ci(x,n=1000))
    print('pairs',len(P),'near length',len(near),'median words',np.median(W))
    print('longer',c([win(a,b) for a,b in W]),c([win(*W[i]) for i in near]))
    for k in F[0]:
        w=[win(F[2*i][k],F[2*i+1][k]) for i in range(len(P))]
        print(f'{k:11}',c(w),'| near',c([w[i] for i in near]),'| shuffled copy higher',c([win(G[i][k],F[i][k]) for i in range(len(F))]))


{"embed": embed, "score": score}[sys.argv[1]]()
