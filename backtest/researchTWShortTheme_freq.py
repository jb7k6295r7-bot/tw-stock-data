# -*- coding: utf-8 -*-
"""台股短期題材股「股價先買半份、營收再補」（登錄 seq1 sha 498d08992b88b72d；裁定 seq554 §一）——第六節件數表。⛔ 不算、不印任何報酬。
用法：python <本檔> <快照夾> <產業 signals_no_returns.csv> <輸出夾>
讀法（看任何數字前寫死；標〔〕的另一讀法件數並報，請裁定核）：
 1 價格：valid_bar==1、close>0、market 為 twse／tpex；kind=stock 四碼（含下市）；還原＝close × 之後所有 data/adj factor。沒成交日往前補值只用於均線與報酬；判訊號當天要有成交（同產業 11/10 件）。
 2 母體：每年第一個交易日 t0，前 250 日有效 K 棒 ≥200、前 60 日均額 ≥1,000 萬（沒成交日不計入平均）；用訊號日所在年。不套產業分群「群不足 4 檔不用」（登錄沒寫）。
 3 MA60＝rolling(60, min_periods=50)；近 20 日報酬對【加權報酬指數】（登錄寫明；產業 4,930 筆用價格指數）；前 250 日最高／最低＝不含當天、有成交日 ≥200。
 4 硬斷點（seq335）：判訊號的回看窗（前 250 日～當天）內有壞根 ⇒ 當天不判〔不管壞根〕。
 5 原策略訊號：每個營收月只在「可用日」那天判一次（同 4,930 筆做法）〔每天判、由不成立轉成立〕。可用日＝次月 11 日起第一個交易日；2026-01 期起照全線規則用次月 16 日起第一個交易日〔一律 11 日〕。
 6 第一個半份事件：三條「前一交易日不全成立、當天全成立」，前一日也要可判；60 日內重複不去除（登錄沒寫去重）。
 7 持有模擬（每檔各自一本，不管資金上限）：訊號隔天進場（該檔下一個有成交日）；空手才買；到期＝進場後第 120 個交易日；持有中亮原策略訊號 ⇒ 到期日改成那次訊號隔天起第 120 日；改版第一次亮時補半份（只一次）。
   回檔 15%（收盤 ≤ 進場後最高收盤×0.85）⇒ 隔天賣一半，一段一次；高點不因補買或重算而重設。
 8 營收轉弱：每個營收可用日判；近三月合計年增 g；進場時已知的 g 也算進「買進後最高值」。g < 最高值÷2 且最高值 ≥20%；或進場以來曾 >0、現在 <0 ⇒ 隔天全賣。〔最高值只算進場後新公布的〕"""
import os, sys, glob, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.expanduser("~/tw-p17/backtest"))
from researchTWCheapTrend import bad_bars
S, SIG, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); D = S + "/data/"; END = "2026-12-23"; EPS = 1e-9   # 剛好相等時照登錄字面判（浮點捨入不算超過）
def rd(f, **k): return pd.read_csv(D + f, dtype=str, **k)
cal = [d for d in rd("meta/calendar_twse.csv").iloc[:, 0] if d <= END]; T = len(cal); ci = {d: i for i, d in enumerate(cal)}; ca = np.array(cal)
u = rd("meta/stocks.csv"); u = u[(u.kind == "stock") & u.stock_id.str.fullmatch(r"\d{4}")]; ids = [s for s in sorted(u.stock_id.unique()) if os.path.exists(D + f"stocks/{s}.csv")]; N = len(ids)
cf = os.path.join(OUT, "_panel.npz")
if os.path.exists(cf): z = np.load(cf); C, A, B = z["C"], z["A"], z["B"]
else:
    C = np.full((T, N), np.nan); A = np.full((T, N), np.nan); B = np.zeros((T, N), bool)
    for j, s in enumerate(ids):
        d = rd(f"stocks/{s}.csv", usecols=["date", "close", "amount", "valid_bar", "market"]); d["close"] = pd.to_numeric(d.close, errors="coerce"); d = d[(d.valid_bar == "1") & (d.close > 0) & d.market.isin(["twse", "tpex"]) & d.date.isin(ci)].drop_duplicates("date").sort_values("date")
        if not len(d): continue
        p = np.array([ci[x] for x in d.date]); dt = d.date.to_numpy(str); f = np.ones(len(d)); pa = D + f"adj/{s}.csv"; a = pd.read_csv(pa, dtype={"date": str}) if os.path.exists(pa) else pd.DataFrame(columns=["date", "factor", "kind", "event"]); a = a[a.factor.notna()]
        for x, y in zip(a.date, a.factor): f[dt < x] *= float(y)
        C[p, j] = d.close.to_numpy() * f; A[p, j] = pd.to_numeric(d.amount, errors="coerce").to_numpy(); B[p, j] = bad_bars(dt, p, d.close.to_numpy(), a)
    np.savez(cf, C=C, A=A, B=B)
