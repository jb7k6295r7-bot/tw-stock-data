# -*- coding: utf-8 -*-
"""USREG-C3r（sha 429eca41dd700904）2019-02～2026-08 描述（裁定 seq550 §一：N＋0、⛔ 不寫變好／另列／沒變好）。
分數：頻率表程式（researchUSREG_c3rb16_freq.py）同一份；名單規則、槽數、成本、撮合：原 C3s 正式引擎 researchUSC（⛔ 未改）。
兩版同一天空手起步（2019-03 第一個交易日開盤）、到 2026-08 最後交易日收盤。用法：python <本檔> <us commit> <頻率表程式> <輸出夾> [check]"""
import contextlib, io, os, runpy, sys
import numpy as np, pandas as pd
C, FQ, OUT = sys.argv[1:4]; CHECK = "check" in sys.argv; os.makedirs(OUT, exist_ok=True)
argv = sys.argv; sys.argv = [FQ, C, OUT + "/_freq"]
with contextlib.redirect_stdout(io.StringIO()): Q = runpy.run_path(FQ)
sys.argv = argv; sys.path.insert(0, os.path.expanduser("~/tw-p17"))
from backtest import researchUSC as K, researchUSC_c3 as C3
R = K.rworld(); Wd = R["Wd"]; cal = R["cal"]; tick = list(Wd["tick"]); ix = {t: j for j, t in enumerate(tick)}; M5 = R["memb"]["只500"]; ml, memb, M, rf, X = (Q[k] for k in ("ml", "memb", "M", "rf", "X"))
es = [int(e) for e in R["ms"] if "2019-03" <= str(cal[e])[:7] <= "2026-08"]; assert len(es) == 90; t0, t1 = es[0], int(R["last"][2026 * 12 + 7]); a = t0 - 1
S0 = {e: v for e, v in C3.mom_scores().items() if e in es}; T0 = K.rank_tables(S0, M5)
prevm = lambda e: str(cal[e - 1])[:7]
mis = sorted({t for e in es for t in memb.columns[memb.loc[prevm(e)]] if t not in ix}); print("月底在指數內但正式引擎沒有的代號", mis)
# 逐檔對：正式引擎 對 頻率表版原 C3s
bad = []
for e in es:
    ti = ml.index(prevm(e)); n, b, k, s = Q["tab"](Q["mom_c3s"](ti), memb.columns[memb.loc[ml[ti]]]); eb = [tick[j] for j in T0[0][e]]; ek = {tick[j] for j in T0[1][e]}
    if b != eb or k != ek: bad.append((prevm(e), sorted(set(b) ^ set(eb)), len(k ^ ek), n, int((np.isfinite(S0[e]) & M5[e - 1]).sum())))
print("原 C3s 名單對正式引擎：", len(es), "個月，不同", len(bad), "個月", bad[:12]); pd.DataFrame(bad, columns=["月底", "前10%不同代號", "前20%不同檔數", "本表可排", "引擎可排"]).to_csv(OUT + "/C3s_engine_diff.csv", index=False, encoding="utf-8-sig")
if CHECK: sys.exit()
def score(ti, L=36, mkt=False, std=True):
    w = ml[ti - 1 - L:ti - 1]; assert w[-1] == ml[ti - 2]; Y = M.loc[w].sub(rf.loc[w], axis=0); ok = Y.notna().all(); A = np.c_[np.ones(L), X.loc[w].to_numpy()[:, :1 if mkt else 3]]
    if mkt: A[:, 1] = SP.loc[w].to_numpy() - rf.loc[w].to_numpy()
    y = Y.loc[:, ok].to_numpy(); E = (y - A @ np.linalg.lstsq(A, y, rcond=None)[0])[-11:]; return pd.Series(E.sum(0) / (E.std(0, ddof=1) if std else 1), index=Y.columns[ok])
tr = Q["rd"]("data/macro/yahoo_SP500TR.csv").set_index("date").adjclose; tr = tr.groupby(tr.index.str[:7]).last(); SP = (tr / tr.shift() - 1).reindex(ml)
def vec(**k):
    o = {}
    for e in es: v = np.full(len(tick), np.nan); s = score(ml.index(prevm(e)), **k); s = s[[x in ix for x in s.index]]; v[[ix[x] for x in s.index]] = s.to_numpy(); o[e] = v
    return o
V = {"原C3s": S0, "C3r": vec(), "臂a 只扣大盤（^SP500TR）": vec(mkt=True), "臂b 不除標準差": vec(std=False), "臂c 迴歸24個月": vec(L=24)}
for e in es[::15]:
    q = Q["score"](ml.index(prevm(e))); q = q[[x in ix for x in q.index]]; assert np.allclose(V["C3r"][e][[ix[x] for x in q.index]], q.to_numpy(), atol=1e-9)
