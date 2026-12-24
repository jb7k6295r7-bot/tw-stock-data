"""獨立核對 ③：純迴圈、只讀世界檔與原始 csv，重算全部公司的財報反應、比較池、門檻，再對每一筆事件的 ③ 標籤。用法：<us commit> <世界檔夾> <輸出夾> <item202.csv>"""
import sys, os, subprocess, csv, io, datetime as dt, bisect
import numpy as np
C, W, OUT, K8 = sys.argv[1:5]; z = np.load(W + "/world.npz"); ds = [str(x)[:10] for x in z["cal"]]; D = dt.date.fromisoformat; dd = [D(x) for x in ds]; tk = [str(x) for x in z["tick"]]; ix = {t: j for j, t in enumerate(tk)}; V, CL, PB, M5, M4 = (z[k] for k in ("valid", "C", "pb", "m5", "m4")); ROOT = os.path.expanduser("~/usdata/0b381d96e8_to20261130/data/")
sp = {r["date"]: float(r["adjclose"]) for r in csv.DictReader(open(ROOT + "macro/yahoo_SP500TR.csv")) if r["adjclose"]}; b = []; l = None
for d in ds: l = sp.get(d, l); b.append(l)
def g(f): return list(csv.DictReader(io.StringIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/fundamentals/{f}.csv"], capture_output=True, text=True, check=True).stdout)))
SEC = {}
for r in csv.DictReader(open(ROOT + "sectors/sector_pit.csv")): SEC.setdefault(r["ticker"], []).append((r["valid_from"], r["valid_to"], r["gics_sub_industry"].lower()))
def fin(t, d):
    if t in ("BK", "STT", "NTRS"): return True
    for a, e, s in SEC.get(t, []):
        if a <= d and (not e or d < e): return ("bank" in s or "thrift" in s or "consumer finance" in s or "mortgage finance" in s or "insurance" in s) and "broker" not in s and "asset management" not in s
    return False
ends, F8 = {}, {}
for w, f in (("sp500", "quarterly_revenue"), ("sp400", "quarterly_revenue_sp400")):
    for r in g(f): ends.setdefault((w, r["ticker"], r["cik"]), set()).add(D(r["period_end"]))
for r in csv.DictReader(open(K8)):
    if r["form"] == "8-K":
        for w in r["lists"].split(";"): F8.setdefault((w, r["ticker"]), []).append((r["accepted_at"], r["cik"], r["is_pred"]))
def react(w, t, ck):
    rows = sorted(a for a, c, p in F8.get((w, t), []) if c == ck or p == "1"); E = sorted(ends.get((w, t, ck), [])); done = set(); out = []; prev = None; grp = 0
    if E:
        e2 = list(E)
        for a, c in zip(E, E[1:]):
            x = a + dt.timedelta(91)
            while (c - x).days > 45: e2.append(x); x += dt.timedelta(91)
        e2 += [E[0] - dt.timedelta(91 * i) for i in range(1, 13)] + [E[-1] + dt.timedelta(91 * i) for i in range(1, 45)]; e2.sort()
    for a in rows:
        d = D(a[:10])
        if E: q = max((x for x in e2 if x < d), default=None)
        else:
            if prev is None or (d - prev).days > 45: grp += 1; prev = d
            q = grp
        if q in done: continue
        done.add(q); late = int(a[11:13]) >= 16; p = bisect.bisect_right(dd, d) if late else bisect.bisect_left(dd, d)
        if p < 1 or p > len(dd) - 2: continue
        j = ix.get(t)
        x = None if j is None or not (V[p - 1, j] and V[p + 1, j]) or PB[p, j] or PB[p + 1, j] else float(CL[p + 1, j] / CL[p - 1, j] - b[p + 1] / b[p - 1])
        out.append((p, x))
    return out
MP = {"sp500": g("cik_map"), "sp400": g("cik_map_sp400")}; pool = set(); RX = {}
for w in ("sp500", "sp400"):
    for r in MP[w]:
        t = r["ticker"]
        if not r["cik"] or t not in ix: continue
        k = (w, t, r["cik"]); RX.setdefault(k, react(*k)); j = ix[t]
        for p, x in RX[k]:
            if x is not None and (r["seg_from"] or "0") <= ds[p] < (r["seg_to"] or "9") and (M5[p, j] if w == "sp500" else M4[p, j] and not M5[p, j]) and not fin(t, ds[p]): pool.add((p + 1, round(x, 12)))
pool = sorted(pool); TH = {}
def thr(i):
    if i not in TH: TH[i] = float(np.percentile([x for p, x in pool if p <= i and (dd[i] - dd[p]).days < 365], 80))
    return TH[i]
n = same = 0; bad = []
for r in csv.DictReader(open(OUT + "/_events.csv")):
    w = "sp" + r["指數"]; i = ds.index(r["日期"]); c = [m["cik"] for m in MP[w] if m["ticker"] == r["代號"] and m["cik"] and (m["seg_from"] or "0") <= r["日期"] < (m["seg_to"] or "9")]; q = [v for v in (RX[(w, r["代號"], c[0])] if c else []) if v[0] <= i]
    L = "" if not q or (dd[i] - dd[q[-1][0]]).days > 120 or i < q[-1][0] + 2 or q[-1][1] is None else str(q[-1][1] >= thr(i) - 1e-10); n += 1; same += L == r["③"]
    if L != r["③"]: bad.append((r["日期"], r["代號"], L, r["③"], r["③狀態"]))
print("比較池", len(pool), "事件", n, "③ 標籤相同", same); print(bad[:6])