ok = np.isfinite(C); F = pd.DataFrame(C).ffill().to_numpy(); ma = pd.DataFrame(F).rolling(60, min_periods=50).mean().to_numpy()
def idx(f): x = rd(f"history/{f}.csv"); return pd.Series(pd.to_numeric(x.iloc[:, 1], errors="coerce").to_numpy(), x.iloc[:, 0]).reindex(cal).ffill().to_numpy()
TR, PX = idx("market_tri"), idx("market_index"); assert np.isfinite(TR[ci["2016-01-04"]:]).all()
lagF = np.vstack([np.full((20, N), np.nan), F[:-20]]); r20 = F / lagF - 1
def rs(ix): m = np.r_[np.full(20, np.nan), ix[20:] / ix[:-20] - 1]; return r20 > m[:, None] + EPS
prev = pd.DataFrame(C).shift(1); hi = prev.rolling(250, min_periods=200).max().to_numpy(); lo = prev.rolling(250, min_periods=200).min().to_numpy(); have = np.isfinite(hi)
badw = pd.DataFrame(B.astype(float)).rolling(251, min_periods=1).sum().to_numpy() > 0
U = np.zeros((T, N), bool)
for y in range(2016, 2027):
    t0 = next(i for i, d in enumerate(cal) if d[:4] == str(y)); 
    if t0 < 250: continue
    nv = ok[t0 - 250:t0].sum(0); w = A[t0 - 60:t0]; k = np.isfinite(w).sum(0); am = np.where(k > 0, np.nansum(w, 0) / np.maximum(k, 1), 0); U[[i for i, d in enumerate(cal) if d[:4] == str(y)]] = (nv >= 200) & (am >= 1e7)
