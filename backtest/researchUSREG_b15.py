# -*- coding: utf-8 -*-
"""USREG-B15（sha 8aff61963dbd90e0）報酬；裁定 seq548、seq552 §四。用法：python <本檔> 3d1cad8705 <世界檔夾> <輸出夾>
分組：頻率表程式同一份（CAA 分割表未補的檔月不排）。甲：月底 d 收盤 → 持有月最後交易日收盤，等權，買回組（NS 最低一成）− 增發組（最高一成），逐月序列 CI。
乙：每月第一個交易日開盤，買回組全部重組成等權（留著的也調回等權），買賣各付 0.05%；斷點、下市處理同 researchUSC.book。2016-01-04 開盤～2026-08-31 收盤，對 ^SP500TR。"""
import contextlib, io, os, pickle, runpy, sys
import numpy as np, pandas as pd
C, W, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); FQ = os.path.expanduser("~/tw-p17/backtest/researchUSREG_b15_freq.py"); av = sys.argv; sys.argv = [FQ, C, W, OUT + "/_freq"]
with contextlib.redirect_stdout(io.StringIO()): Q = runpy.run_path(FQ)
sys.argv = av; K, R, VV, es, m5, m4, tick, ds, cal = (Q[k] for k in ("K", "R", "VV", "es", "m5", "m4", "tick", "ds", "cal")); ym, last, Wd = R["ym"], R["last"], R["Wd"]; caa = 0
for e in es:
    for j in [j for j in VV[e] if tick[j] == "CAA" and VV[e][j] < -.7]: del VV[e][j]; caa += 1
