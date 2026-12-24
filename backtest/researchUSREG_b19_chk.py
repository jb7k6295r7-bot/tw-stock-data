"""獨立核對：從世界檔逐檔迴圈重算 ① 事件、從季營收原檔逐筆重算 ②。抽 60 檔（種子 919）。用法：<us commit> <世界檔夾> <輸出夾>"""
import sys, os, random, subprocess, csv, io, datetime as dt
import numpy as np, pandas as pd
C, W, OUT = sys.argv[1:4]; z = np.load(W + "/world.npz"); ds = [str(x)[:10] for x in z["cal"]]; tk = [str(x) for x in z["tick"]]; E = pd.read_csv(OUT + "/_events.csv", dtype=str, keep_default_na=False)
sp = {r["date"]: float(r["adjclose"]) for r in csv.DictReader(open(os.path.expanduser("~/usdata/0b381d96e8_to20261130/data/macro/yahoo_SP500TR.csv"))) if r["adjclose"]}; b = []; l = None
for d in ds: l = sp.get(d, l); b.append(l)
def g(f): return list(csv.DictReader(io.StringIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/fundamentals/{f}.csv"], capture_output=True, text=True, check=True).stdout)))
Q = {"500": g("quarterly_revenue"), "400": g("quarterly_revenue_sp400")}; M = {"500": g("cik_map"), "400": g("cik_map_sp400")}; D = dt.date.fromisoformat
def lab(t, ix, d):
    ck = {r["cik"] for r in M[ix] if r["ticker"] == t and r["cik"] and (r["seg_from"] or "0") <= d < (r["seg_to"] or "9")}
    if len(ck) != 1: return ""
    q = {D(r["period_end"]): float(r["value"]) for r in Q[ix] if r["ticker"] == t and r["cik"] in ck and r["first_filed"] < d}
    if not q or (D(d) - max(q)).days > 200: return ""
    s = [max(q)]
    for _ in range(5):
        p = [e for e in q if 75 <= (s[-1] - e).days <= 105]
        if not p: return ""
        s.append(p[0])
    y = []
    for e in s[:2]:
        p = [k for k in q if 350 <= (e - k).days <= 380]
        if not p or q[p[0]] <= 0: return ""
        y.append(q[e] / q[p[0]])
    return str(y[0] > y[1] + 1e-9)
random.seed(919); pick = random.sample(sorted(set(E["代號"])), 60); same = lsame = nl = ne = 0; badl = []
for t in pick:
    j = tk.index(t); v = z["valid"][:, j]; c = z["C"][:, j]; mem = z["m5"][:, j] | z["m4"][:, j]; pb = z["pb"][:, j]; full = []; l = float("nan")
    for i in range(len(ds)): l = c[i] if c[i] == c[i] else l; full.append(l)
    def X(i):
        if i < 60 or not (v[i] and mem[i]) or pb[max(0, i - 249):i + 1].any(): return None
        w = [c[k] for k in range(max(0, i - 250), i) if v[k] and c[k] == c[k]]; m = full[i - 59:i + 1]
        if len(w) < 200 or any(x != x for x in m) or full[i - 20] != full[i - 20]: return None
        return full[i] > sum(m) / 60 * (1 + 1e-9) and full[i] / full[i - 20] > b[i] / b[i - 20] + 1e-9 and full[i] >= max(w) * .85 * (1 - 1e-9)
    ev, last, p = [], -999, None
    for i in range(len(ds)):
        x = X(i)
        if x and p is not None and not p and "2016-01-04" <= ds[i] <= "2026-06-30" and i - last > 60: ev.append(ds[i]); last = i
        p = x
    r = E[E["代號"] == t]; ne += len(r); ok = ev == list(r["日期"]); same += ok
    if not ok: badl.append((t, sorted(set(ev) ^ set(r["日期"]))[:4]))
    for a in r.itertuples(): nl += 1; lsame += lab(t, a.指數, a.日期) == a[5]
print("檔", len(pick), "事件", ne, "事件全同的檔", same, "②標籤", nl, "相同", lsame); print(badl[:6])
