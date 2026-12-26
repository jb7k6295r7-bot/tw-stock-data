import json,os,glob,numpy as np,pandas as pd
J=json.load(open("backtest/resultsRevRun/summary.json"))
for n,z in J.items():
    continue
    for g,v in z["60日"].items():
        if n!="早年": print("  ",g,v if isinstance(v,str) else {k:([round(i,4) for i in u] if isinstance(u,list) else round(u,4)) for k,u in v.items()})
X=pd.read_csv("backtest/resultsRevRun/rows.csv.gz",dtype={"sid":str}); M=glob.glob(os.path.expanduser("~/h2data/edc6f8002f*"))[0]+"/data"; E=os.path.expanduser("~/earlydata/3edc0e2206/main/data"); Y=os.path.expanduser("~/h2data/ylfeat/data")
S=pd.concat([X[(X["樣本"]==n)&X.r60.notna()].sample(40,random_state=9) for n in ("其他主窗","早年")]); L=[]
for f in glob.glob(E+"/mops/revenue_hist/*.csv")+glob.glob(Y+"/mops/revenue_hist/*.csv"):
    if "_esb" in f: continue
    t=pd.read_csv(f,dtype={"stock_id":str},usecols=["stock_id","period","當月營收"]); L.append(t[t.stock_id.isin(S.sid)])
H=pd.concat(L).drop_duplicates(["stock_id","period"]); D=pd.read_csv(Y+"/meta/revenue_delisted/revenue_delisted.csv",dtype={"stock_id":str}); w=b=nr=0
for r in S.itertuples():
    F=M if r.樣本=="其他主窗" else E; p=pd.read_csv(f"{F}/stocks/{r.sid}.csv",dtype={"date":str})
    for c in ("open","close"): p[c]=pd.to_numeric(p[c],errors="coerce")
    p=p[p.close>0].set_index("date"); f=pd.Series(1.0,index=p.index); a=f"{F}/adj/{r.sid}.csv"
    if os.path.exists(a):
        for z in pd.read_csv(a,dtype={"date":str}).itertuples(): f[f.index<z.date]*=float(z.factor)
    i=int((p.index<=r.s).sum()); e=min(i+59,len(p)-1); w=max(w,abs(p.close.iloc[e]*f.iloc[e]/(p.open.iloc[i]*f.iloc[i])-1-r.r60))
    y,m=int(r.s[:4]),int(r.s[5:7]); y,m=(y-1,12) if m==1 else (y,m-1); pr=f"{y}-{m:02d}"; h=H[H.stock_id==r.sid].set_index("period")["當月營收"].astype(float).sort_index()
    d=D[D.stock_id==r.sid].set_index("period").revenue_k.astype(float); h=pd.concat([h,d[~d.index.isin(h.index)]]).sort_index()
    h=h[:pr]; n=0
    while n<6 and h.iloc[-1-n]>=h.iloc[-25-n:-1-n].max(): n+=1
    b+=(n!=r.run)
    if n!=r.run: print(r.樣本,r.sid,r.s,pr,"程式",r.run,"抽查",n,"期數",len(h),h.tail(3).to_dict(),"另一來源",D[(D.stock_id==r.sid)].period.agg(["min","max","size"]).to_dict())
print("抽 80 筆：60 日報酬最大差",w,"連續創高期數不同",b)
