# -*- coding: utf-8 -*-
"""USREG-B19（登錄 seq1 sha 0ca8f35f1d99c535；裁定 seq554、seq555）報酬。
用法：python <本檔> <us commit> <世界檔夾> <輸出夾> <item202.csv> <sic.csv> [dry]。dry＝每檔換成亂數價（只檢查程式）。
讀法（看任何報酬前寫死；檔案定稿 2026-12-25 03:34，乾跑 03:36、正式結果 03:39。原寫 04:00 是估寫的，已更正）：
 事件與標籤＝researchUSREG_b19_freq.py（SIC 版；OZK、SBNY、CADE、FRC 查不到 SIC，手動算銀行）。
 進場：訊號次一交易日開盤；那天沒有有效 K 棒 ⇒ 不進（件數報）。出場：進場日後第 H 個交易日開盤（沒有 K 棒 ⇒ 下一個有的；已停止交易 ⇒ 最後一個有效收盤）。
 超額＝個股開盤到開盤 − ^SP500TR（前一日收盤到前一日收盤；指數沒有含息開盤）。出場日晚於 2026-09-30 ⇒ 該持有期不計；持有中跨斷點 ⇒ 不計；件數都報。甲不扣成本。
 甲 95% CI：月分群穩健（researchUSC.clus_mean；差值用同式影響函數）。另附月分群自助 4,000 次（種子 5）對照。
 ③ 主讀法照字面（seq555）：財報當天／次日、找不到 2.02、反應算不出都歸「不成立」；②判不出來的不進甲2。排除「財報當天／次日」版只描述。
 乙：8 格、每格＝開盤時權益÷8（現金不夠就用剩下的）、先賣後買、已持有的不重買、滿了不換、候選抽籤（default_rng(種子) 0～199）；空位現金用前一日 DTB3÷360×日曆天；每邊 0.05%。
 期間：第一個可判日收盤～2026-09-30。判定用年化中位（第 100 小）那顆種子的年化與回落對 ^SP500TR（researchUSC.label：年化較高且年化÷|回落| 不低於 ⇒ 合格；只有年化 ⇒ 另列）；另報 200 顆裡合格的比例。
 假訊號、描述臂照登錄；d 臂＝收盤 ≤ 進場後最高收盤×0.85 ⇒ 次日開盤賣一半（一次）。"""
import os, sys, runpy, json
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.expanduser("~/tw-p17"))
DRY = "dry" in sys.argv; A = [a for a in sys.argv[1:] if a != "dry"]; OUT = A[2]; H0 = 60; HS = (20, 60, 120, 240); NP = 3
HERE = os.path.dirname(os.path.abspath(__file__)); FQ = HERE + "/researchUSREG_b19_freq.py"
def load():
    sys.argv = [FQ, A[0], A[1], OUT + "/_f", A[3], A[4]]; so = sys.stdout; sys.stdout = open(os.devnull, "w")
    try: g = runpy.run_path(FQ)
    finally: sys.stdout = so
    return g
def prep():
    g = load(); W = g["Wd"]; ds = g["ds"]; F = W["CF"].copy(); O = W["O"].copy(); ok = g["ok"]; B = g["B"].copy(); n, m = F.shape
    if DRY:
        r = np.random.default_rng(7); c = np.exp(np.cumsum(r.normal(.0004, .02, (n, m)), 0)); O = c * np.exp(r.normal(0, .005, (n, m))); F = np.where(np.isfinite(F), c, np.nan); B = np.exp(np.cumsum(r.normal(.0004, .01, n)))
    z = int(np.searchsorted(ds, "2026-09-30")); last = W["last"]; cpb = np.cumsum(W["pb"], 0)
    nxt = np.full((n + 1, m), n, int)
    for t in range(n - 1, -1, -1): nxt[t] = np.where(ok[t], t, nxt[t + 1])
    X = {}
    for h in HS:
        E = np.full((n, m), np.nan)                                       # E[e]：第 e 日開盤進、抱 h 日的超額
        for e in range(1, z - h + 1):
            x = nxt[e + h]; dead = x >= n; xx = np.where(dead, np.minimum(last, n - 1), x); j = np.arange(m); p = np.where(dead, F[xx, j], O[np.minimum(xx, n - 1), j]); good = ok[e] & (xx <= z) & (xx > e) & (cpb[np.minimum(xx, n - 1), j] == cpb[e]); bx = np.where(dead, B[xx], B[xx - 1]); E[e] = np.where(good, p / O[e] - bx / B[e - 1], np.nan)
        X[h] = E
    return g, ds, F, O, ok, B, z, last, cpb, X
