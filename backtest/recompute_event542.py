"""seq542-A 回測線獨立重算：照 PREREG_EVENT.md（64522ff62d69a9d0）＋裁定核的三處執行細節。
不讀產業線的 run_event.py／analyze_event.py；只用 events_final.json 與資料庫 commit f26c9d864 的快照。"""
import json, sys, os
import numpy as np, pandas as pd

D_IN = sys.argv[1]          # 交付夾
DATA = sys.argv[2]          # ~/evwork/data
OUT = sys.argv[3]
H = {"1m": 21, "6m": 126, "12m": 252, "36m": 756}
LAG = {c: "落後" for c in (2, 14, 16, 17)}

cal = pd.DatetimeIndex(pd.to_datetime(pd.read_csv(f"{DATA}/meta/calendar_twse.csv")["date"]))
cpos = {d: i for i, d in enumerate(cal)}
tri = pd.read_csv(f"{DATA}/history/market_tri.csv", parse_dates=["date"]).set_index("date")["close"].reindex(cal)
ind = pd.read_csv(f"{DATA}/meta/industry.csv", dtype=str)
ind_map = dict(zip(ind.stock_id, ind.industry_code))
peers = ind.groupby("industry_code")["stock_id"].apply(list).to_dict()

_cache = {}
def load(sid):
    if sid in _cache: return _cache[sid]
    p = f"{DATA}/stocks/{sid}.csv"
    if not os.path.exists(p): _cache[sid] = None; return None
    r = pd.read_csv(p, dtype={"date": str, "stock_id": str}, usecols=["date", "open", "close", "valid_bar"])
    r["date"] = pd.to_datetime(r["date"]); r = r.drop_duplicates("date").set_index("date").sort_index()
    for c in ("open", "close"): r[c] = pd.to_numeric(r[c], errors="coerce")
    ok = (pd.to_numeric(r["valid_bar"], errors="coerce") == 1) & (r["close"] > 0) & (r["open"] > 0)
    F = np.ones(len(r))
    ap = f"{DATA}/adj/{sid}.csv"
    if os.path.exists(ap):
        a = pd.read_csv(ap, dtype={"date": str}); a["date"] = pd.to_datetime(a["date"]); a = a.sort_values("date")
        pos = np.searchsorted(a["date"].values, r.index.values, side="right")   # F(d)＝d 之後（嚴格）事件的連乘
        m = pos < len(a); F[m] = a["cum_factor"].values[pos[m]]
    r = r.assign(o=r["open"] * F, c=r["close"] * F, ok=ok)
    r = r[r["ok"]].reindex(cal)            # 只留有效 K 棒，貼到日曆
    r["cf"] = r["c"].ffill()
    r["cd"] = pd.Series(np.where(r["c"].notna(), r.index, pd.NaT), index=r.index).ffill()
    _cache[sid] = r; return r

def entry_of(day, t):
    """回傳 (日曆位置, 'o'/'c')：09:00 前開盤；09:00～13:30 收盤；13:30 後或非交易日下一交易日開盤。"""
    d = pd.Timestamp(day)
    if d in cpos:
        if t < "09:00:00": return cpos[d], "o"
        if t <= "13:30:00": return cpos[d], "c"
        return cpos[d] + 1, "o"
    i = cal.searchsorted(d); return i, "o"

def last_close_le(r, i):
    if i < 0: return (np.nan, None)
    v = r["cf"].iat[i]; d = r["cd"].iat[i]
    return (v, d) if v == v else (np.nan, None)

