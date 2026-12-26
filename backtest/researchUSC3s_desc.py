# -*- coding: utf-8 -*-
"""USREG-C3s 兩件描述（裁定 seq558 §三、§四；N＋0；⛔ 不改判語、不改規則、不拿來當 C3s 有效的證據）：運氣分布 a、b 與實際成本。
用法：python -m backtest.researchUSC3s_desc <輸出夾> [dry] [--procs 3]。dry＝開高低收換成亂數走勢、French 因子亂數重排、隨機 20 次。

讀法（2026-12-26 13:45 台北寫死並 commit，之後才跑報酬）：
 0 世界檔用 C3s 原件那份（world_20261006_881c86a.npz）；閘：主臂年化、回落要和 resultsUSC/C3s/summary.json 差 ≤ 1e−12。窗 2016-12-30～2026-09-30（看過段）。
 a 每個換股日的進場名單（當月 S&P 500 內 12−1 動能前 10%）整張隨機排序，空槽由前面補；續抱名單（前 20%）、出場、8 槽、成本 0.05% 全照 C3s。
   1,000 次，rng＝default_rng([20261226, 558, r])。百分位＝隨機結果小於 C3s 的比例，年化、比值、回落（越淺越好）各報。
 b C3s 月報酬（月底收盤到月底收盤，2017-01～2026-09，117 個月，成本 0.05% 口徑）減 French RF，對 Mkt−RF、Mom 做最小平方迴歸；
   95% 區間用 Newey-West、落後 3 期、常態 1.96；截距 ×12 報年。French 四份同 B20（commit 94d866b043）。平均月報酬 ×12 拆成 RF、市場、動能、截距四塊。
 c 成本：每筆當作 310 美元的單（固定，不隨權益放大），股數＝310÷進場前一日真原始收盤（可零股）。
   買 ＝ max(0.35, 0.0035×股數)＋0.0002×股數；賣 ＝ 同式＋0.0000206×賣出金額（310×賣價÷買價）。換成占進場金額的比例，買在進場當天扣、賣在出場當天扣。
   下市、斷點出場也照收。買的錢 ＝ min(前一日權益÷8, 現金÷(1＋買費率))。並列原口徑：每一趟只在賣出時收進場金額的 0.05%（不是每邊 0.05%）。
   閘：費率改成「買 0、賣 0.05%」時逐日權益要和 K.book 差 ≤ 1e−12。
"""
import argparse, json, os, sys, tempfile
from multiprocessing import Pool
import numpy as np, pandas as pd
from backtest import researchUSC as K, researchUSC_c3 as C3, researchUSA4 as A4, researchUSREG_b20 as B20

OLDW = os.path.expanduser("~/us_work/a4/world_20261006_881c86a.npz"); G = {}


def ib(usd=310.0):
    def buy(sh): return (max(.35, .0035 * sh) + .0002 * sh) / usd
    def sell(sh, g): return (max(.35, .0035 * sh) + .0002 * sh + .0000206 * usd * g) / usd
    return buy, sell


