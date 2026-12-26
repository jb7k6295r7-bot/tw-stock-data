# -*- coding: utf-8 -*-
"""獨立核對 USREG-B20 與 C3s 兩件描述（⛔ 不呼叫主程式的計算函式；C3s 名單自己逐股重算、換股簿用迴圈另寫）。用法：python <本檔> <B20 夾> <C3s 夾>"""
import csv, io, json, math, os, subprocess, sys
import numpy as np, pandas as pd
b20, c3 = sys.argv[1:3]; bad = 0
def same(nm, x, y, tol):
    global bad; ok = abs(x - y) <= tol; bad += not ok; print("同" if ok else "⛔不同", nm, x, y)
def fr(f):
    t = subprocess.check_output(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"94d866b043a6009e074d06aafc52c776f3b20988:data/macro/{f}.csv"], text=True); return {r["month"][:7]: r for r in csv.DictReader(io.StringIO(t))}
S6, S10, FF, MO = (fr(f"french_{x}_monthly") for x in ("6_size_mom", "10_mom", "ff3", "mom_factor"))
def path(rs):
    e = pk = 1.0; dd = 0.0
    for r in rs: e *= 1 + r / 100; pk = max(pk, e); dd = min(dd, e / pk - 1)
    return e ** (12 / len(rs)) - 1, dd, e - 1
for r in csv.DictReader(open(b20 + "/B20_segments.csv", encoding="utf-8-sig")):
    z = r["段"].split(" ")[-1].split("～") if "-" in r["段"] else None
    a, b = (z[0], z[1] if len(z[1]) == 7 else z[0][:5] + z[1]) if z else (r["段"][:4] + "-01", r["段"][-4:] + "-12")
    ms = [m for m in sorted(FF) if a <= m <= b and m in S6]; assert len(ms) == int(r["月數"]), (r["段"], a, b, len(ms))
    x = path([float(S6[m]["big_high"] if r["組合"] == "BigHigh" else S10[m]["p10_high"]) for m in ms]); k = path([float(FF[m]["mkt_rf"]) + float(FF[m]["rf"]) for m in ms])
    v = [(x[2], "累計"), (k[2], "累計_Mkt")] + ([(x[0], "年化_未扣"), (x[1], "回落"), (k[0], "年化_Mkt"), (k[1], "回落_Mkt")] if len(ms) >= 12 else [])
    ok = all(abs(p - float(r[q])) < 1e-9 * max(1, abs(p)) for p, q in v)
    if len(ms) >= 12:
        c = x[0] - .01; ok &= r["標籤_扣1.0點"] == ("合格" if c > k[0] and c / -x[1] >= k[0] / -k[1] else "另列" if c > k[0] else "不合格")
    bad += not ok; print("同" if ok else "⛔不同", r["段"], r["組合"])
# C3s
J = json.load(open(c3 + "/C3s_desc_summary.json", encoding="utf-8")); z = np.load(os.path.expanduser("~/us_work/a4/world_20261006_881c86a.npz")); cal = pd.DatetimeIndex(z["cal"]); O, C, V, M5, PB, RC = (z[k] for k in ("O", "C", "valid", "m5", "pb", "RCu")); n, m = C.shape
CF = np.empty_like(C); cur = np.full(m, np.nan)
for t in range(n): cur = np.where(np.isfinite(C[t]), C[t], cur); CF[t] = cur
ym = [d.year * 12 + d.month for d in cal]; end = {}; beg = {}
for i, k in enumerate(ym): end[k] = i; beg.setdefault(k, i)
w1 = int(np.flatnonzero(cal == "2026-09-30")[0]); lastv = [int(np.flatnonzero(V[:, j])[-1]) if V[:, j].any() else -1 for j in range(m)]; rk = {}
for k in sorted(beg):
    e = beg[k]
    if e == 0 or e > w1 or k - 13 not in end: continue
    p, q = end[k - 13], end[k - 2]; L = []
    for j in np.flatnonzero(M5[e - 1]):
        if V[max(p - 4, 0):p + 1, j].any() and V[max(q - 4, 0):q + 1, j].any() and not PB[p + 1:e, j].any() and np.isfinite(CF[q, j] / CF[p, j]): L.append((-(CF[q, j] / CF[p, j] - 1), int(j)))
    L.sort(); rk[e] = ([j for _, j in L[:math.ceil(.1 * len(L))]], {j for _, j in L[:math.ceil(.2 * len(L))]})
