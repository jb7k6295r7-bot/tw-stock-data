# -*- coding: utf-8 -*-
"""台股短期題材股「股價先買半份、營收再補」對原買法（登錄 seq1 sha 498d08992b88b72d；裁定 seq554、seq555）報酬。
用法：python <本檔> <快照夾> <signals_no_returns.csv> <輸出夾> [dry]。dry＝亂數價（只檢查程式）。
讀法（看任何報酬前寫死；檔案定稿 2026-12-25 03:37，乾跑 03:42、正式結果 03:47。原寫 04:20 是估寫的，已更正）：
 事件、訊號、營收轉弱＝researchTWShortTheme_freq.py。價格＝還原開盤（買賣）、還原收盤（計值與判斷，沒成交往前補）。
 甲：訊號隔天（該檔下一個有成交日 e）開盤買，第 e+120 個交易日（沒成交順延）開盤賣，不套賣法、不扣成本；對照＝訊號日 t 的全母體（當天可判母體且有成交）同窗同權平均。
   停止交易 ⇒ 以最後收盤計。出場日超出 2026-12-23 ⇒ 不計、件數報。各月先平均，月數當樣本；95% CI＝月分群自助 4,000 次、種子 5。
 乙：10 份資金；額度＝已用份數（半份 0.5、賣一半就減半），不超過 10；每份＝當天開盤時總權益÷10，錢不夠就用剩下的現金。先賣、再補第二份、再抽籤買新的（default_rng 0～199）。
   主判「照錢算」：額度不夠買這一份 ⇒ 買不到；補第二份時額度不夠 ⇒ 補不到（次數報）。描述「照檔數」：最多 10 檔，沒補的半份留現金。
   隔天沒成交或一價漲停（最高＝最低且漲 ≥8.5%）⇒ 買不到、不順延；沒成交或一價跌停 ⇒ 賣不掉、順延到能賣；停止交易 ⇒ 最後收盤變現。
   賣法照登錄：收盤 ≤ 進場後最高收盤×0.85 ⇒ 隔天賣一半（一次）；第 120 個交易日到期開盤賣；持有中亮原策略訊號 ⇒ 到期改為那次訊號隔天起第 120 日；改版營收轉弱 ⇒ 隔天全賣。
   新買只到 2026-06 的訊號；之後的原策略訊號只用來順延與補第二份。成本：買 0.1425%、賣 0.4425%（合計 0.585%）。現金不計息。
   窗＝2017-01 第一個交易日～2026-12-23；年化用 245 日。判定用 200 顆種子各自的年化中位、比值中位；另報同一顆種子兩條都過的比例。
 描述 a～h、假訊號照登錄。"""
import os, sys, json
import numpy as np, pandas as pd
from multiprocessing import Pool
DRY = "dry" in sys.argv; AR = [a for a in sys.argv[1:] if a != "dry"]; HERE = os.path.dirname(os.path.abspath(__file__)); OUTR = AR[2]; os.makedirs(OUTR, exist_ok=True); NP = 3
src = open(HERE + "/researchTWShortTheme_freq.py", encoding="utf-8").read().split("def sim(")[0]; keep = sys.argv; sys.argv = ["f", AR[0], AR[1], OUTR + "/_f"]; exec(src); sys.argv = keep
pf = OUTR + "/_open.npz"
if os.path.exists(pf): z_ = np.load(pf); AO, LU, LD = z_["AO"], z_["LU"], z_["LD"]
else:
    AO = np.full((T, N), np.nan); LU = np.zeros((T, N), bool); LD = np.zeros((T, N), bool)
    for j, s in enumerate(ids):
        d = rd(f"stocks/{s}.csv", usecols=["date", "open", "high", "low", "close", "valid_bar", "market"])
        for k in ("open", "high", "low", "close"): d[k] = pd.to_numeric(d[k], errors="coerce")
        d = d[(d.valid_bar == "1") & (d.close > 0) & d.market.isin(["twse", "tpex"]) & d.date.isin(ci)].drop_duplicates("date").sort_values("date")
        if not len(d): continue
        p = np.array([ci[x] for x in d.date]); c = d.close.to_numpy(); o = np.where(d.open.to_numpy() > 0, d.open.to_numpy(), c); f = C[p, j] / c; AO[p, j] = o * f; a_ = C[p, j]; r = np.r_[0, a_[1:] / a_[:-1] - 1]; one = (d.high == d.low).to_numpy(); LU[p, j] = one & (r >= .085); LD[p, j] = one & (r <= -.085)
    np.savez(pf, AO=AO, LU=LU, LD=LD)
