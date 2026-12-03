# -*- coding: utf-8 -*-
"""研究 #117 高點燈新亮隔天開盤賣出營量 v1、營飆 v1 全部持股　【等價檢查＋頻率表（⛔ 無報酬）】——回測線，2026-12-03。

登錄：/mnt/d/跨線信箱/_交付-燈亮賣出117_情報線-20261202-2254/prereg_lights_sell_ylyf_20261202.md（整檔 sha 前 16 碼 34a155fb3956055e）
燈逐日檔：#108 同一份 lights_daily_20261202.csv（dd00104f5bffd628）
發號：裁定 seq540-A（順序：等價檢查（燈全關時逐筆同原版）→ 頻率表（先報主窗新亮次數、賣出次數、空手天數）→ 核了才跑報酬）

⛔ 本檔不算、不印、不存任何報酬、年化、回落、淨值、比值。真實價格只跑「燈全關」並只比 eq_sha（＝ 原版本身）。
⛔ 不改策略鎖內任何檔、不改引擎：
   進場閘 ＝ #108 的 A（researchLights108.sig_for(sn, "A")：訊號日 e−1 高點燈亮 ⇒ 該列不給引擎）。
   賣出 ＝ 呼叫引擎前改寫訊號表的出場欄：該筆在高點燈新亮日 s 收盤仍持有（e ≤ s）且原排程出場 x ≥ s＋1
          ⇒ 出場改到 s' ＝ s＋1 起第一個有效開盤（≤ x）、毛報酬 ＝ open[s'] ÷ 進場價 − 1（進場價同引擎：進場日開盤，無效用收盤）。
          ⭐ 改寫與路徑無關（只看該筆自己的進場日與出場日）⇒ 引擎照原本的排程出場路徑結清、釋出槽位；同日順序照引擎。
   讀法（執行者，跑之前寫）：
    K1 新亮日 s ＝ 燈檔「高點亮且前 20 列沒亮」（#108 light_masks 的 top_new），對到引擎日曆。
    K2 一筆被賣 ⇔ e ≤ s ≤ x−1（s＋1 ＝ x 時也改成 x 開盤賣）；同一筆持有期內有兩次新亮 ⇒ 取第一次。
    K3 s＋1 沒有有效開盤（停牌）⇒ 順延到下一個有效開盤；到 x 都沒有 ⇒ 照原出場（另報筆數）。
    K4 停止交易強制出場照引擎（L＋1 早於 s' 就先被強制出場）。
    K5 主窗新亮次數 ＝ s ∈ [cal[w0−1], cal[w1−1]]（訊號日範圍，同 #108 L7）；段依 s＋1 落段。
    K6 頻率（乾跑：價格 1、g 0、成本 0；只看路徑）：賣出事件數（當天真有持股被賣的新亮次數）、被賣筆數、每次被賣檔數、
       空手天數（收盤時 0 持股）、空槽槽日；營飆 200 顆報中位與 P10／P90；對照 ＝ 原版乾跑與 #108 A 乾跑。

用法（cd ~/tw-p17）：
    PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchLightsSell117 [--procs 3] [--reps 200]   ⇒ backtest/resultsLightsSell117/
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
from . import research11 as R

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultsLightsSell117")
BOX = "/mnt/d/跨線信箱/_交付-燈亮賣出117_情報線-20261202-2254"
PREREG = os.path.join(BOX, "prereg_lights_sell_ylyf_20261202.md")
PREREG_SHA = "34a155fb3956055e"
_G: dict = {}
LOGF = None


def log(x):
    print(x, flush=True)
    if LOGF:
        with open(LOGF, "a", encoding="utf-8") as f:
            f.write(x + "\n")


def rewrite(sig, H, tn_pos, opens, closes):
    """tn_pos：引擎日曆上新亮日 s 的位置（遞增 np.array）。回 (改寫後訊號表, 明細 DataFrame)。"""
    s2 = sig.copy()
    xc, gc = f"xpos_{H}", f"g_{H}"
    xs = s2[xc].to_numpy().copy(); gs = s2[gc].to_numpy(float).copy()
    det = []
    for j, (sid, e, x) in enumerate(zip(s2["sid"].to_numpy(), s2["entry_pos"].to_numpy(), s2[xc].to_numpy())):
        e = int(e); x = int(x)
        if x < 0:
            continue
        k = np.searchsorted(tn_pos, e)               # 第一個 s ≥ e
        if k >= len(tn_pos) or tn_pos[k] > x - 1:
            continue
        s = int(tn_pos[k]); op = opens[sid]
        sp = s + 1
        while sp <= x and not (np.isfinite(op[sp]) and op[sp] > 0):
            sp += 1
        if sp > x:
            det.append({"sid": sid, "e": e, "x": x, "s": s, "s2": -1, "順延": True, "照原出場": True}); continue
        ep = float(op[e])
        if not np.isfinite(ep) or ep <= 0:
            ep = float(closes[sid][e])
        xs[j] = sp; gs[j] = float(op[sp]) / ep - 1.0
        det.append({"sid": sid, "e": e, "x": x, "s": s, "s2": sp, "順延": sp != s + 1, "照原出場": False})
    s2[xc] = xs; s2[gc] = gs
    return s2, pd.DataFrame(det, columns=["sid", "e", "x", "s", "s2", "順延", "照原出場"])


def setup():
    M.setup()
    G = M._G; cal = G["cal"]; ctx = G["ctx"]
    tn = M.light_masks()["top_new"].reindex(cal).fillna(False).to_numpy(bool)
    w0, w1 = G["w0"], G["w1"]
    tn_win = np.flatnonzero(tn & (np.arange(len(cal)) >= w0 - 1) & (np.arange(len(cal)) <= w1 - 1))
    SIG, DET = {}, {}
    for sn in ("營量", "營飆"):
        H = M.STR[sn]["H"]
        SIG[(sn, "off")] = M.sig_for(sn, "off")
        SIG[(sn, "A")] = M.sig_for(sn, "A")
        SIG[(sn, "S117")], DET[sn] = rewrite(SIG[(sn, "A")], H, tn_win, ctx["opens"], ctx["closes"])
        z, _ = rewrite(SIG[(sn, "off")], H, np.array([], int), ctx["opens"], ctx["closes"])
        SIG[(sn, "off_rw")] = z
    _G.update(tn=tn, tn_win=tn_win, SIG=SIG, DET=DET)


def job(a):
    sn, arm, r, mode = a
    G = M._G; ctx = G["ctx"]; au = []
    sig = _G["SIG"][(sn, arm)]
    if mode == "real":
        if arm != "off_rw":
            raise RuntimeError("⛔ 真實價格只准燈全關")
        o = M._engine(sn, sig, r, ctx["closes"], ctx["opens"], au)
        return {"sn": sn, "arm": arm, "r": r, "eq_sha": hashlib.sha256(np.asarray(o["equity"], float).tobytes()).hexdigest()[:16]}
    R.COST = 0.0
    try:
        M._engine(sn, M.dry_sig(sig, M.STR[sn]["H"]), r, G["ONES"], G["ONES"], au)
    finally:
        R.COST = G["COST0"]
    b, s = M._bs(au)
    return {"sn": sn, "arm": arm, "r": r, "buys": b, "sells": s}


def fixture():
    """合成：一筆持有中遇新亮 ⇒ s＋1 開盤賣、權益按開盤價入帳、槽位釋出；訊號日燈亮的列被擋。"""
    res = {}
    ncal = 300; e, x, s = 50, 170, 80
    sids = ["S00", "S01", "S02"]
    cl = {k: np.full(ncal, 10.0) for k in sids}; op = {k: np.full(ncal, 10.0) for k in sids}
    op["S00"][s + 1] = 12.0; cl["S00"][s + 1:] = 13.0; cl["S00"][x] = 15.0
    op["S01"][s + 1] = np.nan; op["S01"][s + 2] = 9.0         # 停牌一天 ⇒ 順延
    sig = pd.DataFrame({"sid": sids, "k": [e - 1, e - 1, 99], "pos": [e - 1, e - 1, 99], "entry_pos": [e, e, 100], "month": "2020-01",
                        "g_H60": 0.0, "xpos_H60": [x, x, 159], "relvol": [3.0, 2.0, 1.0], "g_H120": 0.0, "xpos_H120": [x, x, 159]})
    sig.loc[0, "g_H60"] = 0.5
    rw, det = rewrite(sig, "H60", np.array([s]), op, cl)
    res["K2 持有中新亮 ⇒ 出場 s＋1、毛 ＝ 12/10−1"] = bool(rw.at[0, "xpos_H60"] == s + 1 and abs(rw.at[0, "g_H60"] - 0.2) < 1e-12)
    res["K3 s＋1 停牌 ⇒ 順延 s＋2、毛 ＝ 9/10−1"] = bool(rw.at[1, "xpos_H60"] == s + 2 and abs(rw.at[1, "g_H60"] + 0.1) < 1e-12)
    res["K2 新亮後才進場的列不改"] = bool(rw.at[2, "xpos_H60"] == 159)
    z, _ = rewrite(sig, "H60", np.array([], int), op, cl)
    res["燈全關 ⇒ 改寫後訊號表 ＝ 原表"] = bool(z.equals(sig))
    saved = dict(M._G)
    try:
        M._G.clear(); M._G.update(ncal=ncal, SF={})
        au = []; o = M._engine("營量", rw, 0, cl, op, au)
        eq = np.asarray(o["equity"], float)
        exp = 1.0 + (0.2 - R.COST) / 20
        res["引擎：S00 在 s＋1 以開盤價結清（權益 ＝ 1 ＋ (0.2−COST)/20，S01 仍按收盤 10 計）"] = bool(abs(eq[s + 1] - exp) < 1e-12)
        sells = sorted((int(a["t"]), a["sid"]) for a in au if a["side"] == "sell")
        res["引擎：賣出日 S00＝s＋1、S01＝s＋2"] = bool((s + 1, "S00") in sells and (s + 2, "S01") in sells)
    finally:
        M._G.clear(); M._G.update(saved)
    return res


def stats(sn, b, s, segp):
    N = M.STR[sn]["N"]; n = M._G["ncal"]
    cnt = np.zeros(n + 1)
    for t, _ in b:
        cnt[t] += 1
    for t, _ in s:
        cnt[t] -= 1
    hold = np.cumsum(cnt)[:n]
    out = {}
    for sg, (x, y) in segp.items():
        h = hold[x:y + 1]
        out[sg] = {"進場": int(sum(x <= t <= y for t, _ in b)), "空手天數": int((h == 0).sum()), "空槽槽日": float((N - h).sum())}
    return out


def main(a):
    global LOGF
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "run.log"); open(LOGF, "w").close()
    t00 = time.time()
    log(f"===== researchLightsSell117（等價檢查＋頻率表；⛔ 無報酬）{M.now_tpe()}（台北）procs={a.procs} reps={a.reps} =====")
    L0 = M.lock_state("跑前")
    hp = M.sha16(PREREG); hl = M.sha16(M.LIGHTS)
    log(f"[登錄] sha16 {hp}（應 {PREREG_SHA}）｜[燈檔] {hl}（應 {M.LIGHTS_SHA}）")
    if hp != PREREG_SHA or hl != M.LIGHTS_SHA:
        raise SystemExit("⛔ 登錄或燈檔 sha 不符")
    FX = fixture()
    for k, v in FX.items():
        log(f"  [{'✔' if v else '✘'}] {k}")
    if not all(FX.values()):
        raise SystemExit("⛔ fixture 不過")
    setup()
    G = M._G; cal, w0, w1, segp = G["cal"], G["w0"], G["w1"], G["segp"]
    for sn in ("營量", "營飆"):
        if not _G["SIG"][(sn, "off_rw")].equals(_G["SIG"][(sn, "off")]):
            raise SystemExit("⛔ 燈全關改寫 ≠ 原表")
    reps = {"營量": [0], "營飆": list(range(a.reps))}
    # 等價檢查：燈全關（改寫路徑、真實價格）eq_sha ＝ resultsT1fix
    with Pool(a.procs) as pool:
        rr = pool.map(job, [(sn, "off_rw", r, "real") for sn in reps for r in reps[sn]], chunksize=4)
    sd = pd.read_csv(os.path.join(HERE, "resultsT1fix", "seeds.csv.gz"), dtype={"eq_sha": str}); sd = sd[sd["var"] == "t1"]
    EQ = {}
    for sn, key in (("營量", "c13"), ("營飆", "c1")):
        ref = sd[sd["key"] == key].set_index("r")
        ok = sum(x["eq_sha"] == str(ref.at[x["r"], "eq_sha"]) for x in rr if x["sn"] == sn)
        EQ[sn] = f"{ok}/{len(reps[sn])}"
    log(f"[等價] 燈全關（本檔改寫路徑＋真實價格）eq_sha ＝ resultsT1fix：{EQ}")
    if any(v.split('/')[0] != v.split('/')[1] for v in EQ.values()):
        raise SystemExit("⛔ 等價不過")
    # 頻率（乾跑）
    with Pool(a.procs) as pool:
        res = pool.map(job, [(sn, arm, r, "dry") for sn in reps for arm in ("off", "A", "S117") for r in reps[sn]], chunksize=8)
    tn = _G["tn"]; tw = _G["tn_win"]
    seg_tn = {sg: int(sum(x <= s + 1 <= y for s in tw)) for sg, (x, y) in segp.items()}
    log(f"[新亮] 主窗高點燈新亮次數 {len(tw)}（依 s＋1 落段：{seg_tn}）")
    rows = []
    for sn in reps:
        det = _G["DET"][sn]; dk = {(r_.sid, r_.e): r_ for r_ in det.itertuples()}
        per = {arm: [] for arm in ("off", "A", "S117")}; ev = []
        for x in res:
            if x["sn"] != sn:
                continue
            per[x["arm"]].append(stats(sn, x["buys"], x["sells"], segp))
            if x["arm"] == "S117":
                sold = [dk[(sid, t)] for t, sid in x["buys"] if (sid, t) in dk and not dk[(sid, t)].照原出場]
                bys = pd.Series([d.s for d in sold]).value_counts() if sold else pd.Series(dtype=int)
                ev.append({"賣出事件數": int(len(bys)), "被賣筆數": int(len(sold)), "每次被賣檔數_平均": float(bys.mean()) if len(bys) else 0.0,
                           "順延筆數": int(sum(d.順延 for d in sold)),
                           "停牌到原出場都沒開盤_照原出場": int(sum(1 for t, sid in x["buys"] if (sid, t) in dk and dk[(sid, t)].照原出場))})
        for sg in segp:
            row = {"策略": sn, "段": sg, "顆": len(reps[sn]), "高點燈新亮次數": seg_tn[sg]}
            for arm in ("off", "A", "S117"):
                for met in ("進場", "空手天數", "空槽槽日"):
                    v = [p[sg][met] for p in per[arm]]
                    row[f"{arm}_{met}_中位"] = float(np.median(v))
                    if sn == "營飆":
                        row[f"{arm}_{met}_P10"] = float(np.quantile(v, .1)); row[f"{arm}_{met}_P90"] = float(np.quantile(v, .9))
            if sg == "主窗":
                for k in ev[0]:
                    v = [e_[k] for e_ in ev]
                    row[f"S117_{k}_中位"] = float(np.median(v))
                    if sn == "營飆":
                        row[f"S117_{k}_P10"] = float(np.quantile(v, .1)); row[f"S117_{k}_P90"] = float(np.quantile(v, .9))
            rows.append(row)
    FT = pd.DataFrame(rows); FT.to_csv(os.path.join(OUT, "freq.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame({"新亮日s": [str(cal[s].date()) for s in tw], "賣出日s+1": [str(cal[s + 1].date()) for s in tw]}).to_csv(
        os.path.join(OUT, "top_new_days.csv"), index=False, encoding="utf-8-sig")
    L1 = M.lock_state("跑後")
    J = {"件": "研究 #117 等價檢查＋頻率表（裁定 seq540-A；⛔ 無報酬）", "台北": M.now_tpe(), "fixture": FX, "等價_燈全關eq_sha": EQ,
         "主窗新亮次數": int(len(tw)), "段新亮次數": seg_tn, "段數門檻24": "≥24" if len(tw) >= 24 else "<24 ⇒ 還沒測（依構造）",
         "策略鎖前後相同": L0["sha16"] == L1["sha16"], "程式sha16": M.sha16(os.path.join(HERE, "researchLightsSell117.py")),
         "秒": round(time.time() - t00)}
    json.dump(J, open(os.path.join(OUT, "freq.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(FT.T.to_string()); log(json.dumps(J, ensure_ascii=False))




# ═══════════════════════════════════════════════════════════════════════════════════════════════
# 報酬段（裁定 seq541 准跑報酬、只當描述、不計 N；⛔ 真實價格套 #117 只在 --real --ruling seq541 時跑——由回測線本 session 下指令）
# ═══════════════════════════════════════════════════════════════════════════════════════════════
"""
══════════ 報酬段讀法（寫在跑任何 #117 報酬之前，2026-12-03 08:2x 台北；〔 〕內為另一讀法）══════════
 R1 年化、回落 ＝ rerun17.win_metrics(eq, first, end, x, y)（＝ #108 R1 同式）；比值 ＝ 年化 ÷ |回落|。
      營飆 200 顆：年化中位、回落中位各取中位，比值 ＝ 年化中位 ÷ |回落中位|；另報 P10／P90。
 R2 判定欄：主窗新亮 17 次 ＜ 24 ⇒ 兩格一律寫「還沒測（依構造）」（seq541），⛔ 不寫合格／不合格。
      「年化 ＞ 原版 且 比值 ≥ 原版」只當描述欄；原版 ＝ 同引擎燈全關（off_rw，eq_sha 閘 ＝ resultsT1fix）。對 0050 用 researchT1fix.label，只描述。
 R3 假訊號（登錄 §三）：高點燈新亮日 mask 在主窗訊號日範圍 [w0−1, w1−1] 內環移 k 日（#108 roll_mask），
      k ＝ #108 同一組 50 個（default_rng(108538)）〔另一讀法：本件另抽——登錄只寫「同 #108」，不採〕；
      進場閘 A 不動、只換賣出日；營飆每次同一批 20 顆 r ＝ 0, 10, …, 190，比原版同 20 顆中位（R2 同式）；營量 r ＝ 0。
      比例 ＝ 50 次中「年化高且比值不低於原版」的次數 ÷ 50。必連講：「只有 17 次賣出，假訊號鑑別力很低」。
 R4 被賣部位的放棄段（登錄 §三另報）：真實價格 S117 路徑中、實際在 s′ 被 #117 賣出的那些筆（買進鍵在改寫明細、實際賣出日 ＝ s′；
      停止交易強制出場較早者不算），每筆「從賣出到原本出場日在原版裡的報酬」＝ (1 ＋ g_原) ÷ (1 ＋ g_新) − 1（毛，兩邊各一次成本相同不計）；
      g_原 ＝ 閘 A 訊號表原出場的毛報酬，g_新 ＝ open[s′] ÷ 進場價 − 1。依賣出日 s′ 落段；營飆逐顆平均與中位 ⇒ 200 顆中位與 P10／P90，另報合併去重。
 R5 真實價格的進場筆數、空手天數（收盤 0 持股）、空槽槽日 ＝ stats() 同式；S117 vs 原版，營飆同顆配對差取中位。