def cost_book(W, keep, buy, N, t0, t1, fb, fs):
    """K.book 同式，另在買進當天收 fb(股數)、賣出收 fs(股數, 賣價÷買價)，都是占進場金額的比例。"""
    O, CF, V, last, PB = W["O"], W["CF"], W["valid"], W["last"], W["pb"]; RC = G["RC"]; eq = np.ones(len(W["cal"])); cash = 1.0; pos = {}; pend = set(); FB, FS = [], []; paid = 0.0
    def out(j, px):
        nonlocal cash, paid
        u, amt, b, sh = pos.pop(j); pend.discard(j); f = fs(sh, px * u / amt); FS.append(f); paid += amt * f; cash += u * px - amt * f
    for t in range(t0, t1 + 1):
        for j in list(pos):
            if t > pos[j][2] and PB[t, j]: out(j, CF[t - 1, j])
            elif t > last[j]: out(j, CF[last[j], j])
        if t in keep: pend |= set(pos) - set(keep[t]); pend -= set(keep[t])
        for j in sorted(pend):
            if j in pos and V[t, j] and np.isfinite(O[t, j]) and O[t, j] > 0: out(j, O[t, j])
        if t in keep:
            for j in [j for j in buy.get(t, []) if j not in pos][:max(N - len(pos), 0)]:
                o = O[t, j]
                if not (V[t, j] and np.isfinite(o) and o > 0): continue
                sh = 310.0 / RC[t - 1, j]; f = fb(sh); amt = min(eq[t - 1] / N, cash / (1 + f))
                if amt <= 1e-12: break
                cash -= amt * (1 + f); paid += amt * f; FB.append(f); pos[j] = [amt / o, amt, t, sh]
        eq[t] = cash + sum(p[0] * CF[t, j] for j, p in pos.items())
    eq[:t0] = 1.0; eq[t1 + 1:] = eq[t1]
    return eq, FB, FS, paid


def one(r):
    g = np.random.default_rng([20261226, 558, r]); B = {e: [int(x) for x in g.permutation(v)] for e, v in sorted(G["BUY"].items())}
    q = K.metrics(K.book(G["W"], sorted(G["KEEP"]), G["KEEP"], B, 8, G["t0"], G["w1"])["eq"], G["a0"], G["w1"]); return q["年化"], q["回落"], q["比值"]


