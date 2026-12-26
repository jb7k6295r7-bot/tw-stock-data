import pandas as pd,numpy as np,os,glob
F=os.path.expanduser("~/h2data/ylfeat/data"); R=pd.read_csv("backtest/resultsYLfeat/rows.csv.gz",dtype={"sid":str}); R=R[R.r2.notna()]; T=pd.read_csv("backtest/resultsYLfeat/table.csv").set_index("k")
R["m"]=R.x60d.str[:7]
for k in ("p250","cur","nhs","r60"):
    w=t=0
    for _,g in R.groupby("m"):
        a=g[k][g.r2>0].dropna().to_numpy(); b=g[k][g.r2<=0].dropna().to_numpy(); d=a[:,None]-b[None]; w+=(d>0).sum()+.5*(d==0).sum(); t+=d.size
    print(k,"逐對數",round(w/t,4),"主程式",round(T.at[k,"同月AUC"],4))
cal=sorted(pd.read_csv(F+"/meta/calendar_twse.csv").date); H=pd.concat([pd.read_csv(f,dtype={"stock_id":str},usecols=["stock_id","period","當月營收"]) for f in glob.glob(F+"/mops/revenue_hist/*.csv")]).drop_duplicates(["stock_id","period"],keep="last"); bad=[]
for r in R.sample(60,random_state=7).itertuples():
    p=pd.read_csv(f"{F}/stocks/{r.sid}.csv",dtype={"date":str}); p["close"]=pd.to_numeric(p.close,errors="coerce"); p=p[p.close>0].set_index("date").close; f=pd.Series(1.0,index=p.index); a=f"{F}/adj/{r.sid}.csv"
    if os.path.exists(a):
        for z in pd.read_csv(a,dtype={"date":str}).itertuples(): f[f.index<z.date]*=float(z.factor)
    c=p*f; i=c.index.get_loc(r.x60d); e=c.index.get_loc(r.ed); v=[c.iloc[e+119]/c.iloc[i]-1-r.r2]
    ci=cal.index(r.x60d); q=[cal[ci-250],cal[ci-20]]; v+=[c.iloc[i]/c[c.index<=q[0]].iloc[-1]-1-r.p250 if (c.index<=q[0]).any() else 0, c.iloc[i]/c[c.index<=q[1]].iloc[-1]-1-r.p20]
    if max(map(abs,v))>1e-6: bad.append((r.sid,r.x60d,[round(x,4) for x in v]))
print("抽 60 筆 後續報酬、近250日、近20日 不同的",bad)
