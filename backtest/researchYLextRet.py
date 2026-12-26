# -*- coding: utf-8 -*-
"""營量 v1「到期看新營收續抱」——第二步：報酬（台股 seq604 甲＋seq606 §二；裁定 seq562 核、seq563 §三 核次數表與三個讀法；N_組合 ＋1）。回測線，2026-12-26。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLextRet [--procs 3]

═══ 落地讀法（⛔ 跑報酬前寫死）═══
 ① 改版訊號 ＝ researchYLext.extend（次數表那支，不另寫）；引擎、排序、成本同 resultsSlip「現實版＋C5 低消 20 元」營量 v1。對帳閘：原版年化、回落逐位元等於 seeds_main 那一列；改版買進筆數 ＝ counts.json。
 ② 隨機續抱臂：每一筆訊號各自以 q（第 60 日所在年的實際續抱比例，counts.csv）決定續抱；抽中的延長方式與改版相同（沒滿 120 根抱到資料尾、61～120 日有硬斷點照第 60 日賣）；第 60 日在 2026 之後的用 2026 的 q。
    1,000 次，rng ＝ default_rng([20261226, i])，一次抽滿全部訊號列。
 ③ 主判（登錄第四節）：改版年化 ＞ 原版，且 年化÷|最大回落| ≥ 原版，且（改版−原版）＞ 隨機臂（隨機−原版）的 95% 分位 ⇒「變好（暫定）」；前兩條過、第三條沒過 ⇒「形式變好（隨機續抱也做得到）」；其他照實寫。只用主窗判，2022 起並報。
 ④ 單筆層：r2 ＝ 第 60 日收盤到第 120 日收盤的還原報酬 ＝ (1＋g_120)÷(1＋g_60)−1（到資料尾者用資料尾），不扣成本（續抱本來就少一次買賣）。
    續抱那批 ＝ 改版實際持有、第 60 日在主窗內、標記續抱者。對照 ＝ 1,000 次隨機臂裡實際持有且被抽中續抱者。同一個「第 60 日所在月」內相減成月差，月差再平均（每月等權）；
    兩種區間：月分群（月差的簡單標準誤）與 Newey-West 落後 3 個月；另報每筆等權的平均。
 ⑤ 照賣那批 ＝ 改版實際持有、沒續抱者；它的第 61～120 日報酬只描述（算不出第 120 根的不算、計數）。
 ⑥ +40% 命中 ＝ 實際出場時扣成本後 ≥ +40%；續抱那批另報「若第 60 日就賣」的命中。
"""
from __future__ import annotations

import argparse
import json
import os
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import research11 as R
from . import researchSlip as S
from .researchC19 import nw
from .researchYLext import OUT, extend
from .researchYLKpick import ARM, SPEC, stats

_L: dict = {}


def sim(sig):
    G = S._G; sg, op, cost, kw = S.arm_inputs(13, SPEC, sig, G["X"], G["closes"], G["opens"]); au = []; R.COST = cost
    try:
        o = R.simulate_mtm(sg, "H60", 20, np.random.default_rng(S.CELLS[13]["seed0"]), G["closes"], op, G["NP"], d_max=None, pick="relvol", queue_days=0, return_equity=True, audit=au, **kw)
    finally:
        R.COST = S.BASE_COST
    return stats(o)[0], au, cost


def held(au, x60):
    return [(a["t"], a["sid"]) for a in au if a["side"] == "buy" and x60[(a["t"], a["sid"])] <= S._G["w1"]]


def nets(au, cost):
    op, res = {}, {}
    for a in au:
        if a["side"] == "buy":
            op[a["sid"]] = a
        else:
            b = op.pop(a["sid"]); res[(b["t"], a["sid"])] = a["amt"] / b["amt"] - 1 - cost
    return res