c1 = F > ma * (1 + EPS); c2 = rs(TR); c2p = rs(PX); c3 = F < lo * 1.4 * (1 - EPS); c4 = F >= hi * 0.85 * (1 - EPS); base = U & ok & have; lagok = np.vstack([np.zeros((20, N), bool), ok[:-20]])
# ---- 營收
rv = pd.concat([pd.read_csv(f, dtype=str, usecols=["stock_id", "period", "當月營收"]) for m in ("twse", "tpex") for f in sorted(glob.glob(D + f"mops/revenue_hist/*_{m}.csv"))]); rv["v"] = pd.to_numeric(rv["當月營收"], errors="coerce")
dl = rd("meta/revenue_delisted/revenue_delisted.csv"); dl["v"] = pd.to_numeric(dl.revenue_k, errors="coerce"); n0 = rv.stock_id.nunique()
rv = pd.concat([dl[["stock_id", "period", "v"]], rv[["stock_id", "period", "v"]]]).dropna().drop_duplicates(["stock_id", "period"], keep="last"); per = pd.period_range("2013-01", "2026-11", freq="M").astype(str); R = rv.pivot(index="period", columns="stock_id", values="v").reindex(index=per, columns=ids).to_numpy(float)
dfR = pd.DataFrame(R); NH = (R >= dfR.rolling(24, min_periods=24).max().to_numpy()) & np.isfinite(R); s3 = dfR.rolling(3, min_periods=3).sum().to_numpy(); G = np.full_like(R, np.nan); G[12:] = np.where(s3[:-12] > 0, s3[12:] / np.where(s3[:-12] > 0, s3[:-12], 1) - 1, np.nan)
def avail(m, late=True): y, mo = int(m[:4]), int(m[5:]) + 1; y, mo = (y + 1, 1) if mo > 12 else (y, mo); return int(np.searchsorted(ca, f"{y}-{mo:02d}-{16 if late and m >= '2026-01' else 11}"))
AV = [avail(m) for m in per]; AV11 = [avail(m, False) for m in per]; w0, w1 = ci["2017-01-03"], int(np.searchsorted(ca, "2026-07-01"))
def orig(av, c2_, usebad=True, need85=True, lag20=False):
    M = np.zeros((T, N), bool)
    for k, t in enumerate(av):
        if w0 <= t < T: M[t] |= NH[k] & U[t] & ok[t] & c1[t] & c2_[t] & (have[t] & c4[t] if need85 else True) & (~badw[t] if usebad else True) & (lagok[t] if lag20 else True)
    return M
O = orig(AV, c2)
latest = np.full(T, -1)
for k, t in enumerate(AV):
    if t < T: latest[t:] = k
nhd = np.where((latest >= 0)[:, None], NH[np.maximum(latest, 0)], False); Od = nhd & base & c1 & c2 & c4 & ~badw; Odt = Od & ~np.vstack([np.zeros((1, N), bool), Od[:-1]]) & np.vstack([np.zeros((1, N), bool), base[:-1]])
def first(c3_, usebad=True):
    X = base & c1 & c2 & c3_ & (~badw if usebad else True); J = base & (~badw if usebad else True); p = np.zeros((T, N), bool); p[1:] = J[:-1] & ~X[:-1]; return X & p, X