rk = {e: v for e, v in rk.items() if v[0]}; t0 = min(rk); a0 = t0 - 1; raw = pd.DataFrame(np.where(RC > 0, RC, np.nan)).ffill().to_numpy()
def run(order, real):
    cash = 1.0; H = {}; pend = set(); eq = [1.0]
    def bf(s): return (max(.35, .0035 * s) + .0002 * s) / 310 if real else 0.0
    def sf(s, g): return (max(.35, .0035 * s) + .0002 * s + .0000206 * 310 * g) / 310 if real else .0005
    for t in range(t0, w1 + 1):
        for j in list(H):
            px = CF[t - 1, j] if (PB[t, j] and t > H[j]["t"]) else CF[lastv[j], j] if t > lastv[j] else None
            if px is not None: h = H.pop(j); pend.discard(j); g = px / h["p"]; cash += h["a"] * g - h["a"] * sf(h["s"], g)
        if t in rk: pend = {j for j in (pend | set(H)) if j not in rk[t][1]}
        for j in sorted(pend & set(H)):
            if V[t, j] and O[t, j] > 0: h = H.pop(j); pend.discard(j); g = O[t, j] / h["p"]; cash += h["a"] * g - h["a"] * sf(h["s"], g)
        if t in rk:
            for j in [j for j in order(t) if j not in H][:8 - len(H)]:
                if V[t, j] and O[t, j] > 0:
                    s = 310 / raw[t - 1, j]; a = min(eq[-1] / 8, cash / (1 + bf(s)))
                    if a <= 1e-12: break
                    cash -= a + a * bf(s); H[j] = dict(p=O[t, j], a=a, t=t, s=s)
        eq.append(cash + sum(h["a"] * CF[t, j] / h["p"] for j, h in H.items()))
    e = np.array(eq); return e, e[-1] ** (252 / (w1 - a0)) - 1, (e / np.maximum.accumulate(e) - 1).min()
e, y, dd = run(lambda t: rk[t][0], False); same("原口徑年化", y, J["c 實際成本"]["原口徑（每趟賣出時收 0.05%）"]["年化"], 1e-9); same("原口徑回落", dd, J["c 實際成本"]["原口徑（每趟賣出時收 0.05%）"]["回落"], 1e-9)
_, y, dd = run(lambda t: rk[t][0], True); same("IB 年化", y, J["c 實際成本"]["IB實際（每筆310美元）"]["年化"], 1e-9); same("IB 回落", dd, J["c 實際成本"]["IB實際（每筆310美元）"]["回落"], 1e-9)
T = pd.read_csv(c3 + "/C3s_luck_1000.csv", encoding="utf-8-sig")
for r in (0, 1, 7, 123, 999):
    g = np.random.default_rng([20261226, 558, r]); P = {t: [int(x) for x in g.permutation(rk[t][0])] for t in sorted(rk)}; _, y, dd = run(lambda t: P[t], False); same(f"隨機{r} 年化", y, T["年化"][r], 1e-9); same(f"隨機{r} 回落", dd, T["回落"][r], 1e-9)
A = J["a 運氣分布"]; same("年化百分位", float((T["年化"] < J["c 實際成本"]["原口徑（每趟賣出時收 0.05%）"]["年化"]).mean()), A["C3s百分位"]["年化"], 1e-12); same("隨機年化中位", float(T["年化"].median()), A["年化"]["中位"], 1e-9)
me = {}; 
for i, v in enumerate(e): me[str(cal[a0 + i])[:7]] = v
ks = sorted(me); ms = [k for k in ks if "2017-01" <= k <= "2026-09"]; Y = np.array([me[k] / me[ks[ks.index(k) - 1]] - 1 - float(FF[k]["rf"]) / 100 for k in ms]); X = np.array([[1, float(FF[k]["mkt_rf"]) / 100, float(MO[k]["mom"]) / 100] for k in ms]); be = np.linalg.lstsq(X, Y, rcond=None)[0]; u = Y - X @ be; T_ = len(Y); H_ = np.zeros((3, 3))
for i in range(T_):
    for l in range(-3, 4):
        if 0 <= i + l < T_: H_ += (1 - abs(l) / 4) * u[i] * u[i + l] * np.outer(X[i], X[i + l])
iv = np.linalg.inv(X.T @ X); se = np.sqrt(np.diag(iv @ H_ @ iv)); B = J["b 迴歸"]
same("月數", T_, B["月數"], 0); same("截距", be[0] * 12, B["截距_年"]["值"], 1e-9); same("市場", be[1], B["市場係數"]["值"], 1e-9); same("動能", be[2], B["動能係數"]["值"], 1e-9); same("截距下緣", (be[0] - 1.96 * se[0]) * 12, B["截距_年"]["95%"][0], 1e-9); same("動能下緣", be[2] - 1.96 * se[2], B["動能係數"]["95%"][0], 1e-9)
print("不同合計", bad)
