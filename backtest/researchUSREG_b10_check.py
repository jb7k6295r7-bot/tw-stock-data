# -*- coding: utf-8 -*-
"""USREG-B10 獨立核對：不用 researchUSREG_b10 的函式，逐年複利重算判定格（50% SPY＋50% 0050）與 u=20%、80%、SPY 100%、正2 版 50%。"""
import io, subprocess, sys, os
import pandas as pd
CU, CT, OUT = sys.argv[1:4]; H = os.path.expanduser
g = lambda r, c, p: pd.read_csv(io.StringIO(subprocess.check_output(["git", "-C", H(r), "show", f"{c}:{p}"], text=True)))
def tri(code):
    s, a = g("~/tw-stock-data", CT, f"data/stocks/{code}.csv"), g("~/tw-stock-data", CT, f"data/adj/{code}.csv")
    s = s[s.close > 0]; r = s.set_index("date").close; fac = pd.Series(1.0, r.index)
    for _, z in a.iterrows():                        # 事件日當天報酬＝close/(前收×factor)
        k = r.index[r.index >= z.date]
        if len(k): fac[k[0]] *= z.factor
    x = r / (r.shift() * fac); x.iloc[0] = 1; return x.cumprod()
fx = g("~/us-stock-data", CU, "data/macro/cbc_BP01D01_NTD.csv").set_index("date").ntd_per_usd
def usd(k):
    v = g("~/us-stock-data", CU, f"data/macro/yahoo_{k}.csv"); p = v.close / v.close.shift(); t = v.adjclose / v.adjclose.shift(); q = t - p; q[q <= 2e-5] = 0
    x = (p + .7 * q).fillna(1).cumprod(); d = pd.to_datetime(v.date) + pd.Timedelta(days=1)          # 美股 t 日收盤，隔天起才可用
    return pd.DataFrame({"d": d, "x": x})
A = pd.read_csv(f"{OUT}/B10_cells.csv"); A = A[A.窗 == "主窗"]; bad = 0
for tw, us, u, tag in (("0050", "SPY", .5, "判定格"), ("0050", "SPY", .2, "描述"), ("0050", "SPY", .8, "描述"), ("0050", "SPY", 1., "描述"), ("00631L", "SSO", .5, "描述·正2版")):
    t = tri(tw); t = t[(t.index >= "2017-03-02") & (t.index <= "2026-08-24")]; D = pd.DataFrame({"d": pd.to_datetime(t.index), "t": t.values}).merge(pd.DataFrame({"d": pd.to_datetime(fx.index), "f": fx.values}), how="left")
    D = pd.merge_asof(D, usd(us), on="d"); D["U"] = D.x * D.f; D["y"] = D.d.dt.year; V = 1 / (1 + (1 - u) * .001425 + u * .0015); path = [1.0, V]; b = D.iloc[0]
    for y, G in D.groupby("y"):
        for _, r in G.iterrows():
            if r.d == D.d[0]: continue
            wt, wu = (1 - u) * r.t / b.t, u * r.U / b.U; now = V * (wt + wu)
            if r.d == G.d.iloc[0] and y > 2017 and u < 1:
                need = (1 - u) * now - V * wt; now -= abs(need) * ((.001425 if need > 0 else .002425) + .0015); V, b = now, r
            path.append(now)
    p = pd.Series(path); an, dd = p.iloc[-1] ** (245 / 2313) - 1, (p / p.cummax() - 1).min(); o = A[(A.組 == tag) & (A.美股腿 == us) & (A.美股比例 == u)].iloc[0]
    ok = abs(an - o.台幣年化) < 2e-6 and abs(dd - o.台幣回落) < 2e-6; bad += not ok; print(tw, us, u, len(D), "核對 %.6f %.6f｜主程式 %.6f %.6f" % (an, dd, o.台幣年化, o.台幣回落), "相符" if ok else "不符")
print("不符", bad); sys.exit(bad > 0)