def nw(y, X, L=3):
    XX = np.linalg.inv(X.T @ X); b = XX @ X.T @ y; u = (y - X @ b)[:, None] * X; S = u.T @ u
    for l in range(1, L + 1): g = u[l:].T @ u[:-l]; S += (1 - l / (L + 1)) * (g + g.T)
    return b, np.sqrt(np.diag(XX @ S @ XX)), 1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("dry", nargs="?"); ap.add_argument("--procs", type=int, default=3); a = ap.parse_args(); dry = a.dry == "dry"; os.makedirs(a.out, exist_ok=True)
    A4.U.ROOT = os.path.expanduser("~/usdata/0b381d96e8_to20261130")          # 只用到 ^SP500TR 與產業表；下面有閘
    d = tempfile.mkdtemp(); os.symlink(OLDW, d + "/world.npz"); keepw = A4.WORK; A4.WORK = d; A4.load_world(); A4.WORK = keepw
    R = K.rworld(); W = R["Wd"]; cal = R["cal"]; w1 = R["w1"]
    if dry:
        g = np.random.default_rng(2); p = 50 * np.exp(np.cumsum(g.normal(0, .02, W["CF"].shape), 0)); W["CF"] = np.where(np.isfinite(W["CF"]), p, np.nan); W["O"] = np.where(np.isfinite(W["O"]), p * np.exp(g.normal(0, .005, p.shape)), np.nan)
    G["RC"] = np.where(np.isfinite(W["RCu"]) & (W["RCu"] > 0), W["RCu"], np.nan); G["RC"] = pd.DataFrame(G["RC"]).ffill().to_numpy()
    S = C3.mom_scores(); t0 = min(e for e, v in S.items() if np.isfinite(v).any()); a0 = t0 - 1; BUY, KEEP, _ = K.rank_tables(S, R["memb"]["只500"]); G.update(W=W, BUY=BUY, KEEP=KEEP, t0=t0, w1=w1, a0=a0)
    base = K.book(W, sorted(KEEP), KEEP, BUY, 8, t0, w1); m0 = K.metrics(base["eq"], a0, w1); bm = K.metrics(R["B"], a0, w1)
    if not dry:
        s = json.load(open(os.path.join(K.OUT, "C3s/summary.json"), encoding="utf-8"))["a 看過段"]; assert max(abs(s[k] - m0[k]) for k in ("年化", "回落")) <= 1e-12, (s["年化"], m0)
        assert max(abs(s["^SP500TR"][k] - bm[k]) for k in ("年化", "回落")) <= 1e-9, (s["^SP500TR"], bm)
    # c 成本
    e0, _, _, _ = cost_book(W, KEEP, BUY, 8, t0, w1, lambda s: 0.0, lambda s, g: .0005); gate = float(np.abs(e0 - base["eq"]).max()); assert gate <= 1e-12, gate
    fb, fs = ib(); e1, FB, FS, _ = cost_book(W, KEEP, BUY, 8, t0, w1, fb, fs); m1 = K.metrics(e1, a0, w1)
    # a 隨機
    n = 20 if dry else 1000
    with Pool(a.procs) as po: Z = np.array(po.map(one, range(n), chunksize=10))
    q = lambda x: {k: float(np.percentile(x, v)) for k, v in (("p5", 5), ("中位", 50), ("p95", 95))}
    A = {"次數": n, "名單檔數中位": float(np.median([len(v) for v in BUY.values()])), "年化": q(Z[:, 0]), "回落": q(Z[:, 1]), "比值": q(Z[:, 2]), "C3s": m0, "C3s百分位": {k: float((Z[:, i] < m0[k]).mean()) for i, k in enumerate(("年化", "回落", "比值"))}, "隨機年化贏^SP500TR的比例": float((Z[:, 0] > bm["年化"]).mean()), "^SP500TR": bm}
    # b 迴歸
    F = B20.load(os.path.expanduser("~/us-stock-data")); ym = cal.strftime("%Y-%m"); me = pd.Series(base["eq"][:w1 + 1]).groupby(np.asarray(ym[:w1 + 1])).last().pct_change().loc["2017-01":"2026-09"]
    ff = F["french_ff3_monthly"].join(F["french_mom_factor_monthly"]).loc["2017-01":"2026-09"]; assert len(me) == len(ff) == 117 and list(me.index) == list(ff.index)
    if dry: ff = ff.sample(frac=1, random_state=3)
    y = me.to_numpy() - ff.rf.to_numpy(); X = np.column_stack([np.ones(117), ff.mkt_rf, ff.mom]); b, se, r2 = nw(y, X); pack = lambda i, k=1: {"值": float(b[i] * k), "95%": [float((b[i] - 1.96 * se[i]) * k), float((b[i] + 1.96 * se[i]) * k)]}
    B = {"月數": 117, "截距_年": pack(0, 12), "市場係數": pack(1), "動能係數": pack(2), "R2": float(r2), "平均月報酬x12": float(me.mean() * 12), "拆解_x12": {"RF": float(ff.rf.mean() * 12), "市場": float(b[1] * ff.mkt_rf.mean() * 12), "動能": float(b[2] * ff.mom.mean() * 12), "截距": float(b[0] * 12)}}
    C = {"原口徑（每趟賣出時收 0.05%）": m0, "IB實際（每筆310美元）": m1, "年化差（點）": (m1["年化"] - m0["年化"]) * 100, "買費率中位": float(np.median(FB)), "賣費率中位": float(np.median(FS)), "買筆數": len(FB), "賣筆數": len(FS), "^SP500TR": bm, "閘_對K.book最大差": gate}
    J = {"件": "USREG-C3s 描述（seq558 §三、§四；N＋0）", "乾跑": dry, "a 運氣分布": A, "b 迴歸": B, "c 實際成本": C}; f = "dry" if dry else "summary"
    json.dump(J, open(f"{a.out}/C3s_desc_{f}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(json.dumps(J, ensure_ascii=False, indent=1))
    if not dry: pd.DataFrame(Z, columns=["年化", "回落", "比值"]).to_csv(f"{a.out}/C3s_luck_1000.csv", index_label="r", encoding="utf-8-sig"); np.savez(os.path.expanduser("~/us_work/c/c3s/desc_eq.npz"), e0=base["eq"], e1=e1, me=me.to_numpy())


if __name__ == "__main__":
    main()