if DRY: r = np.random.default_rng(3); F = np.where(np.isfinite(F), 50 * np.exp(np.cumsum(r.normal(.0003, .022, (T, N)), 0)), np.nan); AO = np.where(ok, F * np.exp(r.normal(0, .005, (T, N))), np.nan); LU[:] = False; LD[:] = False
lastd = np.where(ok.any(0), T - 1 - np.argmax(ok[::-1], 0), -1); NX = np.full((T + 1, N), T, int)
for t in range(T - 1, -1, -1): NX[t] = np.where(ok[t], t, NX[t + 1])
AC = np.arange(N)
def fwdret(t, h):
    """訊號日 t：每檔下一個有成交日開盤買、抱 h 日的報酬（出場超出曆末 ⇒ NaN；停止交易 ⇒ 最後收盤）"""
    e = NX[t + 1]; ee = np.minimum(e, T - 1); x0 = e + h; x = np.where(x0 < T, NX[np.minimum(x0, T - 1), AC], T); dead = (x >= T) & (lastd < T - 1) & (lastd >= e); xx = np.minimum(np.where(dead, np.maximum(lastd, 0), x), T - 1); p = np.where(dead, F[xx, AC], AO[xx, AC]); return np.where((e < T) & ((x < T) & (x0 < T) | dead & (x0 < T)), p / AO[ee, AC] - 1, np.nan)
def mk(M): return [(t, j) for t, j in zip(*np.nonzero(M)) if w0 <= t < w1]
def bootm(v): r = np.random.default_rng(5); v = np.asarray(v); b = v[r.integers(0, len(v), (4000, len(v)))].mean(1); return float(v.mean()), *map(float, np.quantile(b, [.025, .975]))
def jia(ev, h, FW, UB):
    x = np.array([FW[h][t - w0, j] - UB[h][t - w0] for t, j in ev]); m = np.array([mon[t] for t, _ in ev]); g_ = np.isfinite(x); s = pd.Series(x[g_]).groupby(m[g_]).mean(); a, lo, hi = bootm(s); return dict(持有=h, 事件=len(ev), 計入=int(g_.sum()), 月數=len(s), 各月平均超額=a, lo=lo, hi=hi, 事件平均超額=float(np.nanmean(x)), 事件中位超額=float(np.nanmedian(x)), 判="還沒測" if len(s) < 24 else "有" if lo > 0 else "較差" if hi < 0 else "看不出"), s