assert caa == 10, caa
def tiles(v, q): o = sorted(v, key=lambda j: (v[j], tick[j])); n = len(o); g = [[] for _ in range(q)]; [g[k * q // n].append(j) for k, j in enumerate(o)]; return g
def fwd(e, h): k = int(ym[e]) + h - 1; b = last.get(k); return None if b is None or ds[b][:7] > "2026-11" else K.period_ret(e - 1, b)
mean = lambda r, g: np.nanmean(r[g])
def nw(x, L): x = np.asarray(x); u = x - x.mean(); n = len(x); s = u @ u + 2 * sum((1 - l / (L + 1)) * (u[l:] @ u[:-l]) for l in range(1, L + 1)); se = np.sqrt(s) / n; return dict(月數=n, 平均=x.mean(), lo=x.mean() - 1.96 * se, hi=x.mean() + 1.96 * se)
rows, M, G = [], [], {}
u_of = lambda e: e if ds[e - 1] < "2016-01-01" else e - 1
r1 = {e: fwd(e, 1) for e in es}
for e in es:
    g = tiles(VV[e], 10); G[e] = g; r = r1[e]; x = VV[e]; z = [j for j in x if abs(x[j]) < 1e-3]; al = list(x); M.append(dict(持有月=ds[e][:7], 買回組=mean(r, g[0]), 增發組=mean(r, g[9]), 差=mean(r, g[0]) - mean(r, g[9]), 全部可排=mean(r, al), 沒變組=mean(r, z), 大盤=R["B"][last[int(ym[e])]] / R["B"][e - 1] - 1, 沒有報酬的檔數=int(np.isnan(r[g[0] + g[9]]).sum()), **{f"第{i + 1}組": mean(r, g[i]) for i in range(10)}))
T = pd.DataFrame(M); T.round(6).to_csv(OUT + "/B15_monthly_ret.csv", index=False, encoding="utf-8-sig")
add = lambda nm, s: rows.append(dict(項目=nm, **{k: s[k] for k in ("月數", "平均", "lo", "hi")}))
add("甲 主量：買回組−增發組（次月）", K.month_series_ci(T.差)); add("買回組−全部可排", K.month_series_ci(T.買回組 - T.全部可排)); add("增發組−全部可排", K.month_series_ci(T.增發組 - T.全部可排)); add("沒變組−全部可排（|NS|<0.001）", K.month_series_ci(T.沒變組 - T.全部可排)); add("買回組−^SP500TR", K.month_series_ci(T.買回組 - T.大盤))
for nm, mm in (("只 S&P 500", m5), ("只 S&P 400", m4)):
    d = []
    for e in es: g = tiles({j: v for j, v in VV[e].items() if mm[u_of(e), j]}, 10); d.append(mean(r1[e], g[0]) - mean(r1[e], g[9]))
    add(f"甲 {nm}", K.month_series_ci(d))
d12 = [mean(r, G[e][0]) - mean(r, G[e][9]) for e in es for r in [fwd(e, 12)] if r is not None]; add("甲 持有12個月（重疊窗，Newey-West 11 期）", nw(d12, 11))
for a, b in (("2016", "2020"), ("2021", "2026")): add(f"甲 {a}～{b}", K.month_series_ci(T.差[(T.持有月.str[:4] >= a) & (T.持有月.str[:4] <= b)]))
rg = np.random.default_rng(5); F = np.zeros(200)
for e in es:
    ks = np.array(list(VV[e])); n = len(ks); q = np.arange(n) * 10 // n; r = r1[e][ks]
    for i in range(200): p = rg.permutation(n); F[i] += np.nanmean(r[p[q == 0]]) - np.nanmean(r[p[q == 9]])
F /= len(es); pct = 100 * (F < T.差.mean()).mean()
A = pd.DataFrame(rows); print(A.round(5).to_string()); print("假訊號 200 次：中位 %.5f 95分位 %.5f 真的在第 %.1f 百分位" % (np.median(F), np.quantile(F, .95), pct)); A["假訊號百分位"] = [pct] + [np.nan] * (len(A) - 1); A.round(6).to_csv(OUT + "/B15_jia.csv", index=False, encoding="utf-8-sig")
def ewbook(G_, t0, t1, c=K.COST):
    O, CF, V, la, bk = Wd["O"], Wd["CF"], Wd["valid"], Wd["last"], Wd["pb"]; eq = np.ones(len(ds)); cash, u, ent = 1.0, {}, {}; buy = cost = 0.0; cnt = dict(斷點=0, 下市=0, 開盤無效沒買=0, 開盤無效沒賣=0)
    for t in range(t0, t1 + 1):
        for j in list(u):
            px = CF[t - 1, j] if t > ent[j] and bk[t, j] else CF[la[j], j] if t > la[j] else None
            if px is not None: cnt["斷點" if t <= la[j] else "下市"] += 1; x = u.pop(j) * px; cash += x * (1 - c); cost += x * c
        if t in G_:
            ok = lambda j: V[t, j] and np.isfinite(O[t, j]) and O[t, j] > 0
            cur = {j: u[j] * (O[t, j] if ok(j) else CF[t - 1, j]) for j in u}; tot = cash + sum(cur.values()); tg = G_[t]; fx = {j for j in u if not ok(j)}; cnt["開盤無效沒賣"] += len(fx - set(tg)); bu = [j for j in tg if ok(j)]; cnt["開盤無效沒買"] += len([j for j in tg if not ok(j) and j not in u]); T_ = tot
            for _ in range(50): w = T_ / len(tg); tr = sum(abs(w - cur.get(j, 0)) for j in bu) + sum(cur[j] for j in u if j not in fx and j not in bu); T_ = tot - c * tr
            w = T_ / len(tg); b_ = sum(max(w - cur.get(j, 0), 0) for j in bu); buy += b_ / tot; cost += c * tr; nu = {j: u[j] for j in fx}; nu.update({j: w / O[t, j] for j in bu}); ent = {j: ent.get(j, t) if j in u else t for j in nu}; u = nu; cash = T_ - sum(w for j in bu) - sum(cur[j] for j in fx)
        eq[t] = cash + sum(n_ * CF[t, j] for j, n_ in u.items())
    return eq, buy, cost, cnt
t0, t1 = es[0], int(last[2026 * 12 + 7]); a = t0 - 1; eq, buy, cost, cnt = ewbook({e: G[e][0] for e in es}, t0, t1); s, b0 = K.metrics(eq, a, t1), K.metrics(R["B"], a, t1); yrs = (t1 - a) / 252; seg = eq[a:t1 + 1]; dd = seg / np.maximum.accumulate(seg); lo = int(dd.argmin()); hi = int(seg[:lo + 1].argmax())
Y = pd.DataFrame([dict(對象="買回組等權", **s, 判=K.label(s["年化"], s["回落"], b0["年化"], b0["回落"]), 每年換手=buy / yrs, 回落起=ds[a + hi], 回落底=ds[a + lo], **cnt), dict(對象="^SP500TR", **b0)]); print(ds[a], ds[t1]); print(Y.round(4).T.to_string()); Y.round(6).to_csv(OUT + "/B15_yi.csv", index=False, encoding="utf-8-sig")
yr = lambda q: (lambda y: y / y.shift().fillna(1) - 1)(pd.Series(q[a:t1 + 1] / q[a], index=[d[:4] for d in ds[a:t1 + 1]]).groupby(level=0).last()); Yr = pd.DataFrame({"買回組": yr(eq), "大盤": yr(R["B"])}); tm = T.assign(年=T.持有月.str[:4]).groupby("年"); Yr["甲月差平均"] = tm.差.mean(); Yr["買回組平均NS"] = pd.Series({y: np.mean([np.mean([VV[e][j] for j in G[e][0]]) for e in es if ds[e][:4] == y]) for y in tm.groups}); Yr["增發組平均NS"] = pd.Series({y: np.mean([np.mean([VV[e][j] for j in G[e][9]]) for e in es if ds[e][:4] == y]) for y in tm.groups}); Yr["買回組檔數"] = pd.Series({y: np.mean([len(G[e][0]) for e in es if ds[e][:4] == y]) for y in tm.groups}); print(Yr.round(4).to_string()); Yr.round(5).to_csv(OUT + "/B15_yearly_ret.csv", encoding="utf-8-sig")
print("各組次月平均", T[[f"第{i}組" for i in range(1, 11)]].mean().round(5).tolist(), "沒有報酬檔月", T.沒有報酬的檔數.sum()); pickle.dump(dict(VV={ds[e]: {tick[j]: x for j, x in VV[e].items()} for e in es}, D=T.差.tolist(), eq=eq), open(OUT + "/_b15.pkl", "wb"))