def cm(x, mon):
    x = np.asarray(x, float); u = np.isfinite(x); x, mon = x[u], np.asarray(mon)[u]; mu = x.mean(); s = pd.Series(x - mu).groupby(mon).sum(); se = np.sqrt((s ** 2).sum()) / len(x); return dict(件數=len(x), 月數=len(s), 平均=mu, lo=mu - 1.96 * se, hi=mu + 1.96 * se)
def df(x, y, mon):
    x = np.asarray(x, float); u = np.isfinite(x); x, y, mon = x[u], np.asarray(y, bool)[u], np.asarray(mon)[u]; a, b = x[y].mean(), x[~y].mean(); q = np.where(y, (x - a) / y.sum(), -(x - b) / (~y).sum()); se = np.sqrt((pd.Series(q).groupby(mon).sum() ** 2).sum()); return dict(成立件數=int(y.sum()), 不成立件數=int((~y).sum()), 成立平均=a, 不成立平均=b, 差=a - b, lo=a - b - 1.96 * se, hi=a - b + 1.96 * se, 月數=int(min(len(set(mon[y])), len(set(mon[~y])))))
def say(m, lo, hi, small): return "樣本不足" if small else "有" if lo > 0 else "反而較差" if hi < 0 else "看不出"
def boot(x, y, mon, R=4000):
    x = np.asarray(x, float); u = np.isfinite(x); x, mon = x[u], np.asarray(mon)[u]; y = np.ones(len(x), bool) if y is None else np.asarray(y, bool)[u]; k, ix = np.unique(mon, return_inverse=True); M = np.stack([np.bincount(ix, v, len(k)) for v in (x * y, y * 1., x * ~y, ~y * 1.)], 1); r = np.random.default_rng(5); s = M[r.integers(0, len(k), (R, len(k)))].sum(1); d = s[:, 0] / s[:, 1] - (s[:, 2] / s[:, 3] if (~y).any() else 0); return np.quantile(d, [.025, .975])
# ---- 組合
def sim(cand, h, seed, half=False, K=8, need=None):
    """cand：{進場日: [股票欄]}；need：{進場日: 檔數}＝隨機臂只買這麼多檔。回傳權益（a 起逐日收盤）、每天買幾檔"""
    F, O, ok, last, a, z, TB, DD = (P[k] for k in ("F", "O", "ok", "last", "a", "z", "TB", "DD")); rg = np.random.default_rng(seed); cash = 1.0; pos = {}; eq = np.empty(z - a + 1); eq[0] = 1.0; c = .0005; got = {}; full = 0
    for t in range(a + 1, z + 1):
        cash *= 1 + TB[t - 1] / 100 * DD[t] / 360
        for j in list(pos):
            sh, due, pk, hv = pos[j]
            if t > last[j]: cash += sh * F[t, j] * (1 - c); del pos[j]; continue
            if not ok[t, j]: continue
            if t >= due: cash += sh * O[t, j] * (1 - c); del pos[j]
            elif hv == 1: cash += sh / 2 * O[t, j] * (1 - c); pos[j][0] = sh / 2; pos[j][3] = 2
        C_ = cand.get(t)
        if C_ is not None and len(C_):
            C_ = [j for j in C_ if j not in pos and ok[t, j]]; free = K - len(pos)
            if need is not None: free = min(free, need.get(t, 0))
            full += max(0, len(C_) - free)
            if free > 0 and C_:
                pick = [C_[i] for i in rg.permutation(len(C_))[:free]]; E = cash + sum(v[0] * (O[t, j] if ok[t, j] else F[t, j]) for j, v in pos.items()); got[t] = len(pick)
                for j in pick:
                    amt = min(E / K, cash)
                    if amt <= 1e-9: continue
                    cash -= amt; pos[j] = [amt * (1 - c) / O[t, j], t + h, F[t, j], 0]
        v = cash
        for j, p in pos.items():
            f = F[t, j]; v += p[0] * f
            if half and p[3] == 0:
                p[2] = max(p[2], f)
                if f <= p[2] * .85 * (1 + 1e-9): p[3] = 1
        eq[t - a] = v
    return eq, got, full