E, X = first(c3); win = np.zeros(T, bool); win[w0:w1] = True
rep = {"快照": open(S + "/SHA.txt").read().strip(), "窗": "訊號 2017-01～2026-06", "普通股檔數": N, "有營收檔數": int(np.isfinite(R).any(0).sum()), "其中只在下市補檔": int(rv.stock_id.nunique() - n0)}
yr = np.array([int(d[:4]) for d in cal]); mon = np.array([d[:7] for d in cal])
# ---- 對帳 4,930
sg = pd.read_csv(SIG, dtype=str); col = {s: j for j, s in enumerate(ids)}; ref = {(r.signal_date, r.stock_id) for r in sg[sg.in_seq111 == "1"].itertuples()}; P = orig(AV11, c2p, usebad=False, need85=False, lag20=True); t9 = [i for i in range(T) if i + 121 <= ci["2026-11-09"]]; lastt = max(t9)
mine = {(cal[t], ids[j]) for t, j in zip(*np.nonzero(P)) if t <= lastt}; rep["對帳4930"] = dict(名單=len(ref), 重建=len(mine), 都有=len(ref & mine), 名單獨有=len(ref - mine), 重建獨有=len(mine - ref), 重建獨有其中下市補檔=sum(1 for d, s in mine - ref if s in set(dl.stock_id) ))
cl = pd.read_csv(os.path.join(os.path.dirname(SIG), "clusters_by_year.csv"), dtype=str); small = {(r.year, r.stock_id) for r in cl[cl.used == "0"].itertuples()}; rep["對帳4930"]["重建獨有其中小群不用"] = sum(1 for d, s in mine - ref if (d[:4], s) in small); rest = sorted(x for x in mine - ref if (x[0][:4], x[1]) not in small and x[1] not in set(dl.stock_id)); rep["對帳4930"]["其他獨有例"] = rest[:8]; rep["對帳4930"]["名單獨有例"] = sorted(ref - mine)[:8]; rep["對帳4930"]["其他獨有筆數"] = len(rest)
inw = lambda M: int(M[w0:w1].sum()); rep["原策略筆數"] = {"主讀法": inw(O), "一律11日": inw(orig(AV11, c2)), "用價格指數": inw(orig(AV, c2p)), "不管壞根": inw(orig(AV, c2, usebad=False)), "不套0.85": inw(orig(AV, c2, need85=False)), "每天判（轉成立）": inw(Odt)}
rep["第一個半份事件數"] = {"主讀法": inw(E), "不管壞根": inw(first(c3, False)[0]), "月數": int(len(set(mon[t] for t in np.nonzero(E.any(1) & win)[0]))), **{f"上限{k}": inw(first(F < lo * k * (1 - EPS))[0]) for k in (1.2, 1.3, 1.6)}, "不設上限": inw(first(np.ones_like(c3))[0]), "加離高點15%內": inw(first(c3 & c4)[0])}
q = X[w0:w1]; J = (base & ~badw)[w0:w1]; rep["條件等價檢查"] = {"可判檔日": int(J.sum()), "三條全成立檔日占比": round(float(q.sum() / J.sum()), 4), **{n: round(float((c[w0:w1] & J).sum() / J.sum()), 3) for n, c in (("站上60日線", c1), ("強於大盤", c2), ("低點1.4倍內", c3))}, "事件當天是誰剛轉成立": {n: round(float((~c[:-1] & E[1:])[w0 - 1:w1 - 1].sum() / inw(E)), 3) for n, c in (("站上60日線", c1), ("強於大盤", c2), ("低點1.4倍內", c3))}, "事件與原策略同日同檔": int((E & O)[w0:w1].sum()), "原策略訊號中價格在低點1.4倍內": round(float((O & c3)[w0:w1].sum() / inw(O)), 3)}
# ---- 持有模擬（只記事件，不記損益）
def nxt(j, t):
    q = np.flatnonzero(ok[t:, j]); return t + int(q[0]) if len(q) else None
def sim(start, sig, weak=True, inclusive=True, H=120):
    rows = []
    for j in np.flatnonzero(start[w0:w1].any(0)):
        st = np.flatnonzero(start[:, j] & win); os_ = np.flatnonzero(sig[:, j]); last = int(np.flatnonzero(ok[:, j])[-1]); free = -1
        for t in st:
            if t <= free: continue
            e = nxt(j, t + 1) if t + 1 < T else None
            if e is None: continue
            due = e + H; pk = F[e, j]; half = add = None; ext = 0; k0 = latest[t]; g0 = G[k0, j] if k0 >= 0 else np.nan; mx = g0 if inclusive and np.isfinite(g0) else -np.inf; pos = np.isfinite(g0) and g0 > 0; why = "窗尾未到期"; x = T - 1; ns = 0; rk = {AV[k]: k for k in range(len(per)) if e <= AV[k] < T}; sset = set(os_[(os_ >= e)])
            for i in range(e, T):
                if i >= last and last < T - 1: why = "停止交易"; x = i; break
                pk = max(pk, F[i, j])
                if i >= due: why = "到期"; x = i; break
                if weak and i in rk and np.isfinite(G[rk[i], j]):
                    g = G[rk[i], j]; mx = max(mx, g)
                    if (mx >= .2 and g < mx / 2) or (pos and g < 0): why = "營收轉弱"; x = i + 1; break
                    pos = pos or g > 0
                if i in sset:
                    due = i + 1 + H; ext += 1
                    if add is None: add = i
                if half is None and i > e and F[i, j] <= pk * .85 * (1 + EPS): half = i
            free = x; rows.append((ids[j], cal[t], e, x, why, half is not None, add if add is not None else -1, ext, -1 if add is None else add + 1 - e, np.isfinite(g0)))
    return pd.DataFrame(rows, columns=["代號", "訊號日", "e", "x", "出場", "回檔賣半", "add", "順延次數", "補買距第一份天數", "進場時有營收年增"])