"""
REAL_RULING = "seq541"
YF20 = list(range(0, 200, 10))


def pairs(au):
    """audit ⇒ {(代號, 進場 t): 出場 t}（未出場 −1）。"""
    open_ = {}; out = {}
    for a in au:
        if a["side"] == "buy":
            open_[a["sid"]] = int(a["t"])
        else:
            out[(a["sid"], open_.pop(a["sid"]))] = int(a["t"])
    for s, t0 in open_.items():
        out[(s, t0)] = -1
    return out


def job_real(a):
    sn, arm, sh, r = a
    ctx = M._G["ctx"]; au = []
    sig = _G["SIG"][(sn, arm)] if sh is None else _G["SIGX"][(sn, sh)]
    if _G.get("REAL_DRY"):
        R.COST = 0.0
        try:
            o = M._engine(sn, M.dry_sig(sig, M.STR[sn]["H"]), r, M._G["ONES"], M._G["ONES"], au)
        finally:
            R.COST = M._G["COST0"]
    else:
        if arm != "off_rw" and not _G.get("REAL_OK"):
            raise RuntimeError("⛔ #117 真實價格只准 --real --ruling seq541")
        o = M._engine(sn, sig, r, ctx["closes"], ctx["opens"], au)
    eq = np.asarray(o["equity"], float)
    met = {sg: tuple(float(v) for v in M.RR.win_metrics(eq, o["first"], o["end"], x, y)[:2]) for sg, (x, y) in M._G["segp"].items()}
    eqs = hashlib.sha256(eq.tobytes()).hexdigest()[:16] if arm == "off_rw" else None
    del eq
    out = {"sn": sn, "arm": arm, "sh": sh, "r": r, "met": met, "eq_sha": eqs}
    if sh is None:
        b, s = M._bs(au)
        out["ps"] = stats(sn, b, s, M._G["segp"])
        if arm == "S117":
            FG = _G["FG"][sn]; pr = pairs(au); fg = []
            for k, x1 in pr.items():
                if k in FG and x1 == FG[k][0]:
                    fg.append((x1, FG[k][1]))
            out["fg"] = fg
    return out


def main_real(a):
    global LOGF, OUT
    pipe_dry = bool(a.pipeline_dry)
    if pipe_dry:
        OUT = a.pipeline_dry
    elif a.ruling != REAL_RULING:
        raise SystemExit(f"⛔ --real 需要 --ruling {REAL_RULING}")
    if not os.path.exists(os.path.join(HERE, "resultsLightsSell117", "freq.json")):
        raise SystemExit("⛔ 先跑頻率表（freq.json 不在）")
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "real.log"); open(LOGF, "w").close()
    t00 = time.time()
    log(f"===== researchLightsSell117 --real（裁定 {REAL_RULING}；描述・不計 N）{M.now_tpe()}（台北）procs={a.procs} reps={a.reps} placebo={a.placebo}"
        + ("　⚠ 管線自測（乾跑價格，⛔ 不是交件）" if pipe_dry else "") + " =====")
    L0 = M.lock_state("跑前")
    if M.sha16(PREREG) != PREREG_SHA or M.sha16(M.LIGHTS) != M.LIGHTS_SHA:
        raise SystemExit("⛔ 登錄或燈檔 sha 不符")
    setup()
    G = M._G; cal, w0, w1, segp = G["cal"], G["w0"], G["w1"], G["segp"]
    ctx = G["ctx"]
    for sn in ("營量", "營飆"):
        if not _G["SIG"][(sn, "off_rw")].equals(_G["SIG"][(sn, "off")]):
            raise SystemExit("⛔ 燈全關改寫 ≠ 原表")
    if len(_G["tn_win"]) != 17:
        raise SystemExit(f"⛔ 主窗新亮次數 {len(_G['tn_win'])} ≠ 頻率表 17")
    # 放棄段對照：(代號, 進場) ⇒ (s′, (1+g原)/(1+g新)−1)
    FG = {}
    for sn in ("營量", "營飆"):
        H = M.STR[sn]["H"]; A = _G["SIG"][(sn, "A")]; S = _G["SIG"][(sn, "S117")]
        if not (A.index.equals(S.index) and (A["sid"].to_numpy() == S["sid"].to_numpy()).all()):
            raise SystemExit("⛔ 改寫後列序不同")
        xa, xs = A[f"xpos_{H}"].to_numpy(), S[f"xpos_{H}"].to_numpy()
        ga, gs = A[f"g_{H}"].to_numpy(float), S[f"g_{H}"].to_numpy(float)
        FG[sn] = {(sid, int(e)): (int(x2), (1 + g1) / (1 + g2) - 1)
                  for sid, e, x1, x2, g1, g2 in zip(A["sid"], A["entry_pos"], xa, xs, ga, gs) if x1 != x2}
    tn = _G["tn"]; ks = M.placebo_shifts(w0, w1)[: a.placebo]
    SIGX = {}
    for sn in ("營量", "營飆"):
        H = M.STR[sn]["H"]
        for i, k in enumerate(ks):
            m = M.roll_mask(tn, w0, w1, k)
            tw = np.flatnonzero(m & (np.arange(len(cal)) >= w0 - 1) & (np.arange(len(cal)) <= w1 - 1))
            SIGX[(sn, i)], _ = rewrite(_G["SIG"][(sn, "A")], H, tw, ctx["opens"], ctx["closes"])
    _G.update(SIGX=SIGX, FG=FG, REAL_OK=not pipe_dry, REAL_DRY=pipe_dry)
    reps = {"營量": [0], "營飆": list(range(a.reps))}
    pr = {"營量": [0], "營飆": [r for r in YF20 if r < a.reps]}
    jobs = [(sn, arm, None, r) for sn in reps for arm in ("off_rw", "S117") for r in reps[sn]]
    jobs += [(sn, "S117", i, r) for sn in reps for i in range(len(ks)) for r in pr[sn]]
    log(f"[引擎] {len(jobs)} 次（正式 {sum(j[2] is None for j in jobs)}、假訊號 {sum(j[2] is not None for j in jobs)}）")
    with Pool(a.procs) as pool:
        res = pool.map(job_real, jobs, chunksize=4)
    RES = {(x["sn"], x["arm"], x["sh"], x["r"]): x for x in res}
    sd = pd.read_csv(os.path.join(HERE, "resultsT1fix", "seeds.csv.gz"), dtype={"eq_sha": str}); sd = sd[sd["var"] == "t1"]
    for sn, key in (("營量", "c13"), ("營飆", "c1")):
        ref = sd[sd["key"] == key].set_index("r")
        bad = [r for r in reps[sn] if RES[(sn, "off_rw", None, r)]["eq_sha"] != str(ref.at[r, "eq_sha"])]
        if bad and not pipe_dry:
            raise SystemExit(f"⛔ {sn} 燈全關 eq_sha ≠ resultsT1fix：{bad[:10]}")
    log("[閘] 管線自測：eq_sha 閘略過" if pipe_dry else "[閘] 燈全關 eq_sha ＝ resultsT1fix（營量 r0、營飆全部）")
    seeds = []
    for (sn, arm, sh, r), x in RES.items():
        for sg, (c, m) in x["met"].items():
            seeds.append({"策略": sn, "臂": arm, "假訊號位移序": -1 if sh is None else sh, "位移k": None if sh is None else ks[sh], "r": r, "段": sg, "年化": c, "回落": m})
    pd.DataFrame(seeds).to_csv(os.path.join(OUT, "real_seeds.csv.gz"), index=False)

    def med(sn, arm, sg, rs, sh=None):
        cs = [RES[(sn, arm, sh, r)]["met"][sg][0] for r in rs]; ms = [RES[(sn, arm, sh, r)]["met"][sg][1] for r in rs]
        return float(np.median(cs)), float(np.median(ms)), cs, ms
    ratio = M.ratio; better = M.better
    rows, PLB, FGR = [], [], []
    for sn in reps:
        rs = reps[sn]
        c0_20, m0_20, *_ = med(sn, "off_rw", "主窗", pr[sn]); hits = 0
        for i, k in enumerate(ks):
            cp, mp, *_ = med(sn, "S117", "主窗", pr[sn], sh=i); h = better(cp, mp, c0_20, m0_20); hits += h
            PLB.append({"策略": sn, "位移序": i, "位移k": k, "顆": len(pr[sn]), "年化中位": cp, "回落中位": mp, "比值": ratio(cp, mp), "年化高且比值不低於原版同20顆": h})
        cg20, mg20, *_ = med(sn, "S117", "主窗", pr[sn])
        for sg in ("探索", "確認", "主窗"):
            c, m, cs, ms = med(sn, "S117", sg, rs); c0, m0, cs0, ms0 = med(sn, "off_rw", sg, rs)
            row = {"策略": sn, "段": sg, "顆數": len(rs), "年化中位": c, "年化P10": float(np.quantile(cs, .1)), "年化P90": float(np.quantile(cs, .9)),
                   "回落中位": m, "回落P10": float(np.quantile(ms, .1)), "回落P90": float(np.quantile(ms, .9)), "比值": ratio(c, m),
                   "原版_年化中位": c0, "原版_回落中位": m0, "原版_比值": ratio(c0, m0),
                   "差_年化pt": (c - c0) * 100, "差_回落pt": (m - m0) * 100, "年化高且比值不低於原版（描述）": better(c, m, c0, m0)}
            if sn == "營飆":
                row["逐顆同顆配對_年化高於原版比例"] = float(np.mean([a_ > b_ for a_, b_ in zip(cs, cs0)]))
            if sg == "主窗":
                row["判定"] = "還沒測（依構造；主窗新亮 17 次＜24，seq541）"
                lab = lambda c_, m_: M.T.label(c_, m_)[0] if (np.isfinite(c_) and np.isfinite(m_) and m_ < 0) else "—"
                row["對0050（描述）"] = lab(c, m); row["原版_對0050"] = lab(c0, m0)
                row["假訊號_次數"] = len(ks); row["假訊號_顆"] = len(pr[sn]); row["假訊號_比例"] = hits / len(ks) if ks else float("nan")
                row["本格_20顆中位_年化高且比值不低於原版同20顆"] = better(cg20, mg20, c0_20, m0_20)
            for met in ("進場", "空手天數", "空槽槽日"):
                g_ = [RES[(sn, "S117", None, r)]["ps"][sg][met] for r in rs]; o_ = [RES[(sn, "off_rw", None, r)]["ps"][sg][met] for r in rs]
                row[f"{met}_S117中位"] = float(np.median(g_)); row[f"{met}_原版中位"] = float(np.median(o_))
                row[f"{met}_差中位"] = float(np.median(np.asarray(g_, float) - np.asarray(o_, float)))
            rows.append(row)
        # 放棄段（依賣出日 s′ 落段）
        for sg, (x, y) in segp.items():
            mean_, med_, n_ = [], [], []
            for r in rs:
                fv = [f for s2_, f in RES[(sn, "S117", None, r)]["fg"] if x <= s2_ <= y]
                n_.append(len(fv))
                if fv:
                    mean_.append(float(np.mean(fv))); med_.append(float(np.median(fv)))
            FGR.append({"策略": sn, "段": sg, "被賣筆數_中位": float(np.median(n_)),
                        "逐顆平均_中位": float(np.median(mean_)) if mean_ else float("nan"),
                        "逐顆平均_P10": float(np.quantile(mean_, .1)) if mean_ else float("nan"),
                        "逐顆平均_P90": float(np.quantile(mean_, .9)) if mean_ else float("nan"),
                        "逐顆中位_中位": float(np.median(med_)) if med_ else float("nan"),
                        "逐顆平均為正比例": float(np.mean([v_ > 0 for v_ in mean_])) if mean_ else float("nan")})
    CT = pd.DataFrame(rows); CT.to_csv(os.path.join(OUT, "real_cells.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(PLB).to_csv(os.path.join(OUT, "real_placebo.csv"), index=False, encoding="utf-8-sig")
    FT = pd.DataFrame(FGR); FT.to_csv(os.path.join(OUT, "real_forgone.csv"), index=False, encoding="utf-8-sig")
    L1 = M.lock_state("跑後")
    J = {"件": "研究 #117 報酬（裁定 seq541；描述・不計 N）", "台北": M.now_tpe(), "管線自測": pipe_dry, "位移k": ks, "假訊號營飆顆": pr["營飆"],
         "0050錨": {"C50": M.T.C50, "R50": M.T.R50}, "策略鎖前後相同": L0["sha16"] == L1["sha16"],
         "程式sha16": M.sha16(os.path.join(HERE, "researchLightsSell117.py")), "秒": round(time.time() - t00)}
    json.dump(J, open(os.path.join(OUT, "real.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    log(CT.T.to_string()); log(FT.T.to_string()); log(json.dumps(J, ensure_ascii=False, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=3); ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--real", action="store_true", help="報酬（需 --ruling seq541）"); ap.add_argument("--ruling", default="")
    ap.add_argument("--placebo", type=int, default=50)
    ap.add_argument("--pipeline-dry", default="", help="（自測）--real 整條管線改用乾跑價格，輸出到此夾；⛔ 不是交件")
    a_ = ap.parse_args()
    main_real(a_) if a_.real else main(a_)
