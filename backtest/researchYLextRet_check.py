"""獨立查核 營量到期續抱：自寫組合迴圈（不用引擎）重算改版與隨機臂；r2 直接用還原收盤算；並拆隨機臂續抱平均的來源。"""
import argparse,json,numpy as np,pandas as pd
from backtest import researchSlip as S, researchYLext as E, research13 as R13
from backtest.researchYLKpick import SPEC
S.setup("main",argparse.Namespace(procs=1)); G=S._G; cal,w0,w1=G["cal"],G["w0"],G["w1"]; s0=G["SIG"][13].reset_index(drop=True); n=len(cal)
ALL=s0; VAL=(s0.xpos_H60>=0).to_numpy()                 # 第 60 日算不出來的訊號引擎不買；亂數照全部列抽再取有效列
s0=s0[VAL].reset_index(drop=True)
H=pd.read_csv("backtest/resultsYLext/held.csv",dtype={"sid":str}); RJ=json.load(open("backtest/resultsYLext/returns.json")); DR=pd.read_csv("backtest/resultsYLext/draws.csv.gz",float_precision="round_trip").set_index("i"); C=pd.read_csv("backtest/resultsYLext/counts.csv"); q=dict(zip(C["年"].astype(str),C["續抱比例"]))
sg,op,cost,kw=S.arm_inputs(13,SPEC,s0,G["X"],G["closes"],G["opens"]); ent=s0.entry_pos.to_numpy(int); sid=s0.sid.to_numpy(); x60=s0.xpos_H60.to_numpy(int)
Q0=SPEC["cap"]/20
def imp(k,t):
    a=G["X"][k]["adv20"][t]; return float(np.nan_to_num(G["X"][k]["sig20"][t]*np.sqrt(Q0/a))) if np.isfinite(a) and a>0 else 0.
def gg(k,e,x):
    v=G["X"][k]["avg"]; r=v[x]/v[e] if np.isfinite(v[e]) and v[e]>0 and np.isfinite(v[x]) else G["closes"][k][x]/G["opens"][k][e]
    return r*(1-min(imp(k,x),.99))/(1+imp(k,e))-1
last={k:int(np.flatnonzero(np.isfinite(c[:n]))[-1]) for k,c in G["closes"].items() if k in set(sid)}
x120=np.where(s0.xpos_H120.to_numpy(int)>=0,s0.xpos_H120.to_numpy(int),np.where(ent+119>n-1,[max(last[k],x) for k,x in zip(sid,x60)],-1)); assert (len(set(zip(ent,sid)))==len(ent)),"訊號鍵重複"
def run(ext):
    X=np.where(ext&(x120>=0),x120,x60); by={}
    for i,e in enumerate(ent): by.setdefault(e,[]).append(i)
    cash=eq=1.;pos={};Q=np.ones(n);b=[]
    for t in range(w0,n):
        for k in [k for k,p in pos.items() if p[1]<=t]:
            a,x,ep,late,e0=pos[k]; tb=G["X"][k]
            if x==t and (tb["dn_c"][t] or not tb["trd"][t]) and not late: pos[k]=(a,t+1,ep,1,e0); continue
            if late:
                if not tb["trd"][t] or tb["dn_o"][t]: pos[k]=(a,t+1,ep,1,e0); continue
                g=op[k][t]/ep-1
            else: g=gg(k,e0,x)
            cash+=a*(1+g-cost); del pos[k]
        slot=eq/20
        for i in [i for i in sorted(by.get(t,[]),key=lambda i:-s0.relvol.iat[i]) if sid[i] not in pos][:20-len(pos)]:   # 買不到的不遞補
            k=sid[i]; tb=G["X"][k]
            if not tb["trd"][t] or tb["up_o"][t]: continue
            a=min(slot,cash)
            if a<=1e-9: break
            pos[k]=(a,int(X[i]),op[k][t],0,t); cash-=a; b.append(i)
        eq=cash+sum(p[0]*G["closes"][k][t]/p[2] for k,p in pos.items()); Q[t]=eq
    c,m=R13.window_stats(Q,0,n,w0,w1+1); return float(c),float(m),b
hi=set(zip(H[H.tag.str.startswith("續抱")]["買進日"],H[H.tag.str.startswith("續抱")].sid)); fl=np.array([z[0]=="創高" for z in E.flags(s0,cal)])
c,m,b=run(fl); a=RJ["組合層"]["主窗"]["改版"]; print("改版",c,m,len(b),"差 %.1e %.1e"%(c-a[0],m-a[1]),"續抱筆",sum(fl[i] and x120[i]>=0 and x60[i]<=w1 for i in b),"名單同",{(str(cal[ent[i]].date()),sid[i]) for i in b if fl[i] and x120[i]>=0 and x60[i]<=w1}==hi)
c,m,b0=run(np.zeros(len(ent),bool)); au=[]; S.run_engine(13,sg,op,cost,kw,0,audit=au); Z=[(a["t"],a["sid"]) for a in au if a["side"]=="buy"]; Y=[(ent[i],sid[i]) for i in b0]; w=sorted(set(Z)^set(Y))[:6]; print("買進不同",len(set(Z)^set(Y)),w,Z[0],Y[0],Z[-1],Y[-1],w0,w1); a=RJ["組合層"]["主窗"]["原版"]; print("原版 差 %.1e %.1e"%(c-a[0],m-a[1]),len(b0))
yy=np.array([str(cal[x].year) for x in x60]); qq=np.array([q[min(y,"2026")] for y in yy]); r2=np.array([G["closes"][k][x]/G["closes"][k][z]-1 if x>=0 else np.nan for k,x,z in zip(sid,x120,x60)])
P=[]
for i in range(4):
    e=np.random.default_rng([20261226,i]).random(len(ALL))[VAL]<qq; c,m,b=run(e); print("隨機",i,"差 %.1e %.1e"%(c-DR.at[i,"主窗_年化"],m-DR.at[i,"主窗_回落"]),len(b),int(DR.at[i,"買進"])); P+=[j for j in b if x60[j]<=w1 and x120[j]>=0]
    if i==0: ex=[]
    ex+=[j for j in b if e[j] and x60[j]<=w1 and x120[j]>=0]
t=pd.read_csv("backtest/resultsYLext/trades.csv",dtype={"sid":str}); mp=dict(zip(zip([str(cal[e].date()) for e in ent],sid),r2)); print("r61_120 直接用收盤算 最大差",np.nanmax(np.abs([mp[k]-v for k,v in zip(zip(t["買進日"],t.sid),t.r61_120)])))
D=pd.DataFrame({"y":yy[ex],"r":r2[ex]}); A=pd.DataFrame({"y":yy,"r":r2,"w":x60<=w1}); A=A[A.w]
print(pd.DataFrame({"隨機續抱":D.groupby("y").r.mean(),"隨機筆":D.groupby("y").size()/4,"隨機持有全部":pd.DataFrame({"y":yy[P],"r":r2[P]}).groupby("y").r.mean(),"全部訊號":A.groupby("y").r.mean(),"訊號數":A.groupby("y").size()}).round(3).to_string()); print("均",D.r.mean(),np.nanmean(r2[P]),A.r.mean())
