"""獨立查核：只跟幾檔（自寫組合迴圈，不用引擎）＋續抱條件（直接讀原始營收檔）。"""
import argparse,glob,os,json,numpy as np,pandas as pd
from backtest import researchSlip as S, researchYLKpick as Kp, research11 as R, data as D
S.setup("main",argparse.Namespace(procs=3)); G=S._G; cal,w0,w1=G["cal"],G["w0"],G["w1"]; F=pd.read_csv("backtest/resultsYLKpick/draws.csv.gz",float_precision="round_trip").set_index(["cell","K","i"])
def one(cell,K,i):
    N0=S.CELLS[cell]["N"]; rng=np.random.default_rng([Kp.SEED,cell,K,i]); r=0 if cell==13 else int(rng.integers(0,200))
    au=[]; s0,o0,c0,k0=S._G["INP"][(cell,Kp.ARM)]; S.run_engine(cell,s0,o0,c0,k0,r,audit=au); B=[(a["t"],a["sid"]) for a in au if a["side"]=="buy"]
    keep=rng.random(len(B))<K/N0; sig,op,cost,_=Kp.inputs_k(cell,K); h=S.CELLS[cell]["rule"]; X=sig.set_index(["entry_pos","sid"])
    foll={}
    for j,(b,k) in enumerate(zip(B,keep)):
        if k: foll.setdefault(b[0],[]).append((j,b[1]))
    cash=1.0;eq=1.0;pos={};E=np.ones(len(cal));n=0;dly=0
    for t in range(w0,len(cal)):
        for s in [s for s,p in pos.items() if p["x"]<=t]:
            p=pos[s]; tb=G["X"][s]
            if p["x"]==t and tb["dn_c"][t]: p["x"]=t+1; p["late"]=1; dly+=1; continue
            if p.get("late"):
                if not tb["trd"][t] or tb["dn_o"][t]: p["x"]=t+1; continue
                p["g"]=op[s][t]/p["ep"]-1
            cash+=p["a"]*(1+p["g"]-cost); del pos[s]
        c=foll.get(t,[])
        if cell==13: c=sorted(c,key=lambda q:-X.at[(t,q[1]),"relvol"])
        slot=eq/K
        for _,s in c:
            if len(pos)>=K: break
            a=min(slot,cash)
            if a<=1e-9: break
            q=X.loc[(t,s)]; pos[s]=dict(a=a,x=int(q[f"xpos_{h}"]),g=float(q[f"g_{h}"]),ep=op[s][t]); cash-=a; n+=1
        eq=cash+sum(p["a"]*G["closes"][s][t]/p["ep"] for s,p in pos.items()); E[t]=eq
    e=E[w0:w1+1]; yrs=len(e)/245; pk=np.maximum.accumulate(e); return (e[-1]/e[0])**(1/yrs)-1,(e/pk-1).min(),n,dly
bad=0
for cell,K in ((13,5),(13,10),(1,3),(1,5)):
    for i in (0,1,2,500,999):
        c,m,n,d=one(cell,K,i); f=F.loc[(cell,K,i)]; dc,dm=c-f["主窗_年化"],m-f["主窗_回落"]; ok=abs(dc)<1e-7 and abs(dm)<1e-7 and n==f["買進"]; bad+=not ok
        print(cell,K,i,"買進",n,int(f["買進"]),"差 %.2e %.2e"%(dc,dm),"跌停延後",d,"OK" if ok else "✗")
T=pd.read_csv("backtest/resultsYLKpick/table.csv"); z=T[(T["策略"]=="營量 v1")&(T.K==5)&(T["段"]=="主窗")].set_index("項"); d=F.loc[(13,5)]
print("分位重算",abs(np.percentile(d["主窗_年化"],50)-z.at["年化","50%"])<1e-12, "兩條都過",((d["主窗_年化"]>.21860746546940435)&(d["主窗_年化"]/-d["主窗_回落"]>=.21860746546940435/.28552528987590486)).mean(), z.at["比例","兩條都過"], "重抽 bad",bad)
# 續抱
H=pd.read_csv("backtest/resultsYLext/held.csv",dtype={"sid":str}); q=pd.concat([pd.read_csv(f,dtype=str,usecols=["stock_id","period","當月營收"]) for f in sorted(glob.glob(os.path.join(D.DATA,"mops/revenue_hist/*.csv")))]).drop_duplicates(["stock_id","period"],keep="last"); q["v"]=pd.to_numeric(q["當月營收"],errors="coerce"); q=q.dropna(subset=["v"]); V={s:dict(zip(g["period"],g["v"])) for s,g in q.groupby("stock_id") if s in set(H.sid)}
err=0
for r in H.itertuples():
    d=pd.Timestamp(r.第60日); p=pd.Period(d,"M")-1
    while True:                       # 期別 p 的公布日＝次月 10（≥2026-01 期為 15）日（含）之前最後一個交易日
        cd=(p+1).to_timestamp()+pd.Timedelta(days=(15 if str(p)>="2026-01" else 10)-1); av=cal[cal<=cd][-1]
        if av<=d: break
        p-=1
    assert av>=pd.Timestamp(r.買進日); v=V[r.sid]; h=[v.get(str(p-k)) for k in range(1,25)]; hi=str(p) in v and None not in h and v[str(p)]>=max(h)
    err+= (hi!=r.tag.startswith("續抱")) or str(p)!=r.period
print("續抱逐筆重算",len(H),"不同",err,"續抱",int(H.tag.str.startswith("續抱").sum()))
