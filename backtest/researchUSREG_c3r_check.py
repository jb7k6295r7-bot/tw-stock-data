"""C3r 獨立核對：用主程式留下的每月持股名單，價格改讀原始檔（934bea5843），自己記帳。"""
import csv, io, os, subprocess, sys, tarfile, numpy as np
C, D = sys.argv[1:3]; G = ["git", "-C", os.path.expanduser("~/us-stock-data")]; H = [(r[0], r[1].split(",")) for r in csv.reader(open(D + "/_holds_c3r.csv")) if len(r) > 1 and r[0]]
tf = tarfile.open(fileobj=io.BytesIO(subprocess.run(G + ["archive", C, "data/prices_yahoo", "data/prices", "data/membership/coverage.csv"], capture_output=True, check=True).stdout)); cov = {r["ticker"]: r["file"] for r in csv.DictReader(io.TextIOWrapper(tf.extractfile("data/membership/coverage.csv"), encoding="utf-8-sig"))}
P = {}
for t in {t for _, h in H for t in h}:
    P[t] = {}
    for r in csv.DictReader(io.TextIOWrapper(tf.extractfile(cov[t]), encoding="utf-8-sig")):
        r = {k.lower(): v for k, v in r.items()}
        if r["date"] >= "2019-02-01" and r["adjclose"]: P[t][r["date"]] = (float(r["open"]) * float(r["adjclose"]) / float(r["close"]), float(r["adjclose"]))
cal = sorted(r["date"] for r in csv.DictReader(io.StringIO(subprocess.run(G + ["show", f"{C}:data/macro/yahoo_SPY.csv"], capture_output=True, check=True).stdout.decode()))); cal = [d for d in cal if "2019-02-28" <= d <= "2026-08-31"]; reb = dict(H); BO = {r[0]: r[1].split(",") for r in csv.reader(open(D + "/_buyorder_c3r.csv")) if len(r) > 1 and r[0]}
cash, pos, v, last = 1.0, {}, [1.0], {}
for d in cal[1:]:
    for t in list(pos):
        if d not in P[t] and max(P[t]) < d: cash += pos[t][0] * last[t] - pos[t][1] * .0005; del pos[t]
    if d in reb:
        for t in [t for t in pos if t not in reb[d]]: n, a = pos.pop(t); cash += n * P[t][d][0] - a * .0005
        for t in sorted(reb[d], key=BO[d].index if all(x in BO[d] or x in pos for x in reb[d]) and all(x in BO[d] for x in reb[d]) else (lambda x: BO[d].index(x) if x in BO[d] else -1)):
            if t not in pos: a = min(v[-1] / 8, cash); cash -= a; pos[t] = (a / P[t][d][0], a)
    for t in pos: last[t] = P[t].get(d, (0, last.get(t)))[1]
    v.append(cash + sum(n * last[t] for t, (n, a) in pos.items()))
v = np.array(v); z = np.load(D + "/_eq.npz"); e = z["eq1"][int(z["a"]):int(z["t1"]) + 1]; print("獨立", len(v), "年化 %.4f 回落 %.4f" % (v[-1] ** (252 / (len(v) - 1)) - 1, (v / np.maximum.accumulate(v) - 1).min()), "｜主程式 年化 %.4f" % (e[-1] ** (252 / (len(e) - 1)) - 1), "逐日最大相對差 %.5f" % np.abs(v / e - 1).max())
q = v / e; dq = q[1:] / q[:-1] - 1; big = np.flatnonzero(np.abs(dq) > 2e-4); print("單日相對分岔 >0.02% 的天", len(big))
sys.path.insert(0, os.path.expanduser("~/tw-p17"))
from backtest import researchUSC as K
R = K.rworld(); W = R["Wd"]; ix = {t: j for j, t in enumerate(W["tick"])}; wc = [str(x)[:10] for x in R["cal"]]; wi = {d: i for i, d in enumerate(wc)}; hs = [d for d, _ in H]
for i in big[:8]:
    d, p = cal[i + 1], cal[i]; cur = [h for dd, h in H if dd <= d][-1]; o = []
    for t in cur:
        a, b = P[t].get(d), P[t].get(p); j = ix[t]
        if a and b: x, y = a[1] / b[1] - 1, W["CF"][wi[d], j] / W["CF"][wi[p], j] - 1; oo = W["O"][wi[d], j] / W["CF"][wi[d], j] / (a[0] / a[1]) - 1
        else: x, y, oo = None, None, None
        if a is None or b is None or abs(x - y) > 5e-4 or (d in reb and abs(oo) > 5e-4): o.append((str(t), x and round(x, 4), y and round(float(y), 4), oo and round(float(oo), 4), "斷點" if W["pb"][wi[d], j] else ""))
    print(d, "換股日" if d in reb else "", round(dq[i], 5), o)
