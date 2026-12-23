# -*- coding: utf-8 -*-
"""獨立核對（另寫，不呼叫頻率表程式）：B16 逐週狀態、C3r 名單抽查。用法：python <本檔> <commit> <頻率表輸出夾>"""
import csv, io, math, os, subprocess, sys, datetime as dt, statistics as st, random
import numpy as np
C, OUT = sys.argv[1:3]; US = os.path.expanduser("~/us-stock-data")
def rows(p): return list(csv.DictReader(io.StringIO(subprocess.run(["git", "-C", US, "show", f"{C}:{p}"], capture_output=True, check=True).stdout.decode("utf-8-sig"))))
S = {k: {r["date"]: float(r["value"]) for r in rows(f"data/macro/fred_{k}.csv") if r["value"] not in ("", ".")} for k in ("VIXCLS", "VXVCLS", "BAA10Y")}
cal = sorted(r["date"] for r in rows("data/macro/yahoo_SPY.csv")); byw = {}
for i, d in enumerate(cal): byw[dt.date.fromisoformat(d).isocalendar()[:2]] = i           # 同一 ISO 週最後一筆
dec = sorted(byw.values()); H = [];
def last_baa(i):
    j = i - 1
    while cal[j] not in S["BAA10Y"]: j -= 1
    return S["BAA10Y"][cal[j]]
for i in dec:
    if i < 1 or cal[i] < "1989-01-01" or i + 1 >= len(cal): continue
    H.append((cal[i], cal[i + 1], last_baa(i)))
mine = {}
for n, (d, x, b) in enumerate(H):
    if n >= 25 and d in S["VXVCLS"]: mine[d] = (S["VIXCLS"][d] < S["VXVCLS"][d], b <= sum(h[2] for h in H[n - 25:n + 1]) / 26 + 1e-9)
f = list(csv.DictReader(open(f"{OUT}/B16_weekly.csv", encoding="utf-8-sig"))); badn = sum((r["平靜甲"] == "True", r["平靜乙"] == "True") != mine[r["判斷日"]] for r in f); print("B16 週數", len(f), "不符", badn)
# C3r：抽 6 個月，用正規方程式逐檔算
ff = {r["month"]: [float(r[k]) / 100 for k in ("mkt_rf", "smb", "hml", "rf")] for r in rows("data/macro/french_ff3_monthly.csv")}
names = [n for n in subprocess.run(["git", "-C", US, "ls-tree", "--name-only", C, "data/panel/"], capture_output=True, text=True).stdout.split() if n.endswith(".csv")]
import tarfile; tf = tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "-C", US, "archive", C, "data/panel"], capture_output=True, check=True).stdout))
nd = {}; lastday = {d[:7]: d for d in cal}
for d in cal: nd[d[:7]] = nd.get(d[:7], 0) + 1
cs = set(cal); P = {}; RA = tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "-C", US, "archive", C, "data/prices_yahoo", "data/prices"], capture_output=True, check=True).stdout)); RN = set(RA.getnames())
for n in names:
    g = {}; idx = {}; src0 = f0 = None; have = set()
    for r in csv.DictReader(io.TextIOWrapper(tf.extractfile(n), encoding="utf-8-sig")):
        if "ret" not in r or r["date"] not in cs: continue
        m = r["date"][:7]; src0 = src0 or r["src"]; f0 = f0 or r["date"]
        if r["date"] == lastday[m]: idx[m] = r["in_index"] in ("1", "1.0")
        if r["ret"] != "": have.add(r["date"]); a = g.setdefault(m, [0, 1.0]); a[0] += 1; a[1] *= 1 + float(r["ret"])
    k_, b_ = (src0 or "x").split(":") if ":" in (src0 or "") else ("x", ""); fn = f"data/prices_yahoo/{b_}.csv" if k_ == "yahoo" else f"data/prices/{b_}.csv"
    if fn in RN:
        prev = None
        for r in csv.DictReader(io.TextIOWrapper(RA.extractfile(fn), encoding="utf-8-sig")):
            v = r.get("adjclose") or r.get("adjClose"); v = float(v) if v else None
            if prev and v and r["date"] <= f0 and r["date"] not in have and r["date"] in cs: a = g.setdefault(r["date"][:7], [0, 1.0]); a[0] += 1; a[1] *= v / prev
            prev = v or prev
    P[os.path.basename(n)[:-4]] = ({m: v[1] - 1 for m, v in g.items() if v[0] == nd[m]}, idx)
def shift(m, k): y, q = int(m[:4]), int(m[5:]) - 1 + k; y += q // 12; return f"{y}-{q % 12 + 1:02d}"
T = {r["月底"]: r for r in csv.DictReader(open(f"{OUT}/C3r_monthly.csv", encoding="utf-8-sig"))}
for t in random.Random(3).sample(sorted(T), 6):
    win = [shift(t, -2 - 35 + i) for i in range(36)]; X = np.array([[1] + ff[m][:3] for m in win]); G = np.linalg.solve(X.T @ X, X.T); sc = {}; mo = {}
    for k, (g, idx) in P.items():
        if not idx.get(t): continue
        w = [shift(t, -i) for i in range(1, 12)]
        if all(m in g for m in w): mo[k] = math.prod(1 + g[m] for m in w) - 1
        if all(m in g for m in win):
            y = np.array([g[m] - ff[m][3] for m in win]); e = (y - X @ (G @ y))[-11:]; sc[k] = e.sum() / st.stdev(e.tolist())
    top = lambda q: set(sorted(q, key=lambda k: (-q[k], k))[:math.ceil(len(q) * .1)]); a, b = top(sc), top(mo)
    print(t, "可排", len(sc), T[t]["C3r可排"], "C3s可排", len(mo), T[t]["C3s可排"], "前10%重疊", round(len(a & b) / len(a), 3), T[t]["前10%重疊"])
# 原始價格檔起始日（能不能補足 36 個月）
sh = ["PLTR", "COIN", "DASH", "CRH", "WSM", "TPL", "CIEN", "DELL", "VRT", "SNDK"]
for k in sh:
    q = subprocess.run(["git", "-C", US, "show", f"{C}:data/prices_yahoo/{k}.csv"], capture_output=True, text=True).stdout.split("\n"); print(k, q[1][:10] if len(q) > 1 else "無", end="｜")
