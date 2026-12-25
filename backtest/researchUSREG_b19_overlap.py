"""USREG-B19 抱 60 日三格的重疊修正區間（月分群分數＋Newey-West）。讀 ~/themebuy/b19_ret/_f/E.pkl。"""
import numpy as np, pandas as pd, os
H=os.path.expanduser("~/themebuy/")
def nw(X,x,m,L):
    I=np.linalg.inv(X.T@X); b=I@X.T@x; r=x-X@b; ms=pd.period_range(min(m),max(m),freq="M").astype(str); U=np.array([X[m==g].T@r[m==g] if (m==g).any() else np.zeros(X.shape[1]) for g in ms])
    S=U.T@U
    for l in range(1,L+1): G=U[l:].T@U[:-l]; S+=(1-l/(L+1))*(G+G.T)
    s=np.sqrt(np.diag(I@S@I)); return b[-1],b[-1]-1.96*s[-1],b[-1]+1.96*s[-1],b[-1]/s[-1]
E=pd.read_pickle(H+"b19_ret/_f/E.pkl"); m=E["月"].astype(str).to_numpy(); x=E.x60.to_numpy(float); u=np.isfinite(x)
d3=E["③"].eq(True).to_numpy(float); k=u&(E["②狀態"]=="可判").to_numpy(); d2=E["②"].eq(True).to_numpy(float); o=np.ones(len(x))
for n,X,q in (("甲1",np.c_[o],u),("甲2",np.c_[o,d2],k),("甲3",np.c_[o,d3],u)): print(n,[tuple(np.round(np.array(nw(X[q],x[q],m[q],L))*[100,100,100,1],2)) for L in (0,2,3,5)])