def draw(i):
    L = _L; s = L["s0"].copy(); pick = np.random.default_rng([20261226, i]).random(len(s)) < L["q"]; use = pick & L["can"]
    s.loc[use, "xpos_H60"] = L["xx"][use]; s.loc[use, "g_H60"] = L["gx"][use]
    st, au, _ = sim(s); P = dict(zip(L["key"], use)); acc = {}
    for k in held(au, L["x60"]):
        if P[k]:
            m = L["mon"][k]; a = acc.setdefault(m, [0, 0.0]); a[0] += 1; a[1] += L["r2"][k]
    return {"i": i, **st, "買進": sum(a["side"] == "buy" for a in au), "續抱": sum(v[0] for v in acc.values())}, acc


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--procs", type=int, default=3); ap.add_argument("--draws", type=int, default=1000); a = ap.parse_args(); t0 = time.time()
    S.setup("main", a); G = S._G; cal, w1 = G["cal"], G["w1"]; s0 = G["SIG"][13].reset_index(drop=True); s1, T = extend(s0, cal, G["closes"], G["opens"])
    # 「全部都續抱」的延長版：借 extend 的同一段程式，把條件換成一律成立
    from . import researchYLext as E
    f0 = E.flags; E.flags = lambda sig, c: [("創高", "")] * len(sig)
    try:
        sa, Ta = extend(s0, cal, G["closes"], G["opens"])
    finally:
        E.flags = f0
    can = Ta["tag"].str.startswith("續抱").to_numpy(); key = list(zip(s0["entry_pos"].astype(int), s0["sid"])); C = pd.read_csv(os.path.join(OUT, "counts.csv")); C = C[C["年"] != "合計"]; q = dict(zip(C["年"].astype(int), C["續抱比例"]))
    x60 = T["x60"].to_numpy(int); yr = np.array([min(int(cal[x].year), 2026) if x >= 0 else 2026 for x in x60]); r2 = (1 + sa["g_H60"].to_numpy(float)) / (1 + s0["g_H60"].to_numpy(float)) - 1
    _L.update(s0=s0, xx=sa["xpos_H60"].to_numpy(int), gx=sa["g_H60"].to_numpy(float), can=can, q=np.array([q[y] for y in yr]), key=key, x60=dict(zip(key, x60)), mon={k: str(cal[x])[:7] for k, x in zip(key, x60)}, r2=dict(zip(key, np.where(can, r2, np.nan))))
    st0, au0, cost = sim(s0); st1, au1, _ = sim(s1); ref = pd.read_csv(os.path.join(S.OUT, "seeds_main.csv.gz"), float_precision="round_trip"); ref = ref[(ref["arm"] == ARM) & (ref["cell"] == 13) & (ref["r"] == 0)].iloc[0]
    CJ = json.load(open(os.path.join(OUT, "counts.json"), encoding="utf-8")); n0, n1 = (sum(x["side"] == "buy" for x in z) for z in (au0, au1))
    if repr(st0["主窗_年化"]) != repr(float(ref["cagr"])) or repr(st0["主窗_回落"]) != repr(float(ref["mdd"])) or (n0, n1) != (CJ["原版買進"], CJ["改版買進"]):
        raise SystemExit(f"⛔ 對帳閘不過：{st0} {n0} {n1}")
    print("[閘] 原版逐位元相同、買進筆數相同", f"{time.time() - t0:.0f}s", flush=True)
    with Pool(a.procs) as p:
        res = p.map(draw, range(a.draws), chunksize=10)
    D = pd.DataFrame([r for r, _ in res]); acc = {}
    for _, x in res:
        for m, (n, v) in x.items():
            z = acc.setdefault(m, [0, 0.0]); z[0] += n; z[1] += v
    ver = {}
    for w in ("主窗", "2022起"):
        c0, m0, c1, m1 = st0[f"{w}_年化"], st0[f"{w}_回落"], st1[f"{w}_年化"], st1[f"{w}_回落"]; d = D[f"{w}_年化"] - c0; k = (c1 > c0, c1 / -m1 >= c0 / -m0, c1 - c0 > np.percentile(d, 95))
        ver[w] = {"原版": [c0, m0, c0 / -m0], "改版": [c1, m1, c1 / -m1], "年化差": c1 - c0, "隨機臂年化差 5/50/95%": [float(v) for v in np.percentile(d, [5, 50, 95])], "改版差在隨機臂的百分位": float((d < c1 - c0).mean() * 100), "隨機臂比原版好的比例": float((d > 0).mean()), "三條": [bool(v) for v in k],
                  "語": "變好（暫定）" if all(k) else ("形式變好（隨機續抱也做得到）" if k[0] and k[1] else "沒有變好")}
    tag = dict(zip(key, T["tag"])); H = held(au1, _L["x60"]); ext = [k for k in H if tag[k].startswith("續抱")]; sold = [k for k in H if not tag[k].startswith("續抱")]; N1 = nets(au1, cost); g60 = dict(zip(key, s0["g_H60"]))
    e = pd.DataFrame({"m": [_L["mon"][k] for k in ext], "r2": [_L["r2"][k] for k in ext]}); mm = e.groupby("m")["r2"].mean(); miss = [m for m in mm.index if m not in acc]; dm = pd.Series({m: mm[m] - acc[m][1] / acc[m][0] for m in mm.index if m in acc}).sort_index()
    se = dm.std(ddof=1) / np.sqrt(len(dm)); so = np.array([_L["r2"][k] for k in sold]); so1 = so[np.isfinite(so)]; qs = lambda v: {"筆": len(v), "平均": float(np.mean(v)), **{f"{p}%": float(np.percentile(v, p)) for p in (10, 25, 50, 75, 90)}, "正報酬比例": float(np.mean(np.asarray(v) > 0))}
    one = {"續抱那批 第61～120日": qs(e["r2"].to_numpy()), "照賣那批 第61～120日": {**qs(so1), "算不出": int(len(so) - len(so1))}, "隨機臂續抱 平均": float(sum(v[1] for v in acc.values()) / sum(v[0] for v in acc.values())),
           "月差": {"月數": len(dm), "平均": float(dm.mean()), "月分群95%": [float(dm.mean() - 1.96 * se), float(dm.mean() + 1.96 * se)], "NW落後3": nw(dm.to_numpy(), 3), "隨機臂沒有的月": miss},
           "+40%命中": {"續抱那批 第120日": float(np.mean([N1[k] >= .4 for k in ext if k in N1])), "續抱那批 若第60日賣": float(np.mean([g60[k] - cost >= .4 for k in ext])), "照賣那批": float(np.mean([N1[k] >= .4 for k in sold if k in N1])), "原版全部": float(np.mean([v >= .4 for k, v in nets(au0, cost).items() if _L["x60"][k] <= w1]))}, "還沒出場而不算的續抱筆": sum(k not in N1 for k in ext)}
    O = {"登錄": "seq604 甲 f41166109b7152d5＋seq606 eb1e74df3e0f4b1a；seq563；N_組合 ＋1", "組合層": ver, "單筆層": one, "買進": [n0, n1, float(D["買進"].median())], "隨機臂續抱筆數中位": float(D["續抱"].median()), "draws": a.draws}
    json.dump(O, open(os.path.join(OUT, "returns.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); D.to_csv(os.path.join(OUT, "draws.csv.gz"), index=False, float_format="%.17g"); dm.rename("月差").to_csv(os.path.join(OUT, "month_diff.csv"))
    pd.DataFrame({"sid": [k[1] for k in H], "買進日": [str(cal[k[0]].date()) for k in H], "續抱": [k in set(ext) for k in H], "r60": [g60[k] for k in H], "r61_120": [_L["r2"][k] for k in H], "淨報酬": [N1.get(k, np.nan) for k in H]}).to_csv(os.path.join(OUT, "trades.csv"), index=False)
    print(json.dumps(O, ensure_ascii=False, indent=1)); print(f"[完] {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