def summ(r):
    d = r["補買距第一份天數"]; d = d[d >= 0]; return {"段數": len(r), "檔數": int(r.代號.nunique()), "補到第二個半份": round(float((r["add"] >= 0).mean()), 4), "補買距第一份天數（中位／P10／P90）": [float(d.quantile(z)) for z in (.5, .1, .9)] if len(d) else None, "出場原因": r.出場.value_counts(normalize=True).round(4).to_dict(), "回檔15%賣半": round(float(r.回檔賣半.mean()), 4), "順延過": round(float((r.順延次數 > 0).mean()), 4), "持有交易日中位": float((r.x - r.e).median()), "平均同時持有檔數": round(float((r.x - r.e).sum() / (T - w0)), 1), "進場時沒有營收年增可比": round(float((~r["進場時有營收年增"]).mean()), 4)}
V = sim(E, O); V.to_csv(OUT + "/sim_spells.csv.gz", index=False); pd.DataFrame([(cal[t], ids[j]) for t, j in zip(*np.nonzero(O))], columns=["訊號日", "代號"]).to_csv(OUT + "/events_original_all.csv.gz", index=False); W = sim(O, O, weak=False); rep["改版持有"] = summ(V); rep["原策略持有"] = summ(W); rep["改版_另讀：轉弱最高值只算進場後新公布"] = summ(sim(E, O, inclusive=False)); rep["改版_另讀：補買每天判"] = summ(sim(E, Odt)); rep["改版_描述d：不看營收轉弱"] = summ(sim(E, O, weak=False))
def daily(M): n = M[w0:w1].sum(1); return {"有候選的日數": int((n > 0).sum()), "總日數": int(w1 - w0), "候選檔數（有候選日）中位／P90／最多": [float(np.median(n[n > 0])), float(np.quantile(n[n > 0], .9)), int(n.max())], "同日候選>10檔的日數": int((n > 10).sum())}
rep["同日候選"] = {"改版第一個半份": daily(E), "原策略": daily(O)}
Y = pd.DataFrame({"母體檔數": [int(U[np.flatnonzero(yr == y)[0]].sum()) for y in range(2017, 2027)], "第一個半份事件": [inw(E & (yr == y)[:, None]) for y in range(2017, 2027)], "事件檔數": [int((E & (yr == y)[:, None])[w0:w1].any(0).sum()) for y in range(2017, 2027)], "原策略訊號": [inw(O & (yr == y)[:, None]) for y in range(2017, 2027)]}, index=range(2017, 2027)); V["年"] = V.訊號日.str[:4].astype(int); g = V.groupby("年"); Y["改版段數"] = g.size(); Y["補到第二份"] = g["add"].apply(lambda s: (s >= 0).mean()).round(3); Y["營收轉弱出場"] = g.出場.apply(lambda s: (s == "營收轉弱").mean()).round(3); Y["回檔賣半"] = g.回檔賣半.mean().round(3); Y["到期"] = g.出場.apply(lambda s: (s == "到期").mean()).round(3)
print(json.dumps(rep, ensure_ascii=False, indent=1)); print(Y.to_string()); json.dump(rep, open(OUT + "/freq.json", "w"), ensure_ascii=False, indent=1); Y.to_csv(OUT + "/yearly.csv", encoding="utf-8-sig")
pd.DataFrame([(cal[t], ids[j]) for t, j in zip(*np.nonzero(E)) if w0 <= t < w1], columns=["訊號日", "代號"]).to_csv(OUT + "/events_first_half.csv.gz", index=False); pd.DataFrame([(cal[t], ids[j]) for t, j in zip(*np.nonzero(O)) if w0 <= t < w1], columns=["訊號日", "代號"]).to_csv(OUT + "/events_original.csv.gz", index=False)
