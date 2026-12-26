# 同一批 567 筆：第 60 日時營收已連續幾個月創 24 月新高（描述）
import numpy as np,pandas as pd
from backtest.researchRevRun import revenue
from backtest.researchYLfeat import mrank,strat
R=pd.read_csv("backtest/resultsYLfeat/rows.csv.gz",dtype={"sid":str}); R=R[R.r2.notna()].reset_index(drop=True); rev=revenue(); per=list(rev.index); T=pd.read_pickle("/home/chemtim/runlogs/ylfeat_pop.pkl"); T["ed"]=T.ed.astype(str).str[:10]; pd_=T.set_index(["sid","ed"]).period.to_dict(); run=[]
for r in R.itertuples():
    v=rev[r.sid].to_numpy(float); k=per.index(pd_[(r.sid,r.ed[:10])]); n=0
    while k-n>=24 and v[k-n]>=np.nanmax(v[k-n-24:k-n]): n+=1
    run.append(n)
R["run"]=run; R["g"]=pd.cut(R.run,[0,1,2,3,5,99],labels=["1","2","3","4～5","6+"]); f=lambda g:pd.Series({"筆":len(g),"檔":g.sid.nunique(),"漲比":(g.r2>0).mean(),"平均":g.r2.mean(),"中位":g.r2.median(),"≥40%":(g.r2>=.4).mean(),"≤-20%":(g.r2<=-.2).mean(),"勝0050":(g.r2>g.fut_mkt).mean(),"之後再創高≥2":(g.fut_nh>=2).mean(),"買進到60日":g.r60.mean()})
print(R.run.min(),R.run.max()); print(R.groupby("g",observed=True).apply(f).round(3).to_string()); print(R.groupby(R.run>=3).apply(f).round(3).to_string()); print(R.groupby([R.x60d.str[:4]>="2022",R.run>=3]).apply(f).round(3).to_string())
m=R.x60d.str[:7].to_numpy(); y=(R.r2>0).to_numpy(); M=mrank(R.run.clip(upper=6).to_numpy(float),m)[:,None]; o=strat(M,y[None],m)[0,0]; rng=np.random.default_rng(1); od=np.argsort(m,kind="stable"); q=np.empty((5000,len(y)),bool); q[:,od]=y[np.argsort(rng.random((5000,len(y)))+pd.factorize(m,sort=True)[0],axis=1)]; print("同月AUC",round(o,3),"p",(abs(strat(M,q,m)[:,0]-.5)>=abs(o-.5)).mean()); d=R[R.run>=3].groupby(R.x60d.str[:7]).r2.mean()-R[R.run<3].groupby(R.x60d.str[:7]).r2.mean(); d=d.dropna(); print("同月平均差",len(d),round(d.mean(),4),"±",round(1.96*d.std(ddof=1)/len(d)**.5,4)); s=R[R.run>=6].r2.sort_values(ascending=False); print("6+ 前5",s.head(5).round(2).tolist(),"拿掉前5平均",round(s.iloc[5:].mean(),3))