rows, H, res_ = [], {}, {}; yr = {}
for nm, s in V.items():
    B_, K_, _ = K.rank_tables(s, M5); res, trd, st, bm = K.rank_main(K_, B_, t0, t1, a, t1); H[nm] = res["holds"]; res_[nm] = res; seg = res["eq"][a:t1 + 1]; pk = np.maximum.accumulate(seg); i = int(np.argmin(seg / pk)); hi = int(np.argmax(seg[:i + 1]))
    d = pd.Series(seg, index=[str(x)[:4] for x in cal[a:t1 + 1]]); y = d.groupby(level=0).last(); yr[nm] = (y / y.shift().fillna(1) - 1).round(4); yrs = (t1 - a) / 252
    rows.append(dict(版=nm, 年化=st["年化"], 回落=st["回落"], 比值=st["比值"], 回落起=str(cal[a + hi])[:10], 回落底=str(cal[a + i])[:10], 每年換手=st["每年換手"], 成本每年=st["成本／年"], 每年賣出筆=sum(1 for x in trd) / yrs, 平均持有月數=np.mean([(x[2] - x[1]) / 21 for x in trd]), 平均持股=st["平均持股"], 現金比例=st["現金比例"], 與原C3s持股相同檔數=np.mean([len(set(res["holds"][e]) & set(H["原C3s"][e])) for e in es])))
R_ = pd.DataFrame(rows); r0, r1 = R_.iloc[0], R_.iloc[1]
# 假訊號：每月賣出檔數照 C3r，先賣掉出原 C3s 前 20% 的、再隨機；空位從原 C3s 前 20% 隨機補；200 次
B0, K0, _ = T0; hs = H["C3r"]; sold = {e: (len(set(hs[p]) - set(hs[e])) if p else 0) for p, e in zip([None] + es[:-1], es)}; F = []
for r in range(200):
    g = np.random.default_rng([5, r])
    def kf(t, held):
        h = sorted(held); h = [h[i] for i in g.permutation(len(h))]; h.sort(key=lambda j: (j in K0[t]) if M5[t - 1][j] else -1); return set(h[sold[t]:])
    def bf(t, held): c = sorted(K0[t] - set(held)); return [c[i] for i in g.permutation(len(c))]
    z = K.book(Wd, es, {}, {}, K.N_SLOTS, t0, t1, keep_fn=kf, buy_fn=bf); m = K.metrics(z["eq"], a, t1); F.append((m["年化"], m["回落"], m["比值"]))
F = np.array(F); fk = dict(次數=200, 假年化中位=np.median(F[:, 0]), 假回落中位=np.median(F[:, 1]), 假比值中位=np.median(F[:, 2]), C3r年化百分位=100 * (F[:, 0] < r1.年化).mean(), C3r回落較淺百分位=100 * (F[:, 1] < r1.回落).mean(), C3r比值百分位=100 * (F[:, 2] < r1.比值).mean(), 原C3s年化百分位=100 * (F[:, 0] < r0.年化).mean(), 原C3s比值百分位=100 * (F[:, 2] < r0.比值).mean(), 每年賣出筆=sum(sold.values()) / ((t1 - a) / 252))
R_.round(5).to_csv(OUT + "/C3r_result.csv", index=False, encoding="utf-8-sig"); pd.DataFrame([fk]).round(5).to_csv(OUT + "/C3r_fake.csv", index=False, encoding="utf-8-sig"); Yr = pd.DataFrame(yr); Yr.to_csv(OUT + "/C3r_yearly.csv", encoding="utf-8-sig")
np.savez(OUT + "/_eq.npz", **{"eq%d" % i: res_[k]["eq"] for i, k in enumerate(V)}, a=a, t0=t0, t1=t1); pd.Series({str(cal[e])[:10]: ",".join(tick[j] for j in hs[e]) for e in es}).to_csv(OUT + "/_holds_c3r.csv"); _b = K.rank_tables(V["C3r"], M5)[0]; pd.Series({str(cal[e])[:10]: ",".join(tick[j] for j in _b[e]) for e in es}).to_csv(OUT + "/_buyorder_c3r.csv")
pd.set_option("display.width", 260, "display.max_columns", 30); print("C3r 窗", cal[a], "→", cal[t1]); print(R_.round(4).T.to_string()); print(pd.Series(fk).round(4).to_string()); print(Yr.to_string())
