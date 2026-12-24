"""USREG-B19 報酬獨立核對：①每筆 60 日超額用純迴圈從世界檔重算、甲1／甲2／甲3 用虛擬變數迴歸＋分群穩健標準誤重算；②組合另寫一套（先列好每檔的出場日、用股數帳本），三個組合各 3 顆種子比最終權益與最大回落。
用法：<世界檔夾> <B19 輸出夾> <季報酬程式同資料根>"""
import sys, os, csv, bisect, datetime as dt
import numpy as np, pandas as pd
W, OUT, ROOT = sys.argv[1:4]; z = np.load(W + "/world.npz"); ds = [str(x)[:10] for x in z["cal"]]; O, C, V, PB = z["O"], z["C"], z["valid"], z["pb"]; E = pd.read_pickle(OUT + "/_f/E.pkl"); Z = ds.index("2026-09-30"); EV = pd.read_csv(OUT + "/_f/_events.csv", dtype=str); tk = {str(t): i for i, t in enumerate(z["tick"])}
def ser(f, c):
    m = {r["date"]: float(r[c]) for r in csv.DictReader(open(ROOT + "/data/macro/" + f)) if r[c] not in ("", ".")}; o, l = [], None; k = sorted(m); 
    for d in ds: i = bisect.bisect_right(k, d); o.append(m[k[i - 1]])
    return o
B, TB = ser("yahoo_SP500TR.csv", "adjclose"), ser("fred_DTB3.csv", "value"); LV = {j: max(np.flatnonzero(V[:, j])) for j in set(tk[t] for t in EV["代號"])}
def one(j, e, h=60):
    if not V[e, j] or e + h > Z: return np.nan
    x = e + h
    while x < len(ds) and not V[x, j]: x += 1
    if x >= len(ds): x = LV[j]; p = C[x, j]; q = B[x]
    else: p = O[x, j]; q = B[x - 1]
    if x > Z or x <= e or PB[e + 1:x + 1, j].any(): return np.nan
    return p / O[e, j] - q / B[e - 1]
x = np.array([one(tk[a], ds.index(b) + 1) for a, b in zip(EV["代號"], EV["日期"])]); y = E.x60.to_numpy(); print("事件", len(x), "超額相同", int((np.isclose(x, y, atol=1e-10) | (np.isnan(x) & np.isnan(y))).sum()))
def reg(x, d, m):
    u = np.isfinite(x); x, d, m = x[u], d[u], m[u]; X = np.c_[np.ones(len(x)), d]; b = np.linalg.lstsq(X, x, rcond=None)[0]; r = x - X @ b; S = sum(np.outer(v, v) for v in (X[m == g].T @ r[m == g] for g in np.unique(m))); I = np.linalg.inv(X.T @ X); s = np.sqrt((I @ S @ I)[1, 1]); return b[1], b[1] - 1.96 * s, b[1] + 1.96 * s
m = EV["月"].to_numpy(); a = EV["②"].eq("True").to_numpy(float); c = EV["③"].eq("True").to_numpy(float); k = (EV["②狀態"] == "可判").to_numpy(); print("甲1", np.nanmean(x), "甲2", reg(x[k], a[k], m[k]), "甲3", reg(x, c, m))
J = pd.read_csv(OUT + "/B19_jia.csv"); print(J[(J.範圍 == "全部") & (J.持有 == 60)][["題", "平均", "差", "lo", "hi", "判"]].to_string())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def book(q, seed):
    rg = np.random.default_rng(seed); S = ds.index("2016-09-16"); day = {}
    for t, d, l2, l3 in zip(EV["代號"], EV["日期"], EV["②"], EV["③"]):
        if q == "①" or (q == "②" and l2 == "True") or (q == "③" and l3 == "True"): day.setdefault(ds.index(d) + 1, []).append(tk[t])
    lots, cash, eq = [], 1.0, [1.0]; lc = {}
    def price(j, t): 
        while not V[t, j]: t -= 1
        return C[t, j]
    for t in range(S + 1, Z + 1):
        cash += cash * TB[t - 1] / 36000 * (dt.date.fromisoformat(ds[t]) - dt.date.fromisoformat(ds[t - 1])).days; left = []
        for j, n, e in lots:
            if t > LV[j]: cash += n * price(j, t) * .9995
            elif V[t, j] and t - e >= 60: cash += n * O[t, j] * .9995
            else: left.append((j, n, e))
        lots = left; held = {j for j, _, _ in lots}; cand = [j for j in day.get(t, []) if j not in held and V[t, j]]
        if cand and len(lots) < 8:
            tot = cash + sum(n * (O[t, j] if V[t, j] else price(j, t)) for j, n, _ in lots)
            for i in rg.permutation(len(cand))[:8 - len(lots)]:
                pay = min(tot / 8, cash)
                if pay > 1e-9: cash -= pay; lots.append((cand[i], pay * .9995 / O[t, cand[i]], t))
        eq.append(cash + sum(n * price(j, t) for j, n, _ in lots))
    e = np.array(eq); yr = (dt.date.fromisoformat(ds[Z]) - dt.date.fromisoformat(ds[S])).days / 365.25; return e[-1] ** (1 / yr) - 1, min(e / np.maximum.accumulate(e) - 1)
if len(sys.argv) > 4:
    R = [book(sys.argv[4], s) for s in range(200)] if False else [book(sys.argv[4], s) for s in (0, 1, 199)]; print("組合", sys.argv[4], [tuple(round(float(v), 10) for v in r) for r in R])