rows = []
ev = json.load(open(f"{D_IN}/events_final.json", encoding="utf-8"))
excl = {"興櫃或未掛牌": 0, "無價": 0, "進場超出資料": 0}
for cls, day, t, sid, mk, subj in ev:
    cls = int(cls); r = load(sid)
    if r is None or r["c"].notna().sum() == 0: excl["無價"] += 1; continue
    first = r["c"].first_valid_index()
    if pd.Timestamp(day) < first: excl["興櫃或未掛牌"] += 1; continue
    i, kind = entry_of(day, t)
    if i >= len(cal): excl["進場超出資料"] += 1; continue
    shifted = False
    if np.isnan(r["c"].iloc[i]):                      # 進場日沒成交 ⇒ 之後第一根有效 K 棒開盤
        nxt = r["c"].iloc[i:].first_valid_index()
        if nxt is None: excl["進場超出資料"] += 1; continue
        i, kind, shifted = cpos[nxt], "o", True
    pe = r["o"].iloc[i] if kind == "o" else r["c"].iloc[i]
    be = tri.iloc[i - 1] if kind == "o" else tri.iloc[i]
    prev, _ = last_close_le(r, i - 1)
    rec = {"cls": cls, "d": day, "sid": sid, "j": i, "kind": kind, "shifted": shifted,
           "gap": (pe / prev - 1) if prev == prev else np.nan, "ind": ind_map.get(sid)}
    for h, n in H.items():
        x = i + n
        if x >= len(cal): continue                    # 窗口沒走完
        px, dx = last_close_le(r, x)
        rr = px / pe - 1; rb = tri.iloc[x] / be - 1
        rec[h] = {"r": rr, "rb": rb, "ex": rr - rb, "delist": dx is not None and dx < cal[x] and r["c"].iloc[x:].notna().sum() == 0}
    rows.append(rec)

def peer_median(rec, h):
    code = rec["ind"]
    if code is None or h not in rec: return np.nan
    i, x, kind = rec["j"], rec["j"] + H[h], rec["kind"]
    vals = []
    for p in peers.get(code, []):
        if p == rec["sid"]: continue
        pr = load(p)
        if pr is None: continue
        pe = pr["o"].iloc[i] if kind == "o" else pr["c"].iloc[i]
        if not pe == pe: continue
        px, _ = last_close_le(pr, x)
        if px == px: vals.append(px / pe - 1)
    return np.median(vals) if vals else np.nan

def boot(df, B, seed, lo, hi):
    rng = np.random.default_rng(seed)
    g = df.groupby(df["d"].str[:7])["ex"].agg(["sum", "count"]).values
    k = len(g); s = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, k); s[b] = g[idx, 0].sum() / g[idx, 1].sum()
    return [float(np.percentile(s, lo)), float(np.percentile(s, hi))], k

res = {}
for c in range(1, 18):
    rs = [x for x in rows if x["cls"] == c]
    out = {"去重後可算": len(rs), "順延進場": sum(x["shifted"] for x in rs),
           "跳空_中位": float(np.nanmedian([x["gap"] for x in rs])) if rs else None}
    for h in H:
        hs = [x for x in rs if h in x]
        if not hs: out[h] = {"n": 0}; continue
        ex = np.array([x[h]["ex"] for x in hs])
        o = {"n": len(hs), "平均超額": float(ex.mean()), "中位超額": float(np.median(ex)),
             "贏大盤比例": float((ex > 0).mean()), "期間內下市": int(sum(x[h]["delist"] for x in hs))}
        if h in ("12m",):
            pm = np.array([x[h]["r"] - peer_median(x, h) for x in hs])
            o["對同產業中位_平均"] = float(np.nanmean(pm)) if np.isfinite(pm).any() else None
            o["對同產業_筆數"] = int(np.isfinite(pm).sum())
        if h == "12m" and len(hs) >= 2:
            df = pd.DataFrame({"d": [x["d"] for x in hs], "ex": ex})
            o["CI"], o["月份群數"] = boot(df, 2000, 20261205, 2.5, 97.5)
            if c == 17:
                a = 0.05 / 17 / 2 * 100
                o["CI_Bonferroni_2000"], _ = boot(df, 2000, 20261205, a, 100 - a)
                o["CI_Bonferroni_20000"], _ = boot(df, 20000, 20261205, a, 100 - a)
            dd = pd.to_datetime(df["d"]); cut = dd.sort_values().iloc[(len(dd) - 1) // 2: len(dd) // 2 + 1].mean()
            f, b_ = df[dd <= cut], df[dd > cut]
            if len(f) != len(b_): f, b_ = df[dd < cut], df[dd >= cut]
            o["切兩半"] = {"切點": str(cut.date()), "前半n": len(f), "前半平均": float(f["ex"].mean()),
                          "後半n": len(b_), "後半平均": float(b_["ex"].mean())}
        out[h] = o
    res[str(c)] = out
res["_排除"] = excl
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
print("排除", excl, "可算", len(rows))
