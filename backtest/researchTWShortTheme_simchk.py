"""獨立核對持有模擬：狀態機逐日走，價格與訊號直接讀 CSV／事件檔；和主程式 V 表逐段比。抽 80 檔。"""
import sys, os, random, bisect; S, OUT = sys.argv[1:3]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "researchTWShortTheme_chk.py")).read().split("def one(s):")[0]; exec(src); src2 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "researchTWShortTheme_chk.py")).read(); exec("def rf(f):" + src2.split("def rf(f):")[1].split("if __name__")[0])
V = pd.read_csv(OUT + "/sim_spells.csv.gz", dtype={"代號": str, "訊號日": str}); T = len(cal)
def days(late=True):
    o = {}
    for y in range(2014, 2027):
        for m in range(1, 13):
            p = f"{y}-{m:02d}"; y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
            if p <= "2026-11": o[day(y2, m2, 16 if p >= "2026-01" else 11)] = p
    return o
AD = days()
def run(s):
    x = pd.read_csv(D + f"stocks/{s}.csv", dtype=str); x = x[(x.valid_bar == "1") & x.market.isin(["twse", "tpex"]) & x.date.isin(ci)].copy(); x["c"] = x.close.astype(float); x = x[x.c > 0].sort_values("date"); p = D + f"adj/{s}.csv"; ev = []
    if os.path.exists(p): a = pd.read_csv(p); ev = [(d, float(f)) for d, f in zip(a.date.astype(str), a.factor) if f == f]
    PX = {ci[d]: c * float(np.prod([f for q, f in ev if q > d] or [1.])) for d, c in zip(x.date, x.c)}; last = max(PX); full = {}; l = None
    for t in range(T): l = PX.get(t, l); full[t] = l
    rv = {}
    for m in ("twse", "tpex"):
        for f in RV[m]:
            v = f.get(s)
            if v: rv[v[0]] = v[1]
    for r in DL.get(s, []): rv.setdefault(r[0], r[1])
    def sh(m, k): n = int(m[:4]) * 12 + int(m[5:]) - 1 - k; return f"{n // 12}-{n % 12 + 1:02d}"
    def yoy(m):
        a, b = [rv.get(sh(m, k)) for k in range(3)], [rv.get(sh(m, 12 + k)) for k in range(3)]
        return None if None in a or None in b or sum(b) <= 0 else sum(a) / sum(b) - 1
    fst = {ci[d] for d in E[E["代號"] == s]["訊號日"]}; org = {ci[d] for d in O_ALL.get(s, [])}; out = []; st = None; free = -1; pend = None
    for t in range(T):
        if st is None:
            if pend is None and t in fst and t > free: pend = t; continue
            if pend is None or t not in PX: continue
            known = [q for q in AD if q <= pend]; g = yoy(AD[max(known)]); st = dict(sig=pend, e=t, due=t + 120, pk=full[t], mx=g if g is not None else -9e9, pos=g is not None and g > 0, half=False, add=-1); pend = None
        z = st; z["pk"] = max(z["pk"], full[t]); why = None
        if t >= last and last < T - 1: why = "停止交易"
        elif t >= z["due"]: why = "到期"
        elif t in AD and (g := yoy(AD[t])) is not None:
            z["mx"] = max(z["mx"], g)
            if (z["mx"] >= .2 and g < z["mx"] / 2) or (z["pos"] and g < 0): why = "營收轉弱"
            z["pos"] |= g > 0
        if why: x_ = t + 1 if why == "營收轉弱" else t; out.append((cal[z["sig"]], z["e"], x_, why, z["half"], z["add"])); free = x_; st = None; continue
        if t in org: z["due"] = t + 121; z["add"] = t if z["add"] < 0 else z["add"]
        if t > z["e"] and full[t] <= z["pk"] * .85 * (1 + 1e-9): z["half"] = True
    if st: out.append((cal[st["sig"]], st["e"], T - 1, "窗尾未到期", st["half"], st["add"]))
    v = V[V["代號"] == s]; ref = [(r[2], int(r[3]), int(r[4]), r[5], bool(r[6]), int(r[7])) for r in v.itertuples()]
    return s, len(out), out == ref, [(a, b) for a, b in zip(out, ref) if a != b][:1]
O_ALL = {}
for r in pd.read_csv(OUT + "/events_original_all.csv.gz", dtype=str).itertuples(index=False): O_ALL.setdefault(r[1], []).append(r[0])
if __name__ == "__main__":
    random.seed(77); pick = random.sample(sorted(set(V["代號"])), 80)
    with Pool(3) as p: R = p.map(run, pick, chunksize=4)
    print("檔", len(R), "段", sum(r[1] for r in R), "逐段全同的檔", sum(r[2] for r in R)); print([r for r in R if not r[2]][:5])
