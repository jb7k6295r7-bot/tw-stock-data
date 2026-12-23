"""B16 獨立核對：不用主程式任何函式。逐日用股數記帳；訊號從原始資料重算；抽 200 次假訊號另寫一種排法（不同亂數），看百分位是否同一側。"""
import csv, io, os, subprocess, sys, random, datetime as dt
C = sys.argv[1]; rows = lambda p: list(csv.DictReader(io.StringIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/macro/{p}.csv"], capture_output=True, check=True).stdout.decode("utf-8-sig"))))
S = {k: {r["date"]: float(r["value"]) for r in rows("fred_" + k) if r["value"] not in ("", ".")} for k in ("VIXCLS", "VXVCLS", "BAA10Y")}
P = {k: {r["date"]: (float(r["open"]) * float(r["adjclose"]) / float(r["close"]), float(r["adjclose"])) for r in rows("yahoo_" + k)} for k in ("SPY", "SSO", "SP500TR")}
cal = sorted(P["SPY"]); wk = {}
for i, d in enumerate(cal): wk[dt.date.fromisoformat(d).isocalendar()[:2]] = i
H, st = [], {}
for i in sorted(wk.values()):
    if cal[i] < "2006-01-01" or i + 1 >= len(cal): continue
    j = i - 1
    while cal[j] not in S["BAA10Y"]: j -= 1
    H.append(S["BAA10Y"][cal[j]])
    if len(H) >= 26 and cal[i] in S["VXVCLS"]: x = S["VIXCLS"][cal[i]] < S["VXVCLS"][cal[i]]; y = H[-1] <= sum(H[-26:]) / 26 + 1e-9; st[cal[i + 1]] = (x, y, x and y)
D = [d for d in cal if "2007-12-31" <= d <= "2026-11-30"]; Y = (dt.date(2026, 11, 30) - dt.date(2007, 12, 31)).days / 365.25
def perf(v):
    pk = v[0]; m = 0
    for z in v: pk = max(pk, z); m = min(m, z / pk - 1)
    a = (v[-1] / v[0]) ** (1 / Y) - 1; return a, m, -a / m
def run(sig, c=.0005):                    # sig：{執行日: 真假}
    k = "SSO" if sig[D[0]] else "SPY"; n = (1 - c) / P[k][D[0]][1]; v = [1.0, 1 - c]
    for d in D[1:]:
        w = k if d not in sig else ("SSO" if sig[d] else "SPY")
        if w != k: cash = n * P[k][d][0] * (1 - c); n = cash * (1 - c) / P[w][d][0]; k = w
        v.append(n * P[k][d][1])
    return perf(v)
ex = [d for d in sorted(st) if D[0] <= d <= D[-1]]; print("週數", len(ex), "基準", [round(z, 4) for z in perf([P["SP500TR"][d][1] for d in D])])
rg = random.Random(77)
for g, q in enumerate(("格一", "格二", "格三")):
    s = [st[d][g] for d in ex]; r = run(dict(zip(ex, s))); L, prev = [], False
    for z in s:
        if z and not prev: L.append(1)
        elif z: L[-1] += 1
        prev = z
    hit = 0
    for _ in range(200):
        rg.shuffle(L); fr = len(s) - sum(L) - len(L) + 1; gp = [0] * (len(L) + 1); cut = sorted(rg.randint(0, fr) for _ in L); f = [False] * len(s); p = 0; last = 0
        for i, l in enumerate(L):
            p += cut[i] - last + (i > 0); last = cut[i]
            for t in range(p, p + l): f[t] = True
            p += l
        hit += run(dict(zip(ex, f)))[2] < r[2]
    print(q, [round(z, 4) for z in r], "另一組亂數百分位", hit / 2)
