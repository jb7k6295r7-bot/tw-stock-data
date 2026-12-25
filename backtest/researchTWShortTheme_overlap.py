"""重疊修正：甲 120 日各月平均的 Newey-West 區間；另數「純狀態」讀法補到第二份的比例（只有件數）。先跑 _retdump。用法同 _retdump。"""
import sys, os
f=os.path.expanduser("~/tw-p17/backtest/researchTWShortTheme.py"); __file__=f; exec(open(f,encoding="utf-8").read().split('if __name__ == "__main__":')[0])
z=np.load(OUTR+"/_chk.npz"); ev=mk(E); ts=sorted({t for t,_ in ev}); ub={t:float(np.nanmean(np.where(U[t]&ok[t],fwdret(t,120),np.nan))) for t in ts}
x=np.array([v-ub[t] for v,(t,_) in zip(z["x"],ev)]); m=np.array([mon[t] for t,_ in ev]); g=np.isfinite(x); s=pd.Series(x[g]).groupby(m[g]).mean().to_numpy(); n=len(s); e=s-s.mean()
print("各月平均",round(s.mean()*100,2),"月數",n,"事件平均",round(np.nanmean(x)*100,2))
for L in (0,3,5,6,8):
    v=(e@e)/n+2*sum((1-l/(L+1))*(e[l:]@e[:-l])/n for l in range(1,L+1)); se=np.sqrt(v/n); print("落後",L,round((s.mean()-1.96*se)*100,2),round((s.mean()+1.96*se)*100,2))
full=open(os.path.dirname(f)+"/researchTWShortTheme_freq.py",encoding="utf-8").read(); exec("def nxt("+full.split("def nxt(")[1].split("def summ(")[0]); a=sim(E,Od); print("純狀態讀法 段數",len(a),"補到",round((a["add"]>=0).mean(),4),"；第一份隔天進場日當天就全亮",round((a["add"]==a.e).mean(),4))