def met(eq): y = P["yrs"]; c = eq[-1] ** (1 / y) - 1; m = (eq / np.maximum.accumulate(eq) - 1).min(); return c, m, c / -m
def _one(a): e, g, f = sim(*a); return met(e) + (f, sum(g.values()), g if a[1] == H0 else None)
def runs(cand, h, half=False, seeds=range(200), need=None):
    with Pool(NP) as p: return p.map(_one, [(cand, h, s, half, 8, need) for s in seeds], chunksize=10)
def summ(R):
    a = np.array([r[:3] for r in R]); k = int(np.argsort(a[:, 0], kind="stable")[99]); b = P["bm"]; lab = [K.label(x[0], x[1], b[0], b[1]) for x in a]; return dict(年化=a[k, 0], 回落=a[k, 1], 比值=a[k, 2], 判=lab[k], 年化p5=np.quantile(a[:, 0], .05), 年化p95=np.quantile(a[:, 0], .95), 比值p5=np.quantile(a[:, 2], .05), 比值p95=np.quantile(a[:, 2], .95), 合格種子比例=np.mean([x == "合格" for x in lab]), 年化勝大盤種子比例=float((a[:, 0] > b[0]).mean()), 買進次數=R[k][4], 滿格放棄次數=R[k][3]), k
