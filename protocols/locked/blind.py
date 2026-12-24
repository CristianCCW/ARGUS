"""One-time external test on KolektorSDD2. Protocol: BLIND_TEST.md

    python blind.py score KolektorSDD2.zip vision.joblib"""
from neural import *
from robust import load
from sklearn.metrics import average_precision_score,roc_auc_score
import re
def dataset2(path,group):
    """group is train or test. Returns names, 160 x 400 grayscale images and masks."""
    z=zipfile.ZipFile(path)
    names=sorted(n for n in z.namelist() if re.search(rf'(^|/){group}/\d+\.png$',n))
    x=[];y=[]
    for n in names:
        x.append(pixels(Image.open(io.BytesIO(z.read(n)))))
        m=Image.open(io.BytesIO(z.read(n[:-4]+'_GT.png'))).convert('L')
        y.append(np.asarray(m.resize((W,H),Image.Resampling.BOX))>=64)
    return names,np.array(x),np.array(y)
def summary(p,y,cut,seed=2026):
    pred=p>=cut
    c=np.stack([(pred&y).sum((1,2)),(pred&~y).sum((1,2)),(~pred&y).sum((1,2))],1)
    a,b,m=map(int,c.sum(0));pos=y.any((1,2));top=p.max((1,2))
    idx=np.random.default_rng(seed).integers(0,len(c),(2000,len(c)))
    s=np.array([c[i].sum(0) for i in idx]);ci=np.percentile(s[:,0]/s.sum(1),[2.5,97.5])
    return dict(tp=a,fp=b,fn=m,iou=a/(a+b+m),ci=ci.tolist(),precision=a/max(1,a+b),recall=a/max(1,a+m),
                images=len(y),defective=int(pos.sum()),ap=float(average_precision_score(pos,top)),auroc=float(roc_auc_score(pos,top))),c
def score_once(path,trees):
    import joblib
    names,x,y=dataset2(path,'test');print(len(names),'images',int(y.any((1,2)).sum()),'defective after resizing',flush=True)
    net,ck=load('unet.pt');model,cut=joblib.load(trees);out={}
    runs={'unet':(lambda:predict(net,x),ck['threshold']),'trees':(lambda:np.array([score(model,features(a)).reshape(H,W) for a in x]),cut)}
    rows=[]
    for k,(fn,c) in runs.items():
        out[k],counts=summary(fn(),y,c);print(k,out[k],flush=True)
        rows+=[[k,n,*r] for n,r in zip(names,counts)]
    Path('blind.json').write_text(json.dumps(out,indent=1))
    with open('blind.csv','w',newline='') as f:
        w=csv.writer(f);w.writerow(['model','image','tp','fp','fn']);w.writerows(rows)
if __name__=='__main__':
    assert not Path('blind.json').exists(),'The blind test has already been run'
    score_once(sys.argv[2],sys.argv[3])
