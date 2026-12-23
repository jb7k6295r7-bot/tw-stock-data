"""B15、B17 報酬獨立核對：直接讀 world.npz，不用 researchUSC 的函式；分組名單讀報酬程式存的逐檔數值再自己分。組合用股數帳本重記。"""
import os, pickle, sys
import numpy as np
U = os.path.expanduser("~/us_work"); z = np.load(U + "/world_main_20261130/world.npz"); D = [str(x)[:10] for x in z["cal"].astype("datetime64[D]")]; tk = {str(t): i for i, t in enumerate(z["tick"])}; O, C, V, PB = z["O"], z["C"], z["valid"], z["pb"]; n = len(D)
F = C.copy()
for t in range(1, n): m = np.isnan(F[t]); F[t, m] = F[t - 1, m]
LV = np.array([np.flatnonzero(V[:, j])[-1] if V[:, j].any() else -1 for j in range(V.shape[1])]); pos = {d: i for i, d in enumerate(D)}
def mret(d0, j):
    e = pos[d0]; b = max(i for i in range(e, min(e + 25, n)) if D[i][:7] == d0[:7]); a = e - 1
    if not V[max(a - 4, 0):a + 1, j].any() or PB[a + 1:b + 1, j].any(): return np.nan
    return F[b, j] / F[a, j] - 1
def grp(v, q): o = sorted(v, key=lambda t: (v[t], t)); return [[t for k, t in enumerate(o) if k * q // len(o) == g] for g in range(q)]
def st(eq): r = (eq[-1] / eq[0]) ** (252 / (len(eq) - 1)) - 1; m = min(eq[i] / max(eq[:i + 1]) for i in range(len(eq))) - 1 if len(eq) < 400 else (np.array(eq) / np.maximum.accumulate(eq)).min() - 1; return r, m, r / -m
A = pickle.load(open(U + "/b15_ret/_b15.pkl", "rb")); L = {}; dm = []
for d0, v in A["VV"].items(): g = grp(v, 10); L[d0] = g[0]; dm.append(np.nanmean([mret(d0, tk[t]) for t in g[0]]) - np.nanmean([mret(d0, tk[t]) for t in g[9]]))
print("B15 甲 128 月差 最大差 %.2e 平均 %.5f" % (max(abs(np.array(dm) - A["D"])), np.mean(dm)))
t0, t1 = pos["2016-01-04"], pos["2026-08-31"]; cash, sh, bt = 1.0, {}, {}; eq = [1.0]; c = .0005
for t in range(t0, t1 + 1):
    for s in [s for s in sh if (PB[t, tk[s]] and t > bt[s]) or t > LV[tk[s]]]: j = tk[s]; x = sh.pop(s) * F[t - 1, j]; cash += x - x * c
    if D[t] in L:
        op = lambda s: O[t, tk[s]] if V[t, tk[s]] and O[t, tk[s]] > 0 else None; val = {s: q * (op(s) or F[t - 1, tk[s]]) for s, q in sh.items()}; tot = cash + sum(val.values()); buyable = [s for s in L[D[t]] if op(s)]; lo_, hi_ = tot * .99, tot
        for _ in range(80):                                  # 二分法解「付完成本後的總額」
            mid = (lo_ + hi_) / 2; w = mid / len(L[D[t]]); f = c * (sum(abs(w - val.get(s, 0)) for s in buyable) + sum(x for s, x in val.items() if s not in buyable and op(s))); lo_, hi_ = (mid, hi_) if mid + f < tot else (lo_, mid)
        w = lo_ / len(L[D[t]]); new = {s: w / op(s) for s in buyable}
        for s in sh:
            if not op(s): new[s] = sh[s]
        cash = tot - f - sum(w for s in buyable) - sum(val[s] for s in sh if not op(s)); bt = {s: bt.get(s, t) if s in sh else t for s in new}; sh = new
    eq.append(cash + sum(q * F[t, tk[s]] for s, q in sh.items()))
print("B15 乙 %.4f %.4f %.4f" % st(np.array(eq)), "逐日淨值最大相對差 %.1e" % np.max(np.abs(np.array(eq) / A["eq"][t0 - 1:t1 + 1] - 1)))
B = pickle.load(open(U + "/b17_ret/_b17.pkl", "rb")); dm = []; bad = {}
for d0, v in B["VV"].items(): g = grp({t: x[0] for t, x in v.items()}, 5); bad[d0] = set(g[4]); dm.append(np.nanmean([mret(d0, tk[t]) for t in g[0]]) - np.nanmean([mret(d0, tk[t]) for t in g[4]]))
print("B17 甲 最大差 %.2e 平均 %.5f" % (max(abs(np.array(dm) - B["D"])), np.mean(dm)))
def c3s(ex):
    t0 = pos["2017-01-03"]; cash, sh = 1.0, {}; eq = [1.0]; pend = set()                # sh：代號 → (股數, 買進額, 買進日)
    for t in range(t0, t1 + 1):
        for s in list(sh):
            j = tk[s]
            if (PB[t, j] and t > sh[s][2]) or t > LV[j]: q = sh.pop(s); cash += q[0] * F[t - 1 if t <= LV[j] else LV[j], j] - q[1] * c; pend.discard(s)
        if D[t] in B["keep"]: pend = {s for s in sh if s not in set(B["keep"][D[t]])}
        for s in sorted(pend, key=lambda s: tk[s]):
            if V[t, tk[s]] and O[t, tk[s]] > 0: q = sh.pop(s); cash += q[0] * O[t, tk[s]] - q[1] * c; pend.discard(s)
        if D[t] in B["buy"]:
            w = [s for s in B["buy"][D[t]] if not (ex and s in bad[D[t]]) and s not in sh][:8 - len(sh)]
            for s in w:
                if V[t, tk[s]] and O[t, tk[s]] > 0: a = min(eq[-1] / 8, cash)
                if V[t, tk[s]] and O[t, tk[s]] > 0 and a <= 1e-12: break                # 沒現金就不買，不佔格
                if V[t, tk[s]] and O[t, tk[s]] > 0: cash -= a; sh[s] = (a / O[t, tk[s]], a, t)
        eq.append(cash + sum(q[0] * F[t, tk[s]] for s, q in sh.items()))
    return np.array(eq)
for ex, k in ((0, "e0"), (1, "e1")): q = c3s(ex); print("B17 乙", ("原版", "排除")[ex], "%.4f %.4f %.4f" % st(q), "逐日最大相對差 %.1e" % np.max(np.abs(q / B[k][pos["2017-01-03"] - 1:t1 + 1] - 1)))