if __name__ == "__main__":
    os.makedirs(OUT + "/_f", exist_ok=True); g, ds, F, O, ok, B, z, last, cpb, X = prep(); K = g["K"]; E = g["E"].copy(); tick = g["tick"]; ix = {t: j for j, t in enumerate(tick)}; di = {d: i for i, d in enumerate(ds)}; E["t"] = E.日期.map(di); E["j"] = E.代號.map(ix); E["e"] = E.t + 1; ent = ok[E.e, E.j]; E["y2"] = E["②"].eq(True); E["y3"] = E["③"].eq(True); ok2 = (E["②狀態"] == "可判").to_numpy(); ann = (E["③狀態"] == "公布當下，已失效").to_numpy(); mon = E.月.to_numpy(); TECH = E.產業.isin(["Information Technology", "Industrials", "Communication Services"]).to_numpy(); J1, Y1 = [], {}; a = int(np.flatnonzero(g["J"].any(1))[0])
    rep = {"事件": len(E), "次日沒有K棒不進": int((~ent).sum()), "起點": ds[a], "終點": ds[z]}
    for h in HS: E[f"x{h}"] = X[h][E.e, E.j]; rep[f"抱{h}日不計件數"] = {"出場晚於窗尾": int((E.e + h > z).sum()), "其他（斷點、停止交易晚於窗尾）": int((ent & (E.e + h <= z).to_numpy() & ~np.isfinite(E[f"x{h}"])).sum())}
    SUB = {"全部": np.ones(len(E), bool), "只SP500": (E.指數 == "500").to_numpy(), "只SP400": (E.指數 == "400").to_numpy(), "科技工業通訊": TECH, "2016～2020": (E.年 <= "2020").to_numpy(), "2021～2026": (E.年 >= "2021").to_numpy()}
    for nm, u in SUB.items():
        for h in HS:
            x = E[f"x{h}"].to_numpy(); r = cm(x[u], mon[u]); J1.append(dict(題="甲1", 範圍=nm, 持有=h, **r, 判=say(0, r["lo"], r["hi"], r["月數"] < 24 or r["件數"] < 200)))
            for q, w in (("甲2", (ok2, E.y2.to_numpy())), ("甲3", (np.ones(len(E), bool), E.y3.to_numpy())), ("甲3描述：排除財報當天次日", (~ann, E.y3.to_numpy())), ("描述c：②③都成立 對 其他", (ok2, (E.y2 & E.y3).to_numpy()))):
                v = u & w[0]; r = df(x[v], w[1][v], mon[v]); J1.append(dict(題=q, 範圍=nm, 持有=h, **r, 判=say(0, r["lo"], r["hi"], r["月數"] < 24 or min(r["成立件數"], r["不成立件數"]) < 200)))
    J1 = pd.DataFrame(J1); x = E.x60.to_numpy(); rep["自助CI對照"] = {"甲1": boot(x, None, mon).tolist(), "甲2": boot(x[ok2], E.y2.to_numpy()[ok2], mon[ok2]).tolist(), "甲3": boot(x, E.y3.to_numpy(), mon).tolist()}
    rep["不重疊窗數（交易日÷持有）"] = {h: round((E.e.max() - E.e.min()) / h, 1) for h in HS}
    # 假訊號 甲
    rg = np.random.default_rng(5); fin = np.isfinite(x)
    def shuf(y, u):
        u = u & fin; xx, yy, mm = x[u], y[u], mon[u]; o = np.argsort(mm, kind="stable"); xx, yy, mm = xx[o], yy[o], pd.factorize(mm[o])[0]; r0 = xx[yy].mean() - xx[~yy].mean(); d = []
        for _ in range(1000): p = np.lexsort((rg.random(len(mm)), mm)); q = yy[p]; d.append(xx[q].mean() - xx[~q].mean())
        return r0, float(100 * (np.array(d) < r0).mean()), np.quantile(d, [.05, .5, .95]).tolist()
    rep["假訊號_甲2（差、百分位、5/50/95）"] = shuf(E.y2.to_numpy(), ok2); rep["假訊號_甲3"] = shuf(E.y3.to_numpy(), np.ones(len(E), bool))
    yr = np.array([d[:4] for d in ds]); X1 = np.vstack([X[60][1:], np.full((1, F.shape[1]), np.nan)]); pools = {}; JJ = g["J"] & np.isfinite(X1)
    for j, y in set(zip(E.j, E.年)): pools[(j, y)] = X1[JJ[:, j] & (yr == y) & (np.arange(len(ds)) >= g["w0"]) & (np.arange(len(ds)) < g["w1"]), j]
    sm = np.zeros(1000); cnt = 0
    for j, y in zip(E.j[fin], E.年[fin]): p = pools[(j, y)]; sm += p[rg.integers(0, len(p), 1000)]; cnt += 1
    rep["假訊號_甲1（同檔同年隨機日）"] = dict(真=float(x[fin].mean()), 百分位=float(100 * (sm / cnt < x[fin].mean()).mean()), 分佈=np.quantile(sm / cnt, [.05, .5, .95]).tolist())
    # b：①成立期間才轉成立
    QK = {}; [QK.setdefault(k[1], []).append(k) for k in g["QD"]]; R3 = []; XX = g["X"]; dn = g["dn"]; lab, lab3, m5 = g["label"], g["lab3"], g["m5"]
    for q in ("②", "③"):
        S = []
        for j in range(F.shape[1]):
            if not XX[g["w0"]:g["w1"], j].any(): continue
            ts = set()
            for gg in (5, 4):
                for (G_, tk, ck), v in [(k, g["QD"][k]) for k in QK.get(tick[j], [])]:
                    if G_ != gg: continue
                    if q == "②": ts |= {int(np.searchsorted(ds, f, side="right")) for f in v[0]}
                    else: ts |= {p + 2 for p, _ in g["reacts"](gg, j, ck)}
            lt = -999
            for t in sorted(ts):
                if not g["w0"] < t < g["w1"] or not (XX[t, j] and XX[t - 1, j]) or t - lt <= 60: continue
                if g["fin"](j, t)[2]: continue
                f = lab if q == "②" else lab3
                if f(j, t)[0] is not None and f(j, t)[0] and not f(j, t - 1)[0]: S.append((ds[t][:7], t + 1, j)); lt = t
        for h in HS: v = np.array([X[h][e, j] for _, e, j in S]); r = cm(v, [s[0] for s in S]); R3.append(dict(題=f"描述b：①期間才轉成立的{q}", 持有=h, **r))
    # 乙
    TBs = pd.to_numeric(pd.read_csv(g["A4"].U.ROOT + "/data/macro/fred_DTB3.csv", dtype=str).set_index("date").value, errors="coerce").dropna(); TBv = TBs.reindex(sorted(set(TBs.index) | set(ds))).ffill().loc[ds].to_numpy(); DD = np.r_[0, np.diff(dn)]
    P = dict(F=F, O=O, ok=ok, last=last, a=a, z=z, TB=TBv, DD=DD, yrs=(dn[z] - dn[a]) / 365.25); P["bm"] = met(B[a:z + 1] / B[a]); rep["大盤"] = P["bm"]
    def cd(u): d = {}; [d.setdefault(int(e), []).append(int(j)) for e, j in zip(E.e[u], E.j[u])]; return d
    U = {"①": np.ones(len(E), bool), "②": E.y2.to_numpy(), "③": E.y3.to_numpy()}; Y = []; NF = {}
    for q, u in U.items():
        for h in HS: R = runs(cd(u), h); s, k = summ(R); Y.append(dict(組合=q, 臂="主" if h == 60 else "描述", 持有=h, **s)); Y1[q] = R[k][5] if h == 60 else Y1.get(q)
        for nm, uu, kw in (("d 回檔15%賣一半", u, dict(half=True)), ("e 科技工業通訊", u & TECH, {}), ("a 只SP500", u & SUB["只SP500"], {}), ("a 只SP400", u & SUB["只SP400"], {})): s, _ = summ(runs(cd(uu), 60, **kw)); Y.append(dict(組合=q, 臂=nm, 持有=60, **s))
    s, _ = summ(runs(cd(U["②"] & U["③"]), 60)); Y.append(dict(組合="②③都成立", 臂="c", 持有=60, **s))
    elig = {}
    for t in range(g["w0"], g["w1"]): js = np.flatnonzero(g["J"][t] & ok[t + 1]); elig[t + 1] = [int(j) for j in js if (NF.setdefault((j, yr[t]), not g["fin"](j, t)[2]))]
    for q in U: R = runs(elig, 60, need=Y1[q]); v = np.array([r[:3] for r in R]); m0 = [y for y in Y if y["組合"] == q and y["臂"] == "主"][0]; rep[f"假訊號_乙{q}"] = dict(年化分佈=np.quantile(v[:, 0], [.05, .5, .95]).tolist(), 年化百分位=float(100 * (v[:, 0] < m0["年化"]).mean()), 比值百分位=float(100 * (v[:, 2] < m0["比值"]).mean()), 隨機平均買進=float(np.mean([r[4] for r in R])))
    Y = pd.DataFrame(Y); R3 = pd.DataFrame(R3); pd.set_option("display.width", 260, "display.max_columns", 40, "display.max_rows", 300)
    J1.round(6).to_csv(OUT + "/B19_jia.csv", index=False, encoding="utf-8-sig"); Y.round(6).to_csv(OUT + "/B19_yi.csv", index=False, encoding="utf-8-sig"); R3.round(6).to_csv(OUT + "/B19_b.csv", index=False, encoding="utf-8-sig"); json.dump(rep, open(OUT + "/B19_rep.json", "w"), ensure_ascii=False, indent=1, default=float); E.to_pickle(OUT + "/_f/E.pkl")
    print("乾跑（亂數價）" if DRY else "正式"); print(json.dumps(rep, ensure_ascii=False, indent=1, default=float)); print(J1.round(4).to_string()); print(R3.round(4).to_string()); print(Y.round(4).to_string())
