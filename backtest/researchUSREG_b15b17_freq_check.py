"""B15、B17 頻率表獨立核對：不用主程式函式。B17 另寫斷詞與餘弦抽 80 對、抽 4 個月重分五組；B15 抽 4 個月用純迴圈重算可排檔數與兩端組。"""
import csv, gzip, io, json, math, os, random, re, subprocess, sys, bisect, datetime as dt
import numpy as np
U = os.path.expanduser("~/us_work"); g = lambda c, p: subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{c}:{p}"], capture_output=True, check=True).stdout; rows = lambda c, p: list(csv.DictReader(io.StringIO(g(c, p).decode("utf-8-sig"))))
z = np.load(U + "/world_main_20261130/world.npz"); cal = [str(x)[:10] for x in z["cal"].astype("datetime64[D]")]; tk = [str(t) for t in z["tick"]]; m5, m4 = z["m5"], z["m4"]; rg = random.Random(11)
sim = [r for r in csv.DictReader(open(U + "/b17_sim.csv"))]; mt = {r["持有月"]: r for r in csv.DictReader(open(U + "/b17_freq/B17_monthly.csv", encoding="utf-8-sig"))}
cand = [r for r in sim if r["cos"] and r["file"][-13:-9] in ("2016", "2017")]; sm = rg.sample(cand, 80); txt = {}
for f in sorted({r["file"] for r in sm} | {r["prev_file"] for r in sm}):
    for l in gzip.decompress(g("c7f2b7236a", "data/item1a/" + f)).split(b"\n"):
        if l.strip(): o = json.loads(l); txt[o["accession"]] = o["text"]
def vec(t):
    d = {}
    for w in re.findall("[a-z]+", t.lower()): d[w] = d.get(w, 0) + 1
    return d
mx = 0
for r in sm: a, b = vec(txt[r["accession"]]), vec(txt[r["prev"]]); w = sorted(set(a) | set(b)); x, y = np.array([a.get(k, 0) for k in w], float), np.array([b.get(k, 0) for k in w], float); mx = max(mx, abs(x @ y / np.sqrt((x @ x) * (y @ y)) - float(r["cos"])))
print("B17 抽 80 對 餘弦最大差 %.2e" % mx)
CH = rows("c7f2b7236a", "data/item1a/ticker_chain.csv"); fst = [i for i in range(1, len(cal)) if cal[i][:7] != cal[i - 1][:7]]
def avail(s): i = bisect.bisect_right(cal, s[:10]); return i + (s[11:19] > "16:00:00")
for e in rg.sample([e for e in fst if "2017-01" <= cal[e][:7] <= "2026-08"], 4):
    d = e - 1; L = []; D = dt.date.fromisoformat(cal[d]); yb = str(D.replace(year=D.year - 1, day=min(D.day, 28 if D.month == 2 else D.day)))
    for j in np.flatnonzero(m5[d]):
        c = [r["chain"] for r in CH if r["ticker"] == tk[j] and r["date_from"] <= cal[d] and (not r["date_to"] or cal[d] < r["date_to"])]
        f = [(avail(r["accepted_et"]), r["accepted_et"], r) for r in sim if c and r["chain"] == c[0]]; f = [x for x in f if x[0] <= d]
        if not f: continue
        a, _, r = max(f, key=lambda x: (x[0], x[1]))
        if cal[a] < yb or not r["cos"] or not 300 <= (dt.date.fromisoformat(r["period_end"]) - dt.date.fromisoformat(r["prev_end"])).days <= 430: continue
        L.append((1 - float(r["cos"]), tk[j]))
    L.sort(); n = len(L); top = [x for k, x in enumerate(L) if k * 5 // n == 4]; m = mt[cal[e][:7]]; print("B17", cal[e][:7], "可排", n, m["可排"], "最多組", len(top), m["最多組"], "下限 %.5f %s" % (top[0][0], m["最多組下限"]))
Fd = "data/fundamentals/"; Q = rows("3d1cad8705", Fd + "shares_outstanding.csv"); BD = {tuple(r[k] for k in ("ticker", "cik", "as_of_date", "share_class", "accn")) for r in rows("3d1cad8705", Fd + "shares_outstanding_flags.csv")}; SP = [r for r in rows("3d1cad8705", Fd + "share_splits.csv") if r["kind"] in ("split", "split_mixed", "inferred")]; mp = {5: rows("3d1cad8705", Fd + "cik_map.csv"), 4: rows("3d1cad8705", Fd + "cik_map_sp400.csv")}; ot = {}
for r in Q:
    if tuple(r[k] for k in ("ticker", "cik", "as_of_date", "share_class", "accn")) in BD or r["share_class"] == "SubsidiariesMember": continue
    ot.setdefault((r["ticker"], r["cik"]), []).append(r)
mt = {r["持有月"]: r for r in csv.DictReader(open(U + "/b15_freq/B15_monthly.csv", encoding="utf-8-sig"))}
for e in rg.sample([e for e in fst if "2017-01" <= cal[e][:7] <= "2026-08"], 4):
    d = e - 1; V = []
    for j in np.flatnonzero(m5[d] | m4[d]):
        c = [r["cik"] for r in mp[5 if m5[d, j] else 4] if r["ticker"] == tk[j] and (r["seg_from"] or "0") <= cal[d] < (r["seg_to"] or "9") and r["cik"]]
        if not c: continue
        P = {}
        for r in ot.get((tk[j], c[0]), []):
            if r["filed"] >= cal[d]: continue
            k = (r["as_of_date"], r["share_class"]); P[k] = min(P.get(k, ("9", "", 0)), (r["filed"], r["accn"], float(r["shares"])))
        S = {}                                          # 同日各類股：以最早申報的那一份為準
        for (a, cl), (fd, ac, sh) in P.items(): S.setdefault(a, {}).setdefault((fd, ac), {})[cl] = sh
        S = {a: min(x.items())[1] for a, x in S.items()}
        if not S: continue
        a = max(S); A = dt.date.fromisoformat(a); w = [b for b in S if 320 <= (A - dt.date.fromisoformat(b)).days <= 410]
        if (dt.date.fromisoformat(cal[d]) - A).days > 200 or not w: continue
        b = min(w, key=lambda b: (abs((A - dt.date.fromisoformat(b)).days - 365), P[[k for k in P if k[0] == b][0]][0]))
        if set(S[a]) != set(S[b]): continue
        def tot(q):
            f = 1.0
            for r in SP:
                if r["ticker"] == tk[j] and r["cik"] == c[0] and q < r["adjust_before"]: f *= float(r["share_factor"])
            return f * sum(S[q].values())
        V.append((math.log(tot(a) / tot(b)), tk[j]))
    V.sort(); n = len(V); lo = [x[0] for k, x in enumerate(V) if k * 10 // n == 0]; hi = sorted(x[0] for k, x in enumerate(V) if k * 10 // n == 9); m = mt[cal[e][:7]]; print("B15", cal[e][:7], "可排", n, m["可排"], "買回組平均 %.5f %s" % (sum(lo) / len(lo), m["買回組平均NS"]), "增發組中位 %.5f %s" % (float(np.median(hi)), m["增發組中位NS"]))
