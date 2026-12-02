# -*- coding: utf-8 -*-
"""營量 v1、營飆 v1 不同起始日（描述件）——回測線，2026-12-03。

登錄：/mnt/d/跨線信箱/件-裁定會同台股←回測線-20261202-2248-使用者要測營量營飆不同起始日買的情況_登錄草稿請核發號.md
裁定：seq539 §三（核；描述件、不計 N；判語固定「描述・未判」；先跑頻率表、再跑報酬，可同一封交）
必連講：「78 個起始日彼此高度重疊，不是 78 個獨立樣本；P10～P90 是起點效應的大小，不是信賴區間」。

規則全照 T1 正式版（researchT1fix t1：T1 開、停止交易強制出場開），⛔ 不改策略鎖內任何檔；引擎呼叫借 researchLights108._engine（同一條呼叫）。
起始日 S ＝ 2017-03～2023-08 每月第一個引擎交易日（2017-03 取主窗頭 w0）共 78 個；每個 S：空手開始，只收進場日 ≥ S 的訊號。
窗：①S～主窗尾 2026-08-24；②S 起 3 年（S ＋ 3 年之前最後一個交易日）。
營量 r＝0（relvol 無抽籤）；營飆 r ＝ 0,10,…,190 共 20 顆，報中位。
0050 ＝ 同窗 rerun17.bench_row（還原收盤）。

用法（cd ~/tw-p17）：
    PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchStartDate --freq            ⇒ 頻率表（乾跑，無報酬）
    PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchStartDate --real --ruling seq539
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import researchLights108 as M
from . import rerun17 as RR
from . import research11 as R

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultsStartDate")
RULING = "seq539"
YF20 = list(range(0, 200, 10))
FIRST20 = 20
_G: dict = {}
LOGF = None


def log(x):
    print(x, flush=True)
    if LOGF:
        with open(LOGF, "a", encoding="utf-8") as f:
            f.write(x + "\n")


def starts():
    cal, w0, w1 = M._G["cal"], M._G["w0"], M._G["w1"]
    out = []
    for p in pd.period_range("2017-03", "2023-08", freq="M"):
        x = int(cal.searchsorted(p.start_time))
        x = max(x, w0)
        d3 = cal[x] + pd.DateOffset(years=3)
        y3 = int(cal.searchsorted(d3)) - 1          # S＋3 年之前最後一個交易日
        if y3 > w1:
            raise SystemExit(f"⛔ 3 年窗超過主窗尾：{p}")
        out.append({"月": str(p), "S": str(cal[x].date()), "x": x, "y3": y3, "y3日": str(cal[y3].date())})
    if len(out) != 78:
        raise SystemExit(f"⛔ 起始日 {len(out)} ≠ 78")
    return out


def setup():
    M.setup()
    G = M._G
    base = {"營量": M.sig_for("營量", "off"), "營飆": M.sig_for("營飆", "off")}
    if not (base["營量"].equals(G["ctx"]["sig13"]) and base["營飆"].equals(G["ctx"]["sig"])):
        raise SystemExit("⛔ 原版訊號表重建不符")
    ST = starts()
    SIG = {}
    for sn in base:
        e = base[sn]["entry_pos"].to_numpy()
        for i, s in enumerate(ST):
            SIG[(sn, i)] = base[sn][e >= s["x"]]
    _G.update(ST=ST, SIG=SIG, base=base)


def job(a):
    sn, i, r, mode = a
    G = M._G; ctx = G["ctx"]; s = _G["ST"][i]; au = []
    sig = _G["SIG"][(sn, i)]
    if mode == "dry":
        R.COST = 0.0
        try:
            o = M._engine(sn, M.dry_sig(sig, M.STR[sn]["H"]), r, G["ONES"], G["ONES"], au)
        finally:
            R.COST = G["COST0"]
        eq = None
    else:
        o = M._engine(sn, sig, r, ctx["closes"], ctx["opens"], au)
        eq = np.asarray(o["equity"], float)
    buys = [int(x["t"]) for x in au if x["side"] == "buy"]
    out = {"sn": sn, "i": i, "r": r, "買_前20日": sum(s["x"] <= t < s["x"] + FIRST20 for t in buys),
           "買_到主窗尾": sum(s["x"] <= t <= G["w1"] for t in buys), "第一筆買進位置": (min(buys) - s["x"]) if buys else -1}
    if eq is not None:
        c1, m1, _ = RR.win_metrics(eq, o["first"], o["end"], s["x"], G["w1"])
        c3, m3, _ = RR.win_metrics(eq, o["first"], o["end"], s["x"], s["y3"])
        out.update({"年化_到尾": c1, "回落_到尾": m1, "年化_3年": c3, "回落_3年": m3,
                    "eq_sha": hashlib.sha256(eq.tobytes()).hexdigest()[:16] if i == 0 else None})
    return out


def jobs_list(reps_yf):
    J = []
    for i in range(len(_G["ST"])):
        J.append(("營量", i, 0))
        J += [("營飆", i, r) for r in reps_yf]
    return J


def q(v):
    v = np.asarray([x for x in v if np.isfinite(x)], float)
    return {"中位": float(np.median(v)), "P10": float(np.quantile(v, .1)), "P90": float(np.quantile(v, .9)), "最差": float(v.min()), "最好": float(v.max()), "n": int(len(v))}


def main_freq(a):
    global LOGF
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "freq.log"); open(LOGF, "w").close()
    t0 = time.time()
    log(f"===== researchStartDate --freq（頻率表，乾跑：價格 1、g 0、成本 0；⛔ 無報酬）{M.now_tpe()}（台北）=====")
    L0 = M.lock_state("跑前")
    setup()
    ST = _G["ST"]
    with Pool(a.procs) as pool:
        res = pool.map(_dry, jobs_list(YF20), chunksize=8)
    rows = []
    for i, s in enumerate(ST):
        row = {"起始月": s["月"], "S": s["S"], "3年窗尾": s["y3日"]}
        for sn in ("營量", "營飆"):
            sig = _G["SIG"][(sn, i)]; e = sig["entry_pos"].to_numpy()
            row[f"{sn}_訊號_S後"] = int(len(sig)); row[f"{sn}_訊號_前20日"] = int(((e >= s["x"]) & (e < s["x"] + FIRST20)).sum())
            rr = [x for x in res if x["sn"] == sn and x["i"] == i]
            row[f"{sn}_乾跑買_前20日_中位"] = float(np.median([x["買_前20日"] for x in rr]))
            row[f"{sn}_乾跑買_到尾_中位"] = float(np.median([x["買_到主窗尾"] for x in rr]))
            row[f"{sn}_第一筆買進_距S交易日_中位"] = float(np.median([x["第一筆買進位置"] for x in rr]))
        rows.append(row)
    FT = pd.DataFrame(rows); FT.to_csv(os.path.join(OUT, "freq.csv"), index=False, encoding="utf-8-sig")
    L1 = M.lock_state("跑後")
    J = {"台北": M.now_tpe(), "起始日數": len(ST), "營飆顆": YF20, "策略鎖前後相同": L0["sha16"] == L1["sha16"],
         "程式sha16": M.sha16(os.path.join(HERE, "researchStartDate.py")), "秒": round(time.time() - t0)}
    json.dump(J, open(os.path.join(OUT, "freq.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(FT.to_string()); log(json.dumps(J, ensure_ascii=False))


def _dry(a):
    return job((*a, "dry"))


def _real(a):
    return job((*a, "real"))


def main_real(a):
    global LOGF
    if a.ruling != RULING:
        raise SystemExit(f"⛔ --real 需要 --ruling {RULING}")
    if not os.path.exists(os.path.join(OUT, "freq.json")):
        raise SystemExit("⛔ 先跑 --freq（裁定 seq539：先頻率表、再報酬）")
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "real.log"); open(LOGF, "w").close()
    t0 = time.time()
    log(f"===== researchStartDate --real（裁定 {RULING}）{M.now_tpe()}（台北）=====")
    L0 = M.lock_state("跑前")
    setup()
    ST = _G["ST"]; G = M._G; cal, w1 = G["cal"], G["w1"]
    with Pool(a.procs) as pool:
        res = pool.map(_real, jobs_list(YF20), chunksize=4)
    # 閘：起點 0（＝ 主窗頭）＝ 原版（eq_sha 對 resultsT1fix）
    sd = pd.read_csv(os.path.join(HERE, "resultsT1fix", "seeds.csv.gz"), dtype={"eq_sha": str}); sd = sd[sd["var"] == "t1"]
    for sn, key in (("營量", "c13"), ("營飆", "c1")):
        ref = sd[sd["key"] == key].set_index("r")
        bad = [x["r"] for x in res if x["sn"] == sn and x["i"] == 0 and x["eq_sha"] != str(ref.at[x["r"], "eq_sha"])]
        if bad:
            raise SystemExit(f"⛔ {sn} 起點 2017-03 ≠ 原版 eq_sha：{bad}")
    log("[閘] 起點 2017-03（＝ 主窗頭）eq_sha ＝ resultsT1fix 原版（營量 r0、營飆 20 顆）")
    bench = RR.load_bench(cal)
    SEED = pd.DataFrame([{k: v for k, v in x.items() if k != "eq_sha"} for x in res])
    SEED.to_csv(os.path.join(OUT, "real_seeds.csv.gz"), index=False)
    rows = []
    for i, s in enumerate(ST):
        b1 = RR.bench_row(cal, bench, s["x"], w1 + 1); b3 = RR.bench_row(cal, bench, s["x"], s["y3"] + 1)
        for sn in ("營量", "營飆"):
            rr = [x for x in res if x["sn"] == sn and x["i"] == i]
            row = {"策略": sn, "起始月": s["月"], "S": s["S"], "3年窗尾": s["y3日"], "顆": len(rr)}
            for w, b in (("到尾", b1), ("3年", b3)):
                c = float(np.median([x[f"年化_{w}"] for x in rr])); m = float(np.median([x[f"回落_{w}"] for x in rr]))
                row[f"年化_{w}"] = c; row[f"回落_{w}"] = m; row[f"比值_{w}"] = M.ratio(c, m)
                row[f"0050年化_{w}"] = b["cagr"]; row[f"0050回落_{w}"] = b["mdd"]; row[f"0050比值_{w}"] = M.ratio(b["cagr"], b["mdd"])
                row[f"贏0050年化_{w}"] = bool(c > b["cagr"])
                row[f"年化與比值都不低於0050_{w}"] = bool(c > b["cagr"] and M.ratio(c, m) >= M.ratio(b["cagr"], b["mdd"]))
                if sn == "營飆":
                    row[f"年化P10顆_{w}"] = float(np.quantile([x[f"年化_{w}"] for x in rr], .1))
                    row[f"年化P90顆_{w}"] = float(np.quantile([x[f"年化_{w}"] for x in rr], .9))
            row["買_前20日_中位"] = float(np.median([x["買_前20日"] for x in rr]))
            rows.append(row)
    CT = pd.DataFrame(rows); CT.to_csv(os.path.join(OUT, "real_starts.csv"), index=False, encoding="utf-8-sig")
    AG = []
    for sn in ("營量", "營飆"):
        d = CT[CT["策略"] == sn]
        for w in ("到尾", "3年"):
            qa, qm = q(d[f"年化_{w}"]), q(d[f"回落_{w}"])
            worst = d.loc[d[f"年化_{w}"].idxmin()]; best = d.loc[d[f"年化_{w}"].idxmax()]
            AG.append({"策略": sn, "窗": w, "起始日數": len(d),
                       "年化中位": qa["中位"], "年化P10": qa["P10"], "年化P90": qa["P90"], "年化最差": qa["最差"], "最差起始月": worst["起始月"],
                       "年化最好": qa["最好"], "最好起始月": best["起始月"],
                       "回落中位": qm["中位"], "回落P10": qm["P10"], "回落P90": qm["P90"], "回落最深": qm["最差"],
                       "贏0050年化比例": float(d[f"贏0050年化_{w}"].mean()), "年化與比值都不低於0050比例": float(d[f"年化與比值都不低於0050_{w}"].mean()),
                       "0050年化中位": float(np.median(d[f"0050年化_{w}"])),
                       "2018-05名次（年化由低到高，1＝最差）": int(d[f"年化_{w}"].rank(method="min").loc[d["起始月"] == "2018-05"].iloc[0]),
                       "2021-01～03名次": [int(v) for v in d[f"年化_{w}"].rank(method="min").loc[d["起始月"].isin(["2021-01", "2021-02", "2021-03"])]]})
    pd.DataFrame(AG).to_csv(os.path.join(OUT, "real_agg.csv"), index=False, encoding="utf-8-sig")
    L1 = M.lock_state("跑後")
    J = {"件": "營量營飆不同起始日（裁定 seq539 §三，描述・未判）", "台北": M.now_tpe(), "營飆顆": YF20,
         "策略鎖前後相同": L0["sha16"] == L1["sha16"], "程式sha16": M.sha16(os.path.join(HERE, "researchStartDate.py")), "秒": round(time.time() - t0)}
    json.dump(J, open(os.path.join(OUT, "real.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(pd.DataFrame(AG).to_string()); log(json.dumps(J, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--freq", action="store_true"); ap.add_argument("--real", action="store_true"); ap.add_argument("--ruling", default="")
    a = ap.parse_args()
    if a.freq:
        main_freq(a)
    elif a.real:
        main_real(a)
    else:
        ap.error("--freq 或 --real")


if __name__ == "__main__":
    main()
