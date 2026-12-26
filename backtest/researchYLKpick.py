# -*- coding: utf-8 -*-
"""營量／營飆「只跟幾檔」描述件（台股策略線 seq603＋seq606 sha eb1e74df3e0f4b1a；裁定 seq561、seq562 核；N＋0、⛔ 沒有合格判語）。回測線，2026-12-26。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLKpick [--procs 4] [--draws 1000]

做法（登錄寫死）：K＝同時最多持有幾檔（營量 5／10／20、營飆 3／5／10，末格＝原版）；每筆＝前一日權益 ÷ K（引擎原式）、滿了跳過；
  原版每一筆買進各自以 p＝K÷原檔數 決定跟不跟；1,000 次、種子 20261226；版本＝resultsSlip「現實版＋C5 低消 20 元」。
═══ 落地讀法（⛔ 看任何報酬前寫死並 commit）═══
 ① 原版買進明細 ＝ 該版引擎 audit 的 buy 列（營量 r＝0；營飆 200 顆各一份，每次重抽先以同一個 rng 抽 1 顆再抽跟不跟）。
 ② 「同一買進日一起抽」＝ 同一天的幾筆在同一步抽、各筆獨立（⛔ 不是整天全跟或全不跟）。
 ③ 跟到的筆丟回同一支引擎、n_slots＝K；同一天超過空位時：營量照原版 relvol 大者先，營飆照原版那一顆的買進先後。
    ⚠ 12-26 首跑對帳閘不過（營飆 200 顆權益最大差 7.4%，營量逐位元相同），停下查：原寫法讓營飆同日幾筆重新抽先後，
      而現金不夠時最後一筆只拿到剩下的錢 ⇒ 先後不同金額就不同。改成沿用原版先後。改的時候只看過閘的差，⛔ 沒有看過任何 K 的報酬。
 ④ 成本照實隨每筆金額變：衝擊 Q＝50 萬÷K；零股低消的每筆 A＝原版 A×原檔數÷K（總資金不變）。
    ⇒ K 小於原檔數時每筆 ≥ 25,000 元，20 元低消不超過 0.1425% ⇒ 低消多出來的成本是 0；seq603 的「每份 2 萬基準」對這幾格結果相同。
 ⑤ 對帳閘：K＝原檔數（p＝100%）逐日權益要等於原版；同日加總順序造成的浮點尾差（相對 ≤1e-9）視為相等並照報。不過 ⇒ 停。
 ⑥ 年化／回落窗 ＝ 主窗 2017-03-02～2026-08-24；另報 2022-01-03～2026-08-24（同一條權益的子窗）。還沒有持股的日子算現金。
 ⑦ 大盤報酬指數 ＝ data/history/market_tri.csv（釘 TRI_SHA）；0050 不進表。「年化÷回落不輸」＝ ≥；「贏」＝ 年化 ＞。
 ⑧ 大贏家 ＝ 賣出那天扣成本後報酬 ≥ +40%（引擎 gross − 成本率）；按【買進年】歸年；2017（3 月起）、2026（到 8 月）不是整年，照列並註明。
    整年都沒有的年數 ＝ 該次重抽裡沒有任何一筆大贏家的年數（分母 ＝ 原版有買進的年）。
輸出 backtest/resultsYLKpick/
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import research11 as R
from . import research13 as R13
from . import researchSlip as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultsYLKpick")
ARM = "現實版＋C5 低消 20 元"
SPEC = dict(S.ARMS)[ARM]
KS = {13: (5, 10, 20), 1: (3, 5, 10)}
SEED = 20261226
TRI_SHA = "430a27617b"
WIN = 0.40
Q = (5, 25, 50, 75, 95)
_L: dict = {}


def inputs_k(cell, K):
    """同 S.arm_inputs，但 N＝K、A＝A0×N0÷K（④）。"""
    old = S.CELLS[cell]
    S.CELLS[cell] = {**old, "N": K, "A": old["A"] * old["N"] / K}
    try:
        return S.arm_inputs(cell, SPEC, S._G["SIG"][cell], S._G["X"], S._G["closes"], S._G["opens"])
    finally:
        S.CELLS[cell] = old


def pickrows(sig, ks):
    """ks：{(進場日, 代號): 原版買進序}；只留跟到的列，附原版先後 ord（小序號先 ⇒ 鍵取負、引擎由大到小）。"""
    o = np.array([ks.get((int(t), s), -1) for t, s in zip(sig["entry_pos"], sig["sid"])]); m = o >= 0
    return sig[m].assign(ord=-o[m].astype(float))


def sim(cell, K, sig, op, cost, kw, rng, audit):
    cf = S.CELLS[cell]; R.COST = cost
    try:
        return R.simulate_mtm(sig, cf["rule"], K, rng, S._G["closes"], op, S._G["NP"], return_equity=True, audit=audit,
                              pick="relvol" if cell == 13 else "ord", **kw)
    finally:
        R.COST = S.BASE_COST


def stats(o):
    eq = np.asarray(o["equity"], float).copy(); G = S._G
    if o["end"] <= G["w1"]:
        eq[o["end"]:] = eq[o["end"] - 1]
    out = {}
    for nm, (a, b) in {"主窗": (G["w0"], G["w1"]), "2022起": G["subsegs"]["確認"]}.items():
        c, m = R13.window_stats(eq, 0, len(eq), a, b + 1); out[f"{nm}_年化"], out[f"{nm}_回落"] = float(c), float(m)
    return out, eq


def orig(args):
    cell, r = args
    sig, op, cost, kw = _L[(cell, S.CELLS[cell]["N"])]; au = []
    st, eq = stats(S.run_engine(cell, sig, op, cost, kw, r, audit=au))
    b = [(a["t"], a["sid"]) for a in au if a["side"] == "buy"]
    return cell, r, st, hashlib.sha256(eq.tobytes()).hexdigest(), eq, b


def wins(au, cost):
    op, res = {}, []
    for a in au:
        if a["side"] == "buy":
            op[a["sid"]] = a
        else:
            b = op.pop(a["sid"]); res.append((b["t"], a["amt"] / b["amt"] - 1.0 - cost))
    return res


def draw(args):
    cell, K, i = args
    N0 = S.CELLS[cell]["N"]; rng = np.random.default_rng([SEED, cell, K, i])
    r = 0 if cell == 13 else int(rng.integers(0, 200))
    buys = _L["B"][(cell, r)]
    keep = rng.random(len(buys)) < K / N0
    ks = {b: j for j, (b, k) in enumerate(zip(buys, keep)) if k}
    sig, op, cost, kw = _L[(cell, K)]
    au = []; o = sim(cell, K, pickrows(sig, ks), op, cost, kw, rng, au); st, _ = stats(o)
    yr = S._G["cal"].year; w = wins(au, cost)
    row = {"cell": cell, "K": K, "i": i, "r": r, "跟": int(keep.sum()), "買進": sum(a["side"] == "buy" for a in au), **st}
    for y in sorted({int(yr[t]) for t, _ in buys}):
        g = [x for t, x in w if yr[t] == y]
        row[f"n_{y}"] = len(g); row[f"w_{y}"] = sum(x >= WIN for x in g)
    return row


def gate(args):
    cell, r = args
    N0 = S.CELLS[cell]["N"]; ks = {b: j for j, b in enumerate(_L["B"][(cell, r)])}; sig, op, cost, kw = _L[(cell, N0)]
    au = []; _, eq = stats(sim(cell, N0, pickrows(sig, ks), op, cost, kw, np.random.default_rng(1), au))
    e0 = _L["E"][(cell, r)]
    return cell, r, bool((eq == e0).all()), float(np.max(np.abs(eq / e0 - 1))), sum(a["side"] == "buy" for a in au) == len(ks)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--procs", type=int, default=4); ap.add_argument("--draws", type=int, default=1000)
    a = ap.parse_args(); os.makedirs(OUT, exist_ok=True); t0 = time.time()
    S.setup("main", a); cal, w0, w1 = S._G["cal"], S._G["w0"], S._G["w1"]
    for c in KS:
        for K in KS[c]:
            _L[(c, K)] = inputs_k(c, K)
    with Pool(a.procs) as p:
        res = p.map(orig, [(13, 0)] + [(1, r) for r in range(200)], chunksize=5)
    _L["B"] = {(c, r): b for c, r, _, _, _, b in res}; _L["E"] = {(c, r): e for c, r, _, _, e, _ in res}
    ref = pd.read_csv(os.path.join(S.OUT, "seeds_main.csv.gz"), float_precision="round_trip"); ref = ref[ref["arm"] == ARM].set_index(["cell", "r"])
    bad = [(c, r) for c, r, st, *_ in res if repr(st["主窗_年化"]) != repr(float(ref.at[(c, r), "cagr"])) or repr(st["主窗_回落"]) != repr(float(ref.at[(c, r), "mdd"]))]
    with Pool(a.procs) as p:
        g = p.map(gate, sorted(_L["B"]), chunksize=5)
    GT = {"原版＝resultsSlip 該版（逐位元不同的顆數）": len(bad), "K＝原檔數：比對": len(g), "逐位元相同": sum(x[2] for x in g),
          "最大相對差": max(x[3] for x in g), "買進筆數不同": sum(not x[4] for x in g)}
    print("[閘]", GT, f"{time.time() - t0:.0f}s", flush=True)
    if bad or GT["最大相對差"] > 1e-9 or GT["買進筆數不同"]:
        json.dump(GT, open(os.path.join(OUT, "gate_FAIL.json"), "w"), ensure_ascii=False); raise SystemExit("⛔ 對帳閘不過，停")
    with Pool(a.procs) as p:
        D_ = pd.DataFrame(p.map(draw, [(c, K, i) for c in KS for K in KS[c] for i in range(a.draws if (c == 1 or K < 20) else 1)], chunksize=20))
    D_.to_csv(os.path.join(OUT, "draws.csv.gz"), index=False, float_format="%.17g")
    tri = pd.read_csv(io.BytesIO(subprocess.run(["git", "show", f"{TRI_SHA}:data/history/market_tri.csv"], capture_output=True, check=True, cwd=HERE).stdout))
    print(list(tri.columns), len(tri)); dc = tri.columns[0]; vc = [x for x in tri.columns if x != dc and pd.api.types.is_numeric_dtype(tri[x])][0]
    T = pd.Series(tri[vc].to_numpy(float), index=pd.to_datetime(tri[dc].astype(str))); T = T.reindex(T.index.union(cal)).ffill().reindex(cal).to_numpy(float)
    MK = {}
    for nm, (x, y) in {"主窗": (w0, w1), "2022起": S._G["subsegs"]["確認"]}.items():
        MK[nm] = [float(v) for v in R13.window_stats(T, 0, len(T), x, y + 1)]
    tab, yt = [], []
    for (c, K), d in D_.groupby(["cell", "K"], sort=False):
        nm = S.CELLS[c]["名"]
        for seg in ("主窗", "2022起"):
            C, M = d[f"{seg}_年化"], d[f"{seg}_回落"]; q = C / M.abs(); mc, mm = MK[seg]
            for lab, v in (("年化", C), ("最大回落", M), ("年化÷回落", q)):
                tab.append({"策略": nm, "K": K, "段": seg, "項": lab, **{f"{x}%": float(np.percentile(v, x)) for x in Q}})
            w1_, w2_ = C > mc, q >= mc / abs(mm)
            tab.append({"策略": nm, "K": K, "段": seg, "項": "比例", "贏大盤年化": float(w1_.mean()), "年化÷回落不輸": float(w2_.mean()), "兩條都過": float((w1_ & w2_).mean())})
        ys = [int(x[2:]) for x in d.columns if x.startswith("w_") and d[x].notna().any()]
        W = d[[f"w_{y}" for y in ys]]
        for y in ys:
            yt.append({"策略": nm, "K": K, "年": y, "至少一筆大贏家": float((d[f"w_{y}"] > 0).mean()), "跟到筆數中位": float(d[f"n_{y}"].median()), "大贏家筆數中位": float(d[f"w_{y}"].median())})
        yt.append({"策略": nm, "K": K, "年": "整年都沒有的年數中位", "至少一筆大贏家": np.nan, "跟到筆數中位": float((W == 0).sum(axis=1).median()), "大贏家筆數中位": np.nan})
        tab.append({"策略": nm, "K": K, "段": "全部", "項": "筆數中位", "50%": float(d["買進"].median())})
    TT = pd.DataFrame(tab); YT = pd.DataFrame(yt)
    TT.to_csv(os.path.join(OUT, "table.csv"), index=False, encoding="utf-8"); YT.to_csv(os.path.join(OUT, "years.csv"), index=False, encoding="utf-8")
    json.dump({"登錄": "seq606 eb1e74df3e0f4b1a；seq562；N＋0", "閘": GT, "大盤報酬指數": MK, "TRI": f"{TRI_SHA} {vc}", "種子": SEED, "draws": a.draws}, open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
    print(MK); print(TT.round(4).to_string()); print(YT.round(3).to_string()); print(f"[完] {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
