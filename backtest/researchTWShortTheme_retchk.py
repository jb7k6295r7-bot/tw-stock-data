"""台股短期題材股報酬獨立核對：①甲抽 60 檔的每一筆 120 日報酬，從 CSV 重算；②乙另寫狀態機（價格逐檔從 CSV 讀、營收從原檔算），比 改版／原策略 各 2 顆種子的年化與回落。
用法：<快照夾> <件數表輸出夾> <事件抽核用：主程式報酬存檔 npz>"""
import sys, os, random, bisect, glob
import numpy as np, pandas as pd
S, FQ, MAIN = sys.argv[1:4]; HERE = os.path.dirname(os.path.abspath(__file__)); src = open(HERE + "/researchTWShortTheme_chk.py").read(); keep = sys.argv; sys.argv = ["x", S, FQ]; exec(src.split("def one(s):")[0]); exec("def rf(f):" + src.split("def rf(f):")[1].split("if __name__")[0]); sys.argv = keep
T = len(cal); ALL = pd.read_csv(FQ + "/events_original_all.csv.gz", dtype=str); s0 = day(2017, 1, 1); K = {}
def px(s):
    if s in K: return K[s]
    x = pd.read_csv(D + f"stocks/{s}.csv", dtype=str); x = x[(x.valid_bar == "1") & x.market.isin(["twse", "tpex"]) & x.date.isin(ci)].copy(); x["c"] = pd.to_numeric(x.close); x = x[x.c > 0].sort_values("date"); p = D + f"adj/{s}.csv"; ev = []
    if os.path.exists(p): a = pd.read_csv(p); ev = [(d, float(f)) for d, f in zip(a.date.astype(str), a.factor) if f == f]
    o, h, l = (pd.to_numeric(x[k], errors="coerce").to_numpy() for k in ("open", "high", "low")); r = {}; pc = None
    for i, (d, c) in enumerate(zip(x.date, x.c)):
        f = float(np.prod([y for q, y in ev if q > d] or [1.])); a = c * f; g = 0 if pc is None else a / pc - 1; r[ci[d]] = ((o[i] if o[i] > 0 else c) * f, a, h[i] == l[i] and g >= .085, h[i] == l[i] and g <= -.085); pc = a
    full, last = [], None
    for t in range(T): last = r[t][1] if t in r else last; full.append(last)
    K[s] = (r, full, max(r) if r else -1); return K[s]
RVD = {}
def rev(s):
    if s not in RVD:
        v = {}
        for m in ("twse", "tpex"):
            for f in RV[m]:
                if s in f: v[f[s][0]] = f[s][1]
        for m, b in DL.get(s, []): v.setdefault(m, b)
        RVD[s] = v
    return RVD[s]
def sh(m, k): n = int(m[:4]) * 12 + int(m[5:]) - 1 - k; return f"{n // 12}-{n % 12 + 1:02d}"
def yoy(s, m): v = rev(s); a, b = [v.get(sh(m, k)) for k in range(3)], [v.get(sh(m, 12 + k)) for k in range(3)]; return None if None in a or None in b or sum(b) <= 0 else sum(a) / sum(b) - 1
AD = {}
for y in range(2014, 2027):
    for q in range(1, 13):
        p = f"{y}-{q:02d}"; n = sh(p, -1)
        if p <= "2026-11": AD[day(int(n[:4]), int(n[5:]), 16 if p >= "2026-01" else 11)] = p
