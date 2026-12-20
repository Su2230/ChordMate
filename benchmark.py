"""Reproducible synthetic diagnostic, not a real-song accuracy score."""
import numpy as np
from studio import process
from pathlib import Path
from neural import analyze
def generate(seed):
    rng=np.random.default_rng(seed)
    t0=0;ref=[];samples=[]
    for name,pitches,d in [('C',[48,52,55,60],2.),('G',[43,50,55,59],1.),('Am',[45,52,57,60],2.),('F',[41,48,53,57],1.),('Dm',[50,53,57,62],1.5),('G',[43,50,55,59],.5),('C',[48,52,55,60],2.)]:
        t=np.arange(round(22050*d))/22050
        x=np.zeros_like(t)
        for n in pitches:
            f=440*2**((n-69)/12)
            for h in range(1,6):
                x+=np.sin(2*np.pi*h*f*t+rng.uniform(0,6.28))/(h**1.7)
        samples.append(.1*x*np.minimum(1,100*t)*np.exp(-.65*t))
        ref.append((t0,t0+d,name));t0+=d
    return np.concatenate(samples).astype('f'),ref

def score(rows,ref):
    return sum(max(0,min(b,r["end"])-max(a,r["start"])) for a,b,c in ref for r in rows if r["chord"].split('/')[0]==c)/ref[-1][1]
if __name__=='__main__':
    for seed in [17,23,41]:
        y,ref=generate(seed)
        old=analyze(y,True)[0]
        new=process(y,600,True,Path('cache'),False,lambda x:True)[0]
        print(seed,round(score(old,ref)*100,2),round(score(new,ref)*100,2),[r['chord'] for r in new])
