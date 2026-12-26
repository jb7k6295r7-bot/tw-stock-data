# -*- coding: utf-8 -*-
"""接 researchYLmid：第 70、80、90 日，只看股價以外的狀態，之後到第 120 日還有沒有差（使用者 2026-12-26 追問；⛔ 描述、不判、不計 N）。回測線。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLmid2

═══ 讀法（⭐ 看結果前寫死）═══
 狀態都是第 60 日到觀察日之間的變化：量沒縮（均量 ≥ 前 60 日均量）、外資買超、投信買超、融資增加、400 張大戶增加、股東人數減少、有新營收且最新一期又創高、年增率比第 60 日高。
 結果 ＝ 觀察日收盤到第 120 日收盤的報酬。有／沒有兩組各報筆數、平均、中位、上漲比例；同月 AUC ＋ 洗牌 5,000 次最大值檢定（三個觀察日 × 全部項目一起扣）。缺值的不列入該項。
 搭配：① 前面列給使用者的五項（量沒縮、融資增加、投信買超、大戶增加、營收又創高）符合幾項；五項都有資料的才算。② 全部數值項目丟邏輯迴歸（同 researchYLfeat：懲罰 n/10、只用已結束的筆訓練、2020 起逐年樣本外）。"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import researchYLmid as M
from .researchYLfeat import OUT, mrank, strat

NUM = ["vr", "f", "t", "m", "big4", "ppl", "r0", "yoy", "dyoy"]


def main():
    M.KS = (70, 80, 90); F, _ = M.build(); F.to_csv(f"{OUT}/mid2_rows.csv.gz", index=False); mon = F.x60d.str[:7].to_numpy(); yr = F.x60d.str[:4].astype(int).to_numpy(); n = len(F); rng = np.random.default_rng(20261227); order = np.argsort(mon, kind="stable"); fm = pd.factorize(mon, sort=True)[0]; key = np.argsort(rng.random((5000, n)) + fm, axis=1)
    L, S, mx, J = [], [], np.zeros(5000), {}
    for k in M.KS:
        g = lambda c: F[f"{c}_{k}"] if f"{c}_{k}" in F else pd.Series(np.nan, index=F.index)
        fl = {"量沒縮": (g("vr") >= 1, g("vr")), "外資買超": (g("f") > 0, g("f")), "投信買超": (g("t") > 0, g("t")), "融資增加": (g("m") > 0, g("m")), "400 張大戶增加": (g("big4") > 0, g("big4")), "股東人數減少": (g("ppl") < 0, g("ppl")), "最新營收又創高": (g("r0") == 0, g("r0")), "年增率比第 60 日高": (g("dyoy") > 0, g("dyoy"))}; left = F[f"left{k}"].to_numpy(); y = left > 0; q = np.empty((5000, n), bool); q[:, order] = y[key]
        Bm = np.column_stack([mrank(np.where(v.notna(), b.astype(float), np.nan), mon) for b, v in fl.values()]); ob = strat(Bm, y[None], mon)[0]; pm = strat(Bm, q, mon); mx = np.maximum(mx, np.abs(pm - .5).max(1))
        for j, (nm, (b, v)) in enumerate(fl.items()):
            a, c = (b & v.notna()).to_numpy(), (~b & v.notna()).to_numpy(); st = lambda w: [int(w.sum()), left[w].mean(), np.median(left[w]), y[w].mean()]; L.append([k, nm, *st(a), *st(c), ob[j], float((np.abs(pm[:, j] - .5) >= abs(ob[j] - .5)).mean())])
        five = ["量沒縮", "融資增加", "投信買超", "400 張大戶增加", "最新營收又創高"]; ok = np.all([fl[c][1].notna() for c in five if c != "最新營收又創高"], axis=0); cnt = np.sum([fl[c][0].to_numpy() for c in five], axis=0)
        for lo, hi, nm in ((0, 1, "0～1 項"), (2, 2, "2 項"), (3, 3, "3 項"), (4, 5, "4～5 項")): w = ok & (cnt >= lo) & (cnt <= hi); S.append([k, nm, int(w.sum()), left[w].mean(), np.median(left[w]), y[w].mean()])
        Z = np.column_stack([(g(c).rank(pct=True) - .5).fillna(0) for c in NUM]); xe = pd.to_datetime(F.x60d) + pd.Timedelta(days=92); sc = np.full(n, np.nan)
        for Y in range(2020, 2027):
            tr, te = (xe < pd.Timestamp(f"{Y}-01-01")).to_numpy(), yr == Y; A = np.c_[np.ones(tr.sum()), Z[tr]]; w = np.zeros(A.shape[1]); lam = np.r_[1e-6, np.full(Z.shape[1], tr.sum() / 10)]
            for _ in range(50): p = 1 / (1 + np.exp(-A @ w)); w = w - np.linalg.solve(A.T @ (A * (p * (1 - p))[:, None]) + np.diag(lam), A.T @ (p - y[tr]) + lam * w)
            sc[te] = Z[te] @ w[1:]
        t = np.isfinite(sc); mt, yt = mon[t], y[t]; ot = np.argsort(mt, kind="stable"); qq = np.empty((2000, t.sum()), bool); qq[:, ot] = yt[np.argsort(rng.random((2000, t.sum())) + pd.factorize(mt, sort=True)[0], axis=1)]; R = mrank(sc[t], mt)[:, None]; pn = strat(R, qq, mt)[:, 0]; th = pd.Series(sc[t]).groupby(mt).rank(pct=True).to_numpy() > .5
        J[k] = {"筆": int(t.sum()), "同月AUC": float(strat(R, yt[None], mt)[0, 0]), "洗牌95%": [float(v) for v in np.percentile(pn, [2.5, 97.5])], "看好半": [float(yt[th].mean()), float(left[t][th].mean())], "看壞半": [float(yt[~th].mean()), float(left[t][~th].mean())]}
    T = pd.DataFrame(L, columns=["觀察日", "狀態", "有_筆", "有_平均", "有_中位", "有_漲比", "沒有_筆", "沒有_平均", "沒有_中位", "沒有_漲比", "同月AUC", "單項p"]); T["最大值p"] = [float((mx >= abs(a - .5)).mean()) for a in T["同月AUC"]]; S = pd.DataFrame(S, columns=["觀察日", "符合", "筆", "平均", "中位", "漲比"]); T.to_csv(f"{OUT}/mid2_table.csv", index=False); S.to_csv(f"{OUT}/mid2_score.csv", index=False); json.dump(J, open(f"{OUT}/mid2_combo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.unicode.east_asian_width", True); print(T.round(3).to_string(index=False)); print(S.round(3).to_string(index=False)); print(json.dumps(J, ensure_ascii=False))


if __name__ == "__main__":
    main()
