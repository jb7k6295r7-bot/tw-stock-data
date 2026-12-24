"""獨立核對：不讀主程式面板，逐檔直接從 CSV 用純 pandas／迴圈重算事件與持有。抽 60 檔（種子 1225）。"""
import sys, os, bisect, glob, random
import pandas as pd, numpy as np
from multiprocessing import Pool
S, OUT = sys.argv[1:3]; D = S + "/data/"; END = "2026-12-23"
cal = [d for d in pd.read_csv(D + "meta/calendar_twse.csv", dtype=str).iloc[:, 0] if d <= END]; ci = {d: i for i, d in enumerate(cal)}
tri = pd.read_csv(D + "history/market_tri.csv", dtype={0: str}); tri = dict(zip(tri.iloc[:, 0], tri.iloc[:, 1].astype(float)))
E = pd.read_csv(OUT + "/events_first_half.csv.gz", dtype=str); O = pd.read_csv(OUT + "/events_original.csv.gz", dtype=str)
def day(y, m, d): return bisect.bisect_left(cal, f"{y}-{m:02d}-{d:02d}")
def one(s):
    x = pd.read_csv(D + f"stocks/{s}.csv", dtype=str); x = x[(x.valid_bar == "1") & x.market.isin(["twse", "tpex"]) & x.date.isin(ci)].copy(); x["c"] = x.close.astype(float); x = x[x.c > 0].sort_values("date"); dates = list(x.date); raw = list(x.c); amt = [float(a) for a in x.amount]
    ev = []; p = D + f"adj/{s}.csv"
    if os.path.exists(p): a = pd.read_csv(p); ev = [(d, float(f)) for d, f in zip(a.date.astype(str), a.factor) if f == f]
    adj = [c * float(np.prod([f for d, f in ev if d > dt] or [1.])) for dt, c in zip(dates, raw)]
    bad = set()
    for k in range(1, len(dates)):
        g = ci[dates[k]] - ci[dates[k - 1]] - 1; r = raw[k] / raw[k - 1]; hit = [f for d, f in ev if dates[k - 1] < d <= dates[k]]
        if g >= 5 or ((r <= .55 or r >= 1.8) and not hit): bad.add(ci[dates[k]])
        for f in hit:
            if f > 0 and not .895 <= raw[k] / (raw[k - 1] * f) <= 1.105: bad.add(ci[dates[k]])
    P = {ci[d]: v for d, v in zip(dates, adj)}; AM = {ci[d]: v for d, v in zip(dates, amt)}; full = []; l = np.nan
    for t in range(len(cal)): l = P.get(t, l); full.append(l)
    uni = {}
    for y in range(2017, 2027):
        t0 = day(y, 1, 1); am = [AM[t] for t in range(t0 - 60, t0) if t in AM]; uni[y] = sum(t in P for t in range(t0 - 250, t0)) >= 200 and len(am) and sum(am) / len(am) >= 1e7
    rv = {}
    for m in ("twse", "tpex"):
        for f in RV[m]:
            v = f.get(s)
            if v: rv[v[0]] = v[1]
    for r in DL.get(s, []): rv.setdefault(r[0], r[1])
    def shift(m, k): y, q = int(m[:4]), int(m[5:]) - k; n = y * 12 + q - 1; return f"{n // 12}-{n % 12 + 1:02d}"
    sigdays = {}
    for m in {f"{y}-{q:02d}" for y in range(2016, 2027) for q in range(1, 13)}:
        if m > "2026-11": continue
        n = shift(m, -1); sigdays[day(int(n[:4]), int(n[5:]), 16 if m >= "2026-01" else 11)] = m
    def judge(t):
        if t not in P or not uni.get(int(cal[t][:4])) or any(b in bad for b in range(t - 250, t + 1)): return None
        w = [P[k] for k in range(t - 250, t) if k in P]
        if len(w) < 200: return None
        z = [v for v in full[t - 59:t + 1] if v == v]; up = full[t] > sum(z) / len(z) * (1 + 1e-9); st = full[t] / full[t - 20] > tri[cal[t]] / tri[cal[t - 20]] + 1e-9
        return up, st, full[t] < min(w) * 1.4 * (1 - 1e-9), full[t] >= max(w) * .85 * (1 - 1e-9)
    J = {t: judge(t) for t in range(day(2017, 1, 1) - 1, day(2026, 7, 1))}; e = {cal[t] for t in range(day(2017, 1, 1), day(2026, 7, 1)) if J[t] and J[t - 1] and all(J[t][:3]) and not all(J[t - 1][:3])}; o = set()
    for t, m in sigdays.items():
        if t in J and J[t] and J[t][0] and J[t][1] and J[t][3]:
            v = [rv.get(shift(m, k)) for k in range(24)]
            if None not in v and v[0] >= max(v): o.add(cal[t])
    return s, len(e), e == set(E[E["代號"] == s]["訊號日"]), len(o), o == {d for d in O[O["代號"] == s]["訊號日"]}
def rf(f): m = os.path.basename(f)[:7]; d = pd.read_csv(f, dtype=str, usecols=["stock_id", "當月營收"]); v = pd.to_numeric(d["當月營收"], errors="coerce"); return {a: (m, b) for a, b in zip(d.stock_id, v) if b == b}
RV = {m: [rf(f) for f in sorted(glob.glob(D + f"mops/revenue_hist/*_{m}.csv"))] for m in ("twse", "tpex")}; DL = {}
for r in pd.read_csv(D + "meta/revenue_delisted/revenue_delisted.csv", dtype=str).itertuples(): DL.setdefault(r.stock_id, []).append((r.period, float(r.revenue_k)))
if __name__ == "__main__":
    pool = sorted(set(E["代號"])); random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 1225); pick = random.sample(pool, 140) + random.sample(sorted(set(DL) & set(pool)), 10)
    with Pool(3) as p: R = p.map(one, pick, chunksize=2)
    print("檔", len(R), "事件", sum(r[1] for r in R), "事件逐日全同的檔", sum(r[2] for r in R), "原策略訊號", sum(r[3] for r in R), "全同的檔", sum(r[4] for r in R)); print([r for r in R if not (r[2] and r[4])][:8])
