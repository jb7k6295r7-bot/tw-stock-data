"""B18 獨立核對：純 Python、股數記帳，不用主程式函式；隨機月份用另一組亂數。"""
import csv, io, os, subprocess, sys, random, bisect, datetime as dt
C = sys.argv[1]; rows = lambda p: list(csv.DictReader(io.StringIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/macro/{p}.csv"], capture_output=True, check=True).stdout.decode("utf-8-sig"))))
P = {k: {r["date"]: tuple(float(r[c]) for c in ("open", "close", "adjclose")) for r in rows("yahoo_" + k)} for k in ("SPY", "SSO", "SP500TR", "GSPC")}; tb = [(r["date"], float(r["value"])) for r in rows("fred_DTB3") if r["value"] not in ("", ".")]; tk = [x[0] for x in tb]
cal = [d for d in sorted(P["SP500TR"]) if "1990-10-31" <= d <= "2026-10-30"]; one, two = {cal[0]: (1.0, 1.0)}, {cal[0]: (1.0, 1.0)}      # 每日（開, 收）指數
for a, d in zip(cal, cal[1:]):
    T0, T1 = P["SP500TR"][a][2], P["SP500TR"][d][2]; g = P["GSPC"][d]; go = T1 * g[0] / g[1] / T0
    adj = lambda k: (P[k][d][0] * P[k][d][2] / P[k][d][1] / P[k][a][2], P[k][d][2] / P[k][a][2])
    x = adj("SPY") if d > "1993-01-29" else (go, T1 / T0); rate = tb[bisect.bisect_right(tk, a) - 1][1]
    y = adj("SSO") if d > "2006-06-30" else (1 + 2 * (go - 1), 1 + 2 * (T1 / T0 - 1) - (rate / 100 + .0025 + .0089) / 252)
    one[d] = (one[a][1] * x[0], one[a][1] * x[1]); two[d] = (two[a][1] * y[0], two[a][1] * y[1])
Y = (dt.date.fromisoformat(cal[-1]) - dt.date.fromisoformat(cal[0])).days / 365.25
def perf(v):
    pk = v[0]; m = 0
    for z in v: pk = max(pk, z); m = min(m, z / pk - 1)
    a = (v[-1] / v[0]) ** (1 / Y) - 1; return a, m, -a / m
def run(on2, c=.0005):
    n, k, v = 1 - c, one, [1.0, 1 - c]
    for a, d in zip(cal, cal[1:]):
        if d[:7] != a[:7]:
            w = two if on2(d) else one
            if w is not k: n = n * k[d][0] * (1 - c) ** 2 / w[d][0]; k = w
        v.append(n * k[d][1])
    return perf(v)
main = run(lambda d: int(d[5:7]) in (11, 12, 1, 2, 3, 4)); print("主", [round(x, 4) for x in main], "基準", [round(x, 4) for x in perf([P["SP500TR"][d][2] for d in cal])])
rg = random.Random(77); hit = 0
for _ in range(200):
    S = {y: set(rg.sample([11, 12] + list(range(1, 11)), 6)) for y in range(1990, 2026)}; hit += run(lambda d: int(d[5:7]) in S[int(d[:4]) - (int(d[5:7]) < 11)])[2] < main[2]
print("另一組亂數比值百分位", hit / 2)
