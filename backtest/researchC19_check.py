"""獨立查核 C19 主臂、對照臂（逐週逐幣、直接讀原始 K 線與 picks；母體自選，不 import 主程式）。"""
import json,os,sys,numpy as np,pandas as pd
D=os.path.expanduser("~/c19data/20261226"); H=os.path.dirname(os.path.abspath(__file__))
S=json.load(open(H+"/resultsC19/summary.json")); P=json.load(open(H+"/resultsC19/prep/summary.json"))
ban=set("USDC TUSD BUSD USDP PAX DAI FDUSD USDS USDSB USDE SUSD UST USTC XUSD USD1 BFUSD RLUSD U AEUR EURI EUR GBP AUD WBTC WBETH BETH BNSOL PAXG XAUT BULL BEAR ETHBULL ETHBEAR EOSBULL EOSBEAR XRPBULL XRPBEAR BNBBULL BNBBEAR".split())|set(P["補入的歷史槓桿代幣"])
O,C,Q={},{},{}
for f in sorted(os.listdir(D+"/k")):
    s=f[:-4]
    if s[:-4] in ban or s in S["排除的股票代幣"]: continue
    d=pd.read_csv(f"{D}/k/{f}"); d["d"]=pd.to_datetime(d.open_time,unit="ms"); d=d.set_index("d"); g=(d.index.to_series().diff().dt.days>=8).cumsum()
    if s in S["切開的換幣日"]: g=g+(d.index>=S["切開的換幣日"][s]).astype(int)
    for k,x in d.groupby(g):
        O[s,k],C[s,k],Q[s,k]=x["open"],x["close"],x["quote_volume"]
A=pd.DataFrame(Q); cnt=A.notna().cumsum(); 
R=lambda X:pd.DataFrame(X).reindex(A.index)
op,cl=R(O),R(C); pk=pd.read_csv(H+"/resultsC19/picks.csv.gz").set_index("週一"); wr=pd.read_csv(H+"/resultsC19/weekly_returns.csv").set_index("週一")
v28={k:Q[k].rolling(28).sum() for k in Q}; r21={k:C[k]/C[k].shift(21)-1 for k in C}; bad=0; hold={"主臂淨_0.10%":{}, "對照淨_0.10%":{}}; mx=0; eq={k:1. for k in hold}
for T in pk.index:
    t=pd.Timestamp(T); s=t-pd.Timedelta(days=1); n=t+pd.Timedelta(days=7)
    u=pd.Series({k:v28[k].get(s,np.nan) for k in v28}).dropna(); u=sorted(u.index,key=lambda k:(-u[k],k[0]))[:30]; top=sorted(u,key=lambda k:(-r21[k][s],k[0]))[:6]
    if {k[0] for k in u}!=set(pk.at[T,"母體"].split()) or {k[0] for k in top}!=set(pk.at[T,"主臂"].split()): bad+=1; print("名單不同",T)
    for nm,L in (("主臂淨_0.10%",top),("對照淨_0.10%",u)):
        h=hold[nm]; tot=sum(h.values())+h.get("cash",0)*0 if h else 0; nav=1.0
        w={k:1/len(L) for k in L}; prev={k:v for k,v in h.items() if k!="cash"}; fee=.001*sum(abs(w.get(k,0)-prev.get(k,0)) for k in set(w)|set(prev)); val={}; cash=0; sf=0
        for k in L:
            a=op[k][t]; b=op[k].get(n,np.nan)
            if np.isnan(b): b=C[k][:n].iloc[-1]; cash+=w[k]*b/a; sf+=.001*w[k]*b/a
            else: val[k]=w[k]*b/a
        g=sum(val.values())+cash; net=(1-fee)*(g-sf)-1; hold[nm]={k:x/g for k,x in val.items()}; mx=max(mx,abs(net-wr.at[T,nm])); eq[nm]*=1+net
print("週數",len(pk),"名單不同",bad,"週淨報酬最大差 %.2e"%mx,"期末倍數",{k:round(v,4) for k,v in eq.items()})
x=(wr["主臂淨_0.10%"]-wr["對照淨_0.10%"]); print("平均週超額 %.6f"%x.mean()); y=wr.groupby(wr.index.str[:4])[["主臂淨_0.10%","對照淨_0.10%"]].apply(lambda z:(1+z).prod()-1); print(y.round(3).to_string())
b=cl["BTCUSDT",0] if ("BTCUSDT",0) in cl else None; print("BTC 年底收",{q:round(float(b[:q].dropna().iloc[-1])) for q in ("2018-12-31","2019-12-31","2020-12-31","2021-12-31","2022-12-31","2023-12-31","2024-12-31","2025-12-31","2026-12-25")})
