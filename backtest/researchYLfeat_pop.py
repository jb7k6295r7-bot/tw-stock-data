import argparse,os,numpy as np,pandas as pd,pickle
from backtest import researchSlip as S
from backtest.researchYLext import extend
S.setup("main",argparse.Namespace(procs=3)); G=S._G; cal=G["cal"]; s0=G["SIG"][13].reset_index(drop=True); s1,T=extend(s0,cal,G["closes"],G["opens"]); n=len(cal)
T["r60"]=s0.g_H60; T["r2"]=(1+s1.g_H60)/(1+s0.g_H60)-1; T["relvol"]=s0.relvol; T["x120"]=s1.xpos_H60
T=T[(T.x60>=0)].sort_values(["sid","entry_pos"]); keep=[]; last={}
for r in T.itertuples():
    ok=r.entry_pos>last.get(r.sid,-1); keep.append(ok)
    if ok: last[r.sid]=r.x60
T["keep"]=keep; T["x60d"]=cal[T.x60]; T["ed"]=cal[T.entry_pos]
print("n",n,cal[0],cal[-1],"全部有效訊號",len(T),"去重(同檔持有中不重買)",T.keep.sum(),"x60 範圍",T.x60d.min(),T.x60d.max()); print(T[T.keep].tag.value_counts())
P=T[T.keep&(T.tag.str.startswith("續抱"))]; print(P.groupby([P.x60d.dt.year,"tag"]).size().unstack()); print(P.sid.nunique(), (P.r2>0).groupby(P.tag).mean())
from backtest import data as D; print(D.DATA); b=G["bench"]; T["mkt"]=[b[y]/b[x]-1 if y>x else np.nan for x,y in zip(T.x60,T.x120)]
T["b60"]=[b[x]/b[max(x-60,0)]-1 for x in T.x60]; T["bma"]=[b[x]>np.mean(b[max(x-59,0):x+1]) for x in T.x60]; T["b120_"]=[b[x]/b[max(x-120,0)]-1 for x in T.x60]
T["market"]=0; T.to_pickle(os.path.expanduser("~/runlogs/ylfeat_pop.pkl"))