AK = sorted(AD); IDS = sorted(set(E["代號"]) | set(O["代號"]))
def book(new, seed):
    ev = E if new else O; go = {}
    for d, s in sorted(zip(ev["訊號日"], ev["代號"])): go.setdefault(ci[d] + 1, []).append(s)
    sig = {(ci[d], s) for d, s in zip(ALL["訊號日"], ALL["代號"])}; rg = np.random.default_rng(seed); cash = 1.0; hold = {}; curve = [1.0]
    for t in range(s0 + 1, T):
        for s in list(hold):
            r, full, lst = px(s); h = hold[s]
            if t > lst and lst < T - 1: cash += h["n"] * full[t] * (1 - .004425); del hold[s]; continue
            if t not in r or r[t][3]: continue
            if h["out"] or t >= h["due"]: cash += h["n"] * r[t][0] * (1 - .004425); del hold[s]
            elif h["half"] == "排定": cash += h["n"] * .5 * r[t][0] * (1 - .004425); h["n"] *= .5; h["u"] *= .5; h["half"] = "完成"
        val = cash + sum(h["n"] * (px(s)[0][t][0] if t in px(s)[0] else px(s)[1][t]) for s, h in hold.items()); used = sum(h["u"] for h in hold.values())
        for s, h in hold.items():
            if h["add"] == "排定":
                h["add"] = "完成"; r = px(s)[0]
                if t in r and not r[t][2] and used + .5 <= 10 + 1e-9 and cash > 1e-6: pay = min(val * .05, cash); cash -= pay; h["n"] += pay * (1 - .001425) / r[t][0]; h["u"] += .5; used += .5
        u = .5 if new else 1.; c = [s for s in go.get(t, []) if s not in hold and t in px(s)[0] and not px(s)[0][t][2]]
        for i in rg.permutation(len(c)):
            if used + u > 10 + 1e-9 or cash <= 1e-6: break
            s = c[i]; r, full, _ = px(s); pay = min(val * u / 10, cash); cash -= pay; g = yoy(s, AD[AK[bisect.bisect_right(AK, t - 1) - 1]]); hold[s] = dict(n=pay * (1 - .001425) / r[t][0], due=t + 120, pk=0., half="", out=False, u=u, add="", mx=-9. if g is None else g, pos=g is not None and g > 0); used += u
        for s, h in hold.items():
            f = px(s)[1][t]; h["pk"] = max(h["pk"], f)
            if new and t in AD:
                g = yoy(s, AD[t])
                if g is not None:
                    h["mx"] = max(h["mx"], g); h["out"] |= (h["mx"] >= .2 and g < h["mx"] / 2) or (h["pos"] and g < 0); h["pos"] |= g > 0
            if (t, s) in sig: h["due"] = t + 121; h["add"] = "排定" if new and not h["add"] else h["add"]
            if not h["half"] and f <= h["pk"] * .85 * (1 + 1e-9): h["half"] = "排定"
        curve.append(cash + sum(h["n"] * px(s)[1][t] for s, h in hold.items()))
    e = np.array(curve); return float(e[-1] ** (245 / (len(e) - 1)) - 1), float((e / np.maximum.accumulate(e) - 1).min())
z = np.load(MAIN); random.seed(3); pick = random.sample(sorted(set(E["代號"])), 60); M = {(str(d), str(s)): x for d, s, x in zip(z["d"], z["s"], z["x"])}; n = k = 0
for d, s in zip(E["訊號日"], E["代號"]):
    if s not in pick: continue
    r, full, lst = px(s); e = ci[d] + 1
    while e < T and e not in r: e += 1
    v = np.nan
    if e < T and e + 120 < T:
        x = e + 120
        while x < T and x not in r: x += 1
        v = (r[x][0] if x < T else full[lst] if lst < T - 1 else np.nan) / r[e][0] - 1
    m = M[(d, s)]; n += 1; k += (v != v and m != m) or abs(v - m) < 1e-10
print("甲 抽核", n, "筆，相同", k); w = z["seed"]; 
for a, new in (("改版", True), ("原策略", False)):
    for s in (0, 1): b = book(new, s); q = w[0 if new else 1, s]; print("乙", a, "種子", s, tuple(round(v, 10) for v in b), "主程式", tuple(round(float(v), 10) for v in q[:2]), "同" if abs(b[0] - q[0]) < 1e-9 and abs(b[1] - q[1]) < 1e-9 else "不同")