RK = {AV[k]: k for k in range(len(per)) if AV[k] < T}; CB, CS = .001425, .004425
def pf(arm, start, sig, seed, mode="錢", weak=True, add=True, need=None):
    """arm：'改' 半份先買；'原' 一份。start：{訊號日:[欄]}；sig：T×N 原策略訊號。"""
    rg = np.random.default_rng(seed); cash = 1.0; pos = {}; eq = np.ones(T - w0); ct = dict(買=0, 補=0, 補不到=0, 額度滿放棄=0, 鎖漲停買不到=0, 營收轉弱=0, 賣半=0, 到期=0, 停止交易=0); got = {}; u0 = .5 if arm == "改" else 1.0
    for t in range(w0 + 1, T):
        for j in list(pos):                                              # 0股數 1到期 2高點 3賣半(0無1待2完) 4待全賣 5份數 6補(0無1待2完) 7營收最高 8曾正
            p = pos[j]
            if t > lastd[j] and lastd[j] < T - 1: cash += p[0] * F[t, j] * (1 - CS); del pos[j]; ct["停止交易"] += 1; continue
            if not ok[t, j] or LD[t, j]: continue
            if p[4] or t >= p[1]: cash += p[0] * AO[t, j] * (1 - CS); ct["營收轉弱" if p[4] else "到期"] += 1; del pos[j]
            elif p[3] == 1: cash += p[0] / 2 * AO[t, j] * (1 - CS); p[0] /= 2; p[5] /= 2; p[3] = 2; ct["賣半"] += 1
        E_ = cash + sum(p[0] * (AO[t, j] if ok[t, j] else F[t, j]) for j, p in pos.items()); used = sum(p[5] for p in pos.values())
        for j, p in pos.items():
            if p[6] == 1:
                p[6] = 2
                if ok[t, j] and not LU[t, j] and (mode == "檔" or used + .5 <= 10 + 1e-9) and cash > 1e-6: a = min(E_ * .05, cash); cash -= a; p[0] += a * (1 - CB) / AO[t, j]; p[5] += .5; used += .5; ct["補"] += 1
                else: ct["補不到"] += 1
        c = start.get(t - 1)
        if c is not None:
            c = [j for j in c if j not in pos]; lk = [j for j in c if not ok[t, j] or LU[t, j]]; ct["鎖漲停買不到"] += len(lk); c = [j for j in c if ok[t, j] and not LU[t, j]]; n = 0
            for i in rg.permutation(len(c)):
                if need is not None and n >= need.get(t, 0): break
                if (len(pos) >= 10 if mode == "檔" else used + u0 > 10 + 1e-9) or cash <= 1e-6: ct["額度滿放棄"] += len(c) - n; break
                j = c[i]; a = min(E_ * u0 / 10, cash); cash -= a; k0 = latest[t - 1]; g0 = G[k0, j] if k0 >= 0 else np.nan; pos[j] = [a * (1 - CB) / AO[t, j], t + 120, F[t, j], 0, False, u0, 0, g0 if np.isfinite(g0) else -np.inf, bool(np.isfinite(g0) and g0 > 0)]; used += u0; n += 1; ct["買"] += 1
            got[t] = n
        v = cash; k = RK.get(t)
        for j, p in pos.items():
            f = F[t, j]; v += p[0] * f; p[2] = max(p[2], f)
            if arm == "改" and weak and k is not None and np.isfinite(G[k, j]):
                gk = G[k, j]; p[7] = max(p[7], gk)
                if p[7] >= .2 and gk < p[7] / 2 or p[8] and gk < 0: p[4] = True
                p[8] = p[8] or gk > 0
            if sig[t, j]:
                p[1] = t + 121
                if arm == "改" and add and p[6] == 0: p[6] = 1
            if p[3] == 0 and f <= p[2] * .85 * (1 + EPS): p[3] = 1
        eq[t - w0] = v
    return eq, ct, got
def met(eq): c = (eq[-1] / eq[0]) ** (245 / (len(eq) - 1)) - 1; m = (eq / np.maximum.accumulate(eq) - 1).min(); return c, m, c / -m
SP = {}
def _w(a):
    key, seed, need = a; e, c, g_ = pf(*SP[key][:3], seed, need=need, **SP[key][3]); cut = ci[[d for d in cal if d < "2022"][-1]] - w0; return met(e) + met(e[:cut + 1]) + met(e[cut:]), c, g_ if seed == 0 else None
def many(key, need=None):
    with Pool(NP) as p: R = p.map(_w, [(key, s, need) for s in range(200)], chunksize=10)
    return np.array([r[0] for r in R]), pd.DataFrame([r[1] for r in R]), R[0][2]
