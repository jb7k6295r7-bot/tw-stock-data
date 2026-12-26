import pandas as pd,numpy as np,os,json
R=pd.read_csv("backtest/resultsYLfeat/rows.csv.gz",dtype={"sid":str}); R=R[R.r2.notna()].copy(); nm=pd.read_csv(os.path.expanduser("~/h2data/ylfeat/data/meta/stocks.csv"),dtype=str).drop_duplicates("stock_id").set_index("stock_id")["name"]; R["name"]=R.sid.map(nm); r=R.r2; n=len(R); p=lambda x:round(float(x),3)
print("分布",{q:p(r.quantile(q/100)) for q in(5,10,25,50,75,90,95)}); print("過程 曾≥+10/20/40",[p((R.maxup>=k).mean()) for k in(.1,.2,.4)],"曾≤-10/-20/-30",[p((R.maxdn<=-k).mean()) for k in(.1,.2,.3)],"兩種都有(±10%)",p(((R.maxup>=.1)&(R.maxdn<=-.1)).mean()),"最高中位",p(R.maxup.median()),"最低中位",p(R.maxdn.median()))
b=r>=.2; print("最後≥+20%",b.sum(),"中途曾低於第60日價10%/20%",p((R.maxdn[b]<=-.1).mean()),p((R.maxdn[b]<=-.2).mean()),"最深中位",p(R.maxdn[b].median())); u=R.maxup>=.2; print("中途曾≥+20%",u.sum(),"最後還≥+20%",p((r[u]>=.2).mean()),"最後變賠",p((r[u]<=0).mean())); d=R.maxdn<=-.1; print("中途曾跌10%",d.sum(),"最後翻正",p((r[d]>0).mean()),"沒跌過10% 最後正",p((r[~d]>0).mean())); d=R.maxdn<=-.2; print("中途曾跌20%",d.sum(),"最後翻正",p((r[d]>0).mean()))
s=r.sort_values(ascending=False); k=n//10; print("前一成",k,"筆占總和",p(s[:k].sum()/s.sum()),"拿掉後平均",p(s[k:].mean())); e=r-R.fut_mkt; print("同期0050 平均",p(R.fut_mkt.mean()),"勝0050",p((e>0).mean()),"超額平均/中位",p(e.mean()),p(e.median())); y=R.x60d.str[:4]; g=pd.DataFrame({"y":y,"r":r,"e":e,"m":R.fut_mkt}).groupby("y"); print(g.agg(筆=("r","size"),平均=("r","mean"),中位=("r","median"),漲比=("r",lambda v:(v>0).mean()),m0050=("m","mean"),勝=("e",lambda v:(v>0).mean())).round(3).to_string()); print("年等權 平均",p(g.r.mean().mean()),"超額",p(g.e.mean().mean()))
g=R.groupby("ind").r2.agg(["size","mean","median",lambda v:(v>0).mean()]); print(g[g["size"]>=15].round(3).sort_values("size",ascending=False).to_string())
t=R.sort_values("r2",ascending=False).head(15); print(t[["sid","name","ind","x60d","r60","r2","maxdn"]].round(2).to_string(index=False)); print(R.sort_values("r2").head(8)[["sid","name","ind","x60d","r60","r2"]].round(2).to_string(index=False))
B=r>=.4; S=r<=-.2; print("≥+40%",B.sum(),"≤-20%",S.sum(),"同年月分布",y[B].value_counts().sort_index().to_dict(),y[S].value_counts().sort_index().to_dict())
C={"電子股":R.elec==1,"上櫃":R.tpex==1,"近60日曾列注意":R.att>0,"近60日曾處置":R.dis==1,"一年漲幅≥100%":R.p250>=1,"離一年高點10%內":R.dhi>=-.1,"第60日有賺":R.r60>0,"第60日賺≥20%":R.r60>=.2,"站上60日均線":R.b60>0,"均線多頭":R["stack"]==1,"外資60日買超":R.f60>0,"投信60日買超":R.t60>0,"投信有動作":R.t60!=0,"融資20日增":R.mchg>0,"年增≥50%":R.yoy>=.5,"買進後創高≥2":R.nhs>=2,"近四季賺錢":R.eps>0,"毛利率年增":R.gmd>0,"本益比≥30或虧":~(R.per<30),"市值≥200億":R.cap>=2e10,"市值<50億":R.cap<5e9,"股價≥100":R.px>=100,"年波動≥60%":R.vol>=.6,"大盤60日均線上":R.bma==1}
print(pd.DataFrame({k:[v.mean(),v[B].mean(),v[S].mean(),v[r>0].mean()] for k,v in C.items()},index=["全部","≥+40%","≤-20%","上漲"]).T.round(2).to_string())
c=R.groupby("sid").agg(n=("r2","size"),w=("r2",lambda v:(v>0).sum()),a=("r2","mean"),name=("name","first")); print(c[c.n>=4].sort_values("n",ascending=False).round(2).to_string())
import itertools
def pr(f):
    a=[]
    for _,g in R.assign(mm=R.x60d.str[:7]).groupby("mm"):
        v=g[["sid","ind","r2"]].to_numpy()
        for i,j in itertools.combinations(range(len(v)),2):
            if v[i][0]!=v[j][0] and f(v[i][1]==v[j][1]): a.append(((v[i][2]>0)==(v[j][2]>0),v[i][2],v[j][2]))
    a=np.array(a,float); return len(a),p(a[:,0].mean()),p(np.corrcoef(np.r_[a[:,1],a[:,2]],np.r_[a[:,2],a[:,1]])[0,1])
print("同月同產業 對數/同向比/相關",pr(lambda s:s),"同月不同產業",pr(lambda s:not s))
P=R[(R.ind=="電子零組件業")]; print(P.assign(y=P.x60d.str[:4]).groupby("y").r2.agg(["size","mean",lambda v:(v>0).mean()]).round(2).T.to_string())
