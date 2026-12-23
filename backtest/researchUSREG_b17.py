# -*- coding: utf-8 -*-
"""USREG-B17（sha 2d9c7878589880f7）報酬；裁定 seq548、seq552 §三。用法：python <本檔> c7f2b7236a <相似度 csv> <世界檔夾> <輸出夾>
分組：頻率表程式同一份。甲：改最少一組 − 改最多一組，次月等權月差（月底收盤 → 持有月最後交易日收盤），逐月序列 CI。乙：C3s 正式引擎 researchUSC（⛔ 未改），候選去掉改最多一組；2017-01-03 開盤～2026-08-31 收盤，兩版同一天空手起步。"""
import contextlib, io, os, pickle, runpy, subprocess, sys
import numpy as np, pandas as pd
C, SIM, W, OUT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True); FQ = os.path.expanduser("~/tw-p17/backtest/researchUSREG_b17_freq.py"); av = sys.argv; sys.argv = [FQ, C, SIM, W, OUT + "/_freq"]
with contextlib.redirect_stdout(io.StringIO()): Q = runpy.run_path(FQ)
sys.argv = av; K, R, VV, es, G5, BUY, KEEP, tick, ds = (Q[k] for k in ("K", "R", "VV", "es", "G5", "BUY", "KEEP", "tick", "ds")); ym, last, Wd = R["ym"], R["last"], R["Wd"]
def tiles(v, q=5): o = sorted(v, key=lambda j: (v[j], tick[j])); n = len(o); g = [[] for _ in range(q)]; [g[k * q // n].append(j) for k, j in enumerate(o)]; return g
def fwd(e, h): b = last.get(int(ym[e]) + h - 1); return None if b is None or ds[b][:7] > "2026-11" else K.period_ret(e - 1, b)
mean = lambda r, g: np.nanmean(r[g])
def nw(x, L): x = np.asarray(x); u = x - x.mean(); n = len(x); s = u @ u + 2 * sum((1 - l / (L + 1)) * (u[l:] @ u[:-l]) for l in range(1, L + 1)); se = np.sqrt(s) / n; return dict(月數=n, 平均=x.mean(), lo=x.mean() - 1.96 * se, hi=x.mean() + 1.96 * se)
G = {e: tiles({j: x[0] for j, x in VV[e].items()}) for e in es}; GJ = {e: tiles({j: -x[1] for j, x in VV[e].items()}) for e in es}; assert all(set(G[e][4]) == G5[e] for e in es); r1 = {e: fwd(e, 1) for e in es}
T = pd.DataFrame([dict(持有月=ds[e][:7], 改最少=mean(r1[e], G[e][0]), 改最多=mean(r1[e], G[e][4]), 差=mean(r1[e], G[e][0]) - mean(r1[e], G[e][4]), Jaccard差=mean(r1[e], GJ[e][0]) - mean(r1[e], GJ[e][4]), 全部可排=mean(r1[e], list(VV[e])), **{f"第{i + 1}組": mean(r1[e], G[e][i]) for i in range(5)}) for e in es]); T.round(6).to_csv(OUT + "/B17_monthly_ret.csv", index=False, encoding="utf-8-sig")
rows = []; add = lambda nm, s: rows.append(dict(項目=nm, **{k: s[k] for k in ("月數", "平均", "lo", "hi")})); y = T.持有月.str[:4]
add("甲 主量：改最少−改最多（次月）", K.month_series_ci(T.差)); add("改最多−全部可排", K.month_series_ci(T.改最多 - T.全部可排)); add("改最少−全部可排", K.month_series_ci(T.改最少 - T.全部可排)); add("甲 Jaccard 版", K.month_series_ci(T.Jaccard差)); add("甲 2016～2017", K.month_series_ci(T.差[y <= "2017"])); add("甲 2018～2026", K.month_series_ci(T.差[y >= "2018"]))
for h in (3, 6, 12): add(f"甲 持有{h}個月（重疊窗，Newey-West {h - 1} 期）", nw([mean(r, G[e][0]) - mean(r, G[e][4]) for e in es for r in [fwd(e, h)] if r is not None], h - 1))
rg = np.random.default_rng(5); F = np.zeros(200)
for e in es:
    ks = np.array(list(VV[e])); n = len(ks); q = np.arange(n) * 5 // n; r = r1[e][ks]
    for i in range(200): p = rg.permutation(n); F[i] += np.nanmean(r[p[q == 0]]) - np.nanmean(r[p[q == 4]])
F /= len(es); pct = 100 * (F < T.差.mean()).mean(); A = pd.DataFrame(rows); A["假訊號百分位"] = [pct] + [np.nan] * (len(A) - 1); print(A.round(5).to_string()); print("假訊號 中位 %.5f 95分位 %.5f" % (np.median(F), np.quantile(F, .95))); print("各組", T[[f"第{i}組" for i in range(1, 6)]].mean().round(5).tolist()); A.round(6).to_csv(OUT + "/B17_jia.csv", index=False, encoding="utf-8-sig")
ks = [e for e in es if BUY.get(e)]; assert ds[ks[0]] == "2017-01-03"; t0, t1 = ks[0], int(last[2026 * 12 + 7]); a = t0 - 1; kp = {e: KEEP[e] for e in ks}
def run(b): return K.rank_main(kp, b, t0, t1, a, t1)
B0 = {e: BUY[e] for e in ks}; B1 = {e: [j for j in BUY[e] if j not in G5[e]] for e in ks}; (h0, d0, s0, bm), (h1, d1, s1, _) = run(B0), run(B1); FF = []
for i in range(200):
    g = np.random.default_rng([5, i]); b = {}
    for e in ks: x = BUY[e]; q = set(g.choice(len(x), len(x) - len(B1[e]), replace=False)); b[e] = [j for k, j in enumerate(x) if k not in q]
    z = K.book(Wd, sorted(kp), kp, b, K.N_SLOTS, t0, t1); m = K.metrics(z["eq"], a, t1); FF.append((m["年化"], m["回落"], m["比值"]))
FF = np.array(FF); c1, c2 = s1["年化"] >= s0["年化"], s1["比值"] > s0["比值"]; vd = "暫定變好" if c1 and c2 else "另列" if c1 or c2 else "沒有變好"
P = pd.DataFrame([dict(版=n, **{k: s[k] for k in ("年化", "回落", "比值", "每年換手", "平均持股", "現金比例")}, 賣出筆=len(d)) for n, s, d in (("原 C3s", s0, d0), ("不買改最多", s1, d1))] + [dict(版="^SP500TR", **bm), dict(版="隨機排除 200 次中位", 年化=np.median(FF[:, 0]), 回落=np.median(FF[:, 1]), 比值=np.median(FF[:, 2]))]); P.loc[1, "判"] = vd; P.loc[1, "年化百分位"] = 100 * (FF[:, 0] < s1["年化"]).mean(); P.loc[1, "比值百分位"] = 100 * (FF[:, 2] < s1["比值"]).mean()
print(ds[a], ds[t1]); print(P.round(4).T.to_string()); P.round(6).to_csv(OUT + "/B17_yi.csv", index=False, encoding="utf-8-sig")
yr = lambda q: (lambda v: v / v.shift().fillna(1) - 1)(pd.Series(q[a:t1 + 1] / q[a], index=[d[:4] for d in ds[a:t1 + 1]]).groupby(level=0).last()); Yr = pd.DataFrame({"原C3s": yr(h0["eq"]), "不買改最多": yr(h1["eq"]), "大盤": yr(R["B"])}); print(Yr.round(4).to_string()); Yr.round(5).to_csv(OUT + "/B17_yearly_ret.csv", encoding="utf-8-sig")
nm = {}; [nm.update(pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/fundamentals/{f}.csv"], capture_output=True, check=True).stdout), dtype=str).fillna("").set_index("ticker").sec_name.to_dict()) for f in ("cik_map_sp400", "cik_map")]
X = Q["ex"]; H0 = h0["holds"]; ex = [(ds[e][:7], tick[j], nm.get(tick[j], "")) for p, e in zip([None] + ks[:-1], ks) for j in H0[e] if (p is None or j not in H0[p]) and j in G5[e]]; print("原版買進時落在改最多組", len(ex), "和頻率表相同", [x[:2] for x in ex] == sorted(X) or sorted(x[:2] for x in ex) == sorted(X)); pd.DataFrame(ex, columns=["持有月", "代號", "公司名（SEC）"]).to_csv(OUT + "/B17_excluded_buys_named.csv", index=False, encoding="utf-8-sig"); print(sorted({x[1:] for x in ex}))
pickle.dump(dict(VV={ds[e]: {tick[j]: x for j, x in VV[e].items()} for e in es}, D=T.差.tolist(), buy={ds[e]: [tick[j] for j in BUY[e]] for e in ks}, keep={ds[e]: [tick[j] for j in KEEP[e]] for e in ks}, m0=s0["年化"], m1=s1["年化"], e0=h0["eq"], e1=h1["eq"]), open(OUT + "/_b17.pkl", "wb"))