if __name__ == "__main__":
    ev = mk(E); HS = (20, 60, 120, 240); L = w1 - w0; FW = {h: np.stack([fwdret(t, h) for t in range(w0, w1)]) for h in HS}; UB = {h: np.array([np.nanmean(FW[h][t - w0][U[t] & ok[t]]) if np.isfinite(FW[h][t - w0][U[t] & ok[t]]).any() else np.nan for t in range(w0, w1)]) for h in HS}
    ind = rd("meta/industry.csv"); el = set(ind[ind.industry_code.isin([str(x) for x in range(24, 32)])].stock_id); EL = np.array([s in el for s in ids]); rep = {"電子類檔數": int(EL.sum())}
    J = []; add_ = lambda nm, M, hs=(120,): [J.append(dict(題=nm, **jia(mk(M), h, FW, UB)[0])) for h in hs]
    add_("甲 第一個半份", E, HS); yy = yr[:, None]; add_("g 2017～2021", E & (yy <= 2021)); add_("g 2022～2026", E & (yy >= 2022)); add_("h 只電子類", E & EL); add_("c 加離高點15%內", first(c3 & c4)[0])
    for k in (1.2, 1.3, 1.6): add_(f"b 上限{k}", first(np.asarray(pd.DataFrame(C).ffill()) < lo * k * (1 - EPS))[0])
    add_("b 不設上限", first(np.ones_like(c3))[0]); add_("參考：原策略訊號", O); J = pd.DataFrame(J)
    rg = np.random.default_rng(5); X12 = FW[120] - UB[120][:, None]; X12[~(base & ~badw)[w0:w1]] = np.nan; m_i = pd.factorize(mon[w0:w1])[0]; pools = {}
    for t, j in ev: pools.setdefault((j, yr[t]), []).append(t - w0)
    S = np.zeros((1000, m_i.max() + 1)); n_ = np.zeros((1000, m_i.max() + 1)); yw = yr[w0:w1]
    for (j, y), ts in pools.items():
        q = np.flatnonzero((yw == y) & np.isfinite(X12[:, j]))
        if len(q): k = q[rg.integers(0, len(q), (1000, len(ts)))]; r_ = np.arange(1000)[:, None]; np.add.at(S, (r_, m_i[k]), X12[k, j]); np.add.at(n_, (r_, m_i[k]), 1)
    fk = np.nanmean(np.where(n_ > 0, S / np.maximum(n_, 1), np.nan), 1); re_ = J.iloc[2].各月平均超額; rep["假訊號_甲（同檔同年隨機日）"] = dict(真=re_, 百分位=float(100 * (fk < re_).mean()), 分佈=np.quantile(fk, [.05, .5, .95]).tolist())
    s120 = jia(ev, 120, FW, UB)[1]; ac = float(pd.Series(s120.to_numpy()).autocorr(1)); rep["不重疊窗數（訊號窗÷120日）"] = round(L / 120, 1); rep["月平均一階自相關"] = ac
    # f：照賣法走的每一段（不管資金），第一個半份的報酬
    dic = lambda M: {t: [int(j) for j in np.flatnonzero(M[t])] for t in range(w0, w1) if M[t].any()}
    A_ = dict(改=("改", dic(E), O, {}), 原=("原", dic(O), O, {}))
    SP.update({"改版（照錢算，主）": A_["改"], "原策略（主）": A_["原"], "改版（照檔數，描述）": ("改", dic(E), O, dict(mode="檔")), "d 改版不看營收轉弱": ("改", dic(E), O, dict(weak=False)), "e 改版不補第二份": ("改", dic(E), O, dict(add=False)), "c 改版加離高點15%內": ("改", dic(first(c3 & c4)[0]), O, {}), "h 改版只電子": ("改", dic(E & EL), O, {}), "h 原策略只電子": ("原", dic(O & EL), O, {}), "參考：原策略不順延": ("原", dic(O), np.zeros_like(O), {})})
    Y, RS, ND = [], {}, {}
    bm = TR[w0:] / TR[w0]; rep["大盤（報酬指數）"] = met(bm)
    for k in SP:
        a, c, g0 = many(k); RS[k] = a; ND[k] = g0; md = np.median(a, 0); q = np.quantile(a, [.05, .95], 0); Y.append(dict(臂=k, 年化=md[0], 回落=md[1], 比值=md[2], 年化p5=q[0, 0], 年化p95=q[1, 0], 比值p5=q[0, 2], 比值p95=q[1, 2], 年化前段=md[3], 比值前段=md[5], 年化後段=md[6], 比值後段=md[8], **c.mean().round(1).to_dict()))
    Y = pd.DataFrame(Y); m, o = RS["改版（照錢算，主）"], RS["原策略（主）"]; p1, p2 = np.median(m[:, 0]) >= np.median(o[:, 0]), np.median(m[:, 2]) > np.median(o[:, 2]); rep["乙判定"] = dict(判="變好（暫定）" if p1 and p2 else "看不出" if p1 or p2 else "變差", 年化過=bool(p1), 比值過=bool(p2), 同種子兩條都過比例=float(((m[:, 0] >= o[:, 0]) & (m[:, 2] > o[:, 2])).mean()))
    pool_ = dic(base & ~badw)
    for k, ar in (("改版（照錢算，主）", "改"), ("原策略（主）", "原")): SP["r" + k] = (ar, pool_, O, {}); a, c, _ = many("r" + k, need=ND[k]); rep["假訊號_乙 " + k] = dict(年化分佈=np.quantile(a[:, 0], [.05, .5, .95]).tolist(), 年化百分位=float(100 * (a[:, 0] < np.median(RS[k][:, 0])).mean()), 比值百分位=float(100 * (a[:, 2] < np.median(RS[k][:, 2])).mean()), 隨機平均買進=float(c.買.mean()))
    # f：段
    fr = open(HERE + "/researchTWShortTheme_freq.py", encoding="utf-8").read(); b_ = fr.index("def nxt("); exec(fr[b_:fr.index("def summ(")], globals()); V = sim(E, O); V["j"] = V.代號.map({s: i for i, s in enumerate(ids)}); xe = np.minimum(V.x.to_numpy(), T - 1); px_ = np.array([AO[x, j] if ok[x, j] else F[x, j] for x, j in zip(xe, V.j)]); V["第一份報酬"] = px_ / np.array([AO[e, j] for e, j in zip(V.e, V.j)]) - 1; V["同期大盤"] = [TR[x] / TR[e - 1] - 1 for x, e in zip(xe, V.e)]; V["有補"] = V["add"] >= 0; V["補買時已漲"] = [AO[min(NX[a + 1, j], T - 1), j] / AO[e, j] - 1 if a >= 0 and a + 1 < T else np.nan for a, j, e in zip(V["add"], V.j, V.e)]
    gf = V.groupby("有補").agg(段數=("e", "size"), 平均報酬=("第一份報酬", "mean"), 中位報酬=("第一份報酬", "median"), 同期大盤平均=("同期大盤", "mean"), 持有日中位=("e", lambda s: float((V.x[s.index] - s).median()))); rep["f 沒補到比例"] = float((~V.有補).mean()); rep["f 補買時離第一份已漲（中位、P10、P90）"] = V.補買時已漲.quantile([.5, .1, .9]).tolist()
    pd.set_option("display.width", 280, "display.max_columns", 40); print("乾跑" if DRY else "正式"); print(json.dumps(rep, ensure_ascii=False, indent=1, default=float)); print(J.round(4).to_string()); print(Y.round(4).T.to_string()); print(gf.round(4).to_string())
    J.round(6).to_csv(OUTR + "/jia.csv", index=False, encoding="utf-8-sig"); Y.round(6).to_csv(OUTR + "/yi.csv", index=False, encoding="utf-8-sig"); gf.round(6).to_csv(OUTR + "/f_add.csv", encoding="utf-8-sig"); json.dump(rep, open(OUTR + "/rep.json", "w"), ensure_ascii=False, indent=1, default=float); np.savez(OUTR + "/_paths.npz", m=m, o=o)
