# -*- coding: utf-8 -*-
"""研究 #108 訊號燈套營量 v1、營飆 v1　【等價檢查＋訊號層頻率表（乾跑）】——回測線計算子代理，2026-12-02。

登錄：/mnt/d/跨線信箱/_交付-訊號燈套營量營飆108_情報線-20261202-1735/prereg_lights_on_ylyf_20261202.md（整檔 sha 前 16 碼 83ca26eab98dbb99）
燈逐日檔：同夾 lights_daily_20261202.csv（sha 前 16 碼 dd00104f5bffd628；直接讀，⛔ 不重算燈）
發號：裁定 seq537-A（條件 1 暫定上限、條件 2 獨立段數、條件 3 兩段並報、條件 4 不改現行規則；順序 等價檢查 → 頻率表 → 核了才跑報酬）

⛔ 本檔只做 seq377 等價檢查與訊號層頻率表；⛔ 不算、不印、不存任何報酬、年化、回落、淨值、比值（seq366）。
   等價檢查用真實價格跑的只有「燈全關」＝ 原版本身，權益只取 eq_sha 與 resultsT1fix 比（不印不存數值）；
   套燈各臂一律乾跑（價格全 1、g 0、成本 0）⇒ 只取成交清單。
⛔ 不改任何既有檔：引擎 import 自 researchT1fix（build_ctx）、listexit_lines（sim）、research11（simulate_mtm、stop_force_days、valid_from_data）、
   rerun17（_G regime、種子常數）；進場閘 ＝ 在呼叫引擎前把訊號表過濾（被擋的列不給引擎 ⇒ 引擎照原本補位挑下一個候選），⛔ 不複製引擎。

用法（cd ~/tw-p17）：
    PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchLights108 [--procs 3] [--reps 200]   ⇒ backtest/resultsLights108/

══════════ 執行者讀法（寫在跑之前；〔 〕內為另一讀法，逐條在 README 列出）══════════
 L1 原版 ＝ researchT1fix 正式 t1 版（T1 開、停止交易強制出場開）：
      營量 v1 ＝ simulate_mtm(ctx["sig13"], "H60", 20, default_rng(7000＋r), …, log=[], d_max=None, pick="relvol", queue_days=0, stop_force=SF)，r ＝ 0
      營飆 v1 ＝ listexit_lines.sim(ctx, {"stop_force": SF}, r)（H120 N10、default_rng(1000＋r)、t−1 大盤閘 reg[e−1]），r ＝ 0～199
      SF ＝ R.stop_force_days(R.valid_from_data(sorted(closes), mk, cal), w1)（researchT1fix.setup 同式）
 L2 訊號日 ＝ 進場日 e 在引擎日曆上的前一個交易日 e−1（登錄原文；＝ 大盤閘 reg[e−1] 同一口徑）；燈取燈檔該日期那一列。
      〔另一讀法：訊號表 pos 欄（該股自己的訊號 K 棒）——與 e−1 不同的列數照報〕
 L3 燈（燈檔交易日序列上算；「前 N 個交易日」＝ 燈檔的列）：高點亮 ＝ a1|c2|vix；高點新亮 ＝ 亮且前 20 列沒亮；底部亮 ＝ dd|m1|ic；底部新亮 ＝ 亮且前 60 列沒亮。
      A ＝ 高點亮。
      B ＝ s ＝ 最近一次高點新亮（≤ d），d − s ≤ 249，且 [s, d] 沒有底部亮 ⇒ 擋〔另一讀法：(s, d]，即新亮當天的底部燈不算——差異天數照報〕
      C ＝ [d−249, d] 有 top_count ≥ 3。
      D ＝ [d−59, d] 有底部新亮 ⇒ 營飆大盤閘不擋（訊號表改收 reg[e−1] 或 D[e−1]）。
 L4 進場閘：A／B／C ⇒ 訊號表去掉 M[e−1] 的列；D ⇒ 營飆訊號表 ＝ AND 主窗內 (reg[e−1] or D[e−1]) 的列。其餘全照原件（持有、出場、槽數、排序、抽籤種子、成本、強制出場）。
 L5 段：依【進場日】e 落段：探索 2017-03-02～2021-12-30、確認 2022-01-03～2026-08-24（＝ 主窗尾）〔另一讀法：依訊號日〕。
 L6 被擋訊號數 ＝ 原版訊號表中引擎會看的列（xpos ≥ 0）且 M[e−1] 為真；D ＝ AND 主窗內 reg[e−1] 假、D[e−1] 真、xpos ≥ 0 的列（被解閘放行）。全列數（含 xpos ＜ 0）另報。
      另報「原版實際成交（真實價格）的買進中、訊號日燈擋的筆數」。
 L7 獨立段數 ＝ 擋（或解閘）日子的連續段數，以燈檔交易日在訊號日範圍內數：主窗 ＝ cal[w0−1]～cal[w1−1]；各段 ＝ 該段進場日範圍的前一日
      （跨段的連續段兩段都算 1）〔另一讀法：主窗日期 2017-03-02～2026-08-24 直接數〕；D 另報「解閘且大盤閘原本會擋（reg 假）」的段數。
 L8 空槽：交易日 t 開盤成交後（＝ 收盤時）持股數 h(t)；空槽日 ＝ 段內 h(t) ＜ N 的交易日數；空槽·日 ＝ 段內 Σ(N − h(t))。
 L9 頻率表的進場筆數、空槽 ＝ 乾跑（套燈臂）對乾跑（燈全關）；乾跑與真實價格原版的成交清單差異（引擎「現金不足」只在真實價格出現）照報。
 L10 營飆 200 顆：逐顆算、報中位與 P10／P90；差 ＝ 同顆配對（套燈 − 原版）後再取中位與 P10／P90。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import listexit_lines as L
from . import research11 as R
from . import rerun17 as RR
from . import researchT1fix as T
from . import strategy_lock as SLK

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultsLights108")
BOX = "/mnt/d/跨線信箱/_交付-訊號燈套營量營飆108_情報線-20261202-1735"
PREREG = os.path.join(BOX, "prereg_lights_on_ylyf_20261202.md")
LIGHTS = os.path.join(BOX, "lights_daily_20261202.csv")
PREREG_SHA, LIGHTS_SHA = "83ca26eab98dbb99", "dd00104f5bffd628"
SEGS = {"探索": ("2017-03-02", "2021-12-31"), "確認": ("2022-01-01", "2026-08-24")}
ARMS = {"營量": ["A", "B", "C"], "營飆": ["A", "B", "C", "D"]}
STR = {"營量": {"H": "H60", "N": 20}, "營飆": {"H": "H120", "N": 10}}
EXPECT_RUNS = {"A": 37, "B": 6, "C": 4, "D": 4}
_G: dict = {}
LOGF = None


def log(x):
    print(x, flush=True)
    if LOGF:
        with open(LOGF, "a", encoding="utf-8") as f:
            f.write(x + "\n")


def sha16(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def now_tpe():
    return pd.Timestamp.now(tz="Asia/Taipei").strftime("%Y-%m-%d %H:%M")


# ═════════════ 燈 ═════════════
def _prev_any(x, w):
    """[i−w, i−1] 有真。"""
    c = np.r_[0, np.cumsum(x.astype(np.int64))]; i = np.arange(len(x)); lo = np.maximum(i - w, 0)
    return (c[i] - c[lo]) > 0


def _win_any(x, w):
    """[i−w＋1, i] 有真。"""
    c = np.r_[0, np.cumsum(x.astype(np.int64))]; i = np.arange(len(x)); lo = np.maximum(i - w + 1, 0)
    return (c[i + 1] - c[lo]) > 0


def light_masks():
    df = pd.read_csv(LIGHTS, dtype={"date": str})
    dates = pd.DatetimeIndex(pd.to_datetime(df["date"]))
    if not dates.is_monotonic_increasing or dates.has_duplicates:
        raise SystemExit("⛔ 燈檔日期不是嚴格遞增")
    b = lambda c: df[c].astype(int).to_numpy() != 0
    top = b("top_a1") | b("top_c2") | b("top_vix")
    bot = b("bot_dd") | b("bot_vr_m1") | b("bot_vr_ic")
    top_new = top & ~_prev_any(top, 20)
    bot_new = bot & ~_prev_any(bot, 60)
    n = len(df)
    B = np.zeros(n, bool); B_alt = np.zeros(n, bool)
    s = -1; bot_incl = False; bot_excl = False
    for i in range(n):
        if top_new[i]:
            s = i; bot_incl = False; bot_excl = False
        if s >= 0:
            if bot[i]:
                bot_incl = True                    # [s, d]
                if i > s:
                    bot_excl = True                # (s, d]
            live = i - s <= 249
            B[i] = live and not bot_incl
            B_alt[i] = live and not bot_excl
    C = _win_any(df["top_count"].astype(int).to_numpy() >= 3, 250)
    D = _win_any(bot_new, 60)
    M = pd.DataFrame({"A": top, "B": B, "C": C, "D": D, "B_alt": B_alt, "top_new": top_new, "bot_new": bot_new, "bot": bot}, index=dates)
    return M


def runs_in(mask, lo, hi):
    """燈檔交易日 [lo, hi] 內 mask 的連續段數（段頭在範圍外也算 1）＋天數。"""
    m = mask[(mask.index >= lo) & (mask.index <= hi)].to_numpy(bool)
    if not len(m):
        return 0, 0
    starts = m & ~np.r_[False, m[:-1]]
    return int(starts.sum()), int(m.sum())


def run_list(mask, lo, hi):
    m = mask[(mask.index >= lo) & (mask.index <= hi)]
    v = m.to_numpy(bool); idx = m.index
    out = []; i = 0
    while i < len(v):
        if v[i]:
            j = i
            while j + 1 < len(v) and v[j + 1]:
                j += 1
            out.append([str(idx[i].date()), str(idx[j].date()), int(j - i + 1)])
            i = j + 1
        else:
            i += 1
    return out


# ═════════════ 設定 ═════════════
def setup():
    ctx = T.build_ctx(True)
    G = RR._G
    cal = ctx["cal"]; ncal = ctx["ncal"]; w0, w1 = ctx["w0"], ctx["w1"]
    if ncal != len(cal) + 1:
        raise SystemExit("⛔ T1 ncal 不對")
    SF = R.stop_force_days(R.valid_from_data(sorted(ctx["closes"]), ctx["mk"], cal), w1)
    reg = np.asarray(G["regime"], bool)
    M = light_masks()
    # 燈檔 ↔ 引擎日曆
    lo, hi = cal[w0 - 1], cal[w1]
    cal_w = cal[(cal >= lo) & (cal <= hi)]
    lt_w = M.index[(M.index >= lo) & (M.index <= hi)]
    cov = {"引擎日曆（訊號日～主窗尾）天數": int(len(cal_w)), "燈檔同範圍天數": int(len(lt_w)),
           "引擎有、燈檔沒有": [str(d.date()) for d in cal_w.difference(lt_w)], "燈檔有、引擎沒有": [str(d.date()) for d in lt_w.difference(cal_w)]}
    if cov["引擎有、燈檔沒有"]:
        raise SystemExit(f"⛔ 引擎日曆有燈檔沒有的日子：{cov['引擎有、燈檔沒有'][:10]}")
    MC = {}
    for k in ("A", "B", "C", "D", "B_alt"):
        v = M[k].reindex(cal)
        MC[k] = v.fillna(False).to_numpy(bool)        # 主窗外缺日 ⇒ 不用（只取 e−1 ∈ [w0−1, w1−1]）
    AND = ctx["AND"]
    e = AND["entry_pos"].to_numpy(); inwin = (e >= w0) & (e <= w1)
    # 原版訊號表重建閘
    sig_yf0 = AND[reg[e - 1] & inwin]
    if not (sig_yf0.index.equals(ctx["sig"].index) and sig_yf0.equals(ctx["sig"])):
        raise SystemExit("⛔ 重建的營飆訊號表 ≠ ctx['sig']")
    segp = {k: (int(cal.searchsorted(pd.Timestamp(a))), int(cal.searchsorted(pd.Timestamp(b), side="right")) - 1) for k, (a, b) in SEGS.items()}
    segp["主窗"] = (w0, w1)
    if segp["探索"][0] != w0 or segp["確認"][1] != w1 or segp["探索"][1] + 1 != segp["確認"][0]:
        raise SystemExit(f"⛔ 段界不對 {segp}")
    ones = np.ones(ncal)
    _G.update(ctx=ctx, cal=cal, ncal=ncal, w0=w0, w1=w1, SF=SF, reg=reg, M=M, MC=MC, AND=AND, inwin=inwin, segp=segp, cov=cov,
              ONES={s: ones for s in ctx["closes"]}, COST0=R.COST)
    return ctx


def sig_for(sn, arm):
    """arm：off／A／B／C／D。off ＝ 燈全關（四種都不擋、不解閘）。"""
    ctx, MC, reg, AND = _G["ctx"], _G["MC"], _G["reg"], _G["AND"]
    zero = np.zeros(len(_G["cal"]), bool)
    blk = MC[arm] if arm in ("A", "B", "C") else zero
    if sn == "營量":
        base = ctx["sig13"]; e = base["entry_pos"].to_numpy()
        return base[~blk[e - 1]]
    unlock = MC["D"] if arm == "D" else zero
    e = AND["entry_pos"].to_numpy()
    return AND[(reg[e - 1] | unlock[e - 1]) & ~blk[e - 1] & _G["inwin"]]


def dry_sig(sig, H):
    s = sig.copy(); g = s[f"g_{H}"].to_numpy(float).copy(); g[np.isfinite(g)] = 0.0; s[f"g_{H}"] = g
    return s


def _engine(sn, sig, r, cl, op, au):
    if sn == "營量":
        return R.simulate_mtm(sig, "H60", 20, np.random.default_rng(RR.P1_SEED0 + r), cl, op, _G["ncal"], return_equity=True,
                              log=[], d_max=None, pick="relvol", queue_days=0, stop_force=_G["SF"], audit=au)
    return R.simulate_mtm(sig, "H120", 10, np.random.default_rng(RR.P10_SEED0 + r), cl, op, _G["ncal"], return_equity=True,
                          stop_force=_G["SF"], audit=au)


def _audit_sha(au):
    h = hashlib.sha256()
    for a in au:
        h.update(repr(sorted(a.items())).encode())
    return h.hexdigest()[:16]


def _bs(au):
    b = [(int(a["t"]), str(a["sid"])) for a in au if a["side"] == "buy"]
    s = [(int(a["t"]), str(a["sid"])) for a in au if a["side"] == "sell"]
    return b, s


def trades_of(au, cal):
    """audit ⇒ 逐筆（代號、進場日、出場日、權重鍵）；出場 ＝ 同代號進場後第一筆賣出。權重只進 hash（repr），⛔ 不存數值。"""
    open_ = {}; out = []
    for a in au:
        if a["side"] == "buy":
            open_[a["sid"]] = (int(a["t"]), repr(a["target_w"]))
        else:
            t0, w = open_.pop(a["sid"])
            out.append((a["sid"], t0, int(a["t"]), w))
    for s, (t0, w) in open_.items():
        out.append((s, t0, -1, w))
    return sorted(out, key=lambda x: (x[1], x[0]))


def job(a):
    sn, arm, r, mode = a
    au = []
    if mode == "official":                           # researchT1fix._one 的 t1 同一呼叫
        ctx = _G["ctx"]
        if sn == "營量":
            o = R.simulate_mtm(ctx["sig13"], "H60", 20, np.random.default_rng(RR.P1_SEED0 + r), ctx["closes"], ctx["opens"], ctx["ncal"],
                               log=[], d_max=None, pick="relvol", queue_days=0, return_equity=True, stop_force=_G["SF"], audit=au)
        else:
            o = L.sim(ctx, {"stop_force": _G["SF"]}, r, audit=au)
        eqs = hashlib.sha256(np.asarray(o["equity"], float).tobytes()).hexdigest()[:16]
        return sn, arm, r, mode, eqs, au, int(o["first"]), int(o["end"]), int(o["trades"])
    if mode == "new_real":                           # 本檔路徑、燈全關、真實價格（⛔ 只准 off）
        if arm != "off":
            raise RuntimeError("⛔ 真實價格只准跑燈全關")
        ctx = _G["ctx"]
        o = _engine(sn, _G["SIG"][(sn, "off")], r, ctx["closes"], ctx["opens"], au)
        eqs = hashlib.sha256(np.asarray(o["equity"], float).tobytes()).hexdigest()[:16]
        return sn, arm, r, mode, eqs, au, int(o["first"]), int(o["end"]), int(o["trades"])
    # 乾跑：價格 1、g 0、成本 0
    R.COST = 0.0
    try:
        o = _engine(sn, _G["DSIG"][(sn, arm)], r, _G["ONES"], _G["ONES"], au)
    finally:
        R.COST = _G["COST0"]
    return sn, arm, r, mode, None, [{"t": x["t"], "sid": x["sid"], "side": x["side"]} for x in au], int(o["first"]), int(o["end"]), int(o["trades"])


# ═════════════ 頻率 ═════════════
def path_stats(sn, buys, sells):
    N = STR[sn]["N"]; n = _G["ncal"]
    cnt = np.zeros(n + 1)
    for t, _ in buys:
        cnt[t] += 1
    for t, _ in sells:
        cnt[t] -= 1
    hold = np.cumsum(cnt)[:n]
    if hold.max() > N or hold.min() < 0:
        raise RuntimeError(f"⛔ 持股數超出 [0, {N}]")
    out = {}
    for sg, (x, y) in _G["segp"].items():
        h = hold[x:y + 1]
        out[sg] = {"進場": int(sum(x <= t <= y for t, _ in buys)), "空槽日": int((h < N).sum()), "空槽槽日": float((N - h).sum())}
    return out


def seg_of(pos):
    out = {}
    for sg, (x, y) in _G["segp"].items():
        out[sg] = (pos >= x) & (pos <= y)
    return out


def q(v):
    v = np.asarray(v, float)
    return {"中位": float(np.median(v)), "P10": float(np.quantile(v, .1)), "P90": float(np.quantile(v, .9))}


def lock_state(tag):
    diff = SLK.check()
    files = [f"backtest/{m}.py" for m in SLK.closure()]
    st = subprocess.run(["git", "status", "--porcelain", "--"] + files, capture_output=True, text=True, cwd=os.path.dirname(HERE)).stdout.strip()
    dg = SLK.digest()
    log(f"[策略鎖 {tag}] check {diff or '相符'}｜{len(dg)} 支｜git status 鎖內 '{st}'")
    if diff or st:
        raise SystemExit(f"⛔ 策略鎖不符：{diff}｜{st}")
    return {"時點": tag, "台北": now_tpe(), "check": diff, "支數": len(dg), "git_status": st, "sha16": dg}


# ═════════════ 主程式 ═════════════
def main():
    global LOGF
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=3); ap.add_argument("--reps", type=int, default=200)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "run.log")
    open(LOGF, "w").close()
    t00 = time.time()
    log(f"===== researchLights108（等價檢查＋頻率表，乾跑）{now_tpe()}（台北）procs={a.procs} reps={a.reps} =====")
    L0 = lock_state("跑前")
    hp, hl = sha16(PREREG), sha16(LIGHTS)
    log(f"[登錄] sha16 {hp}（應 {PREREG_SHA}）｜[燈檔] sha16 {hl}（應 {LIGHTS_SHA}）")
    if hp != PREREG_SHA or hl != LIGHTS_SHA:
        raise SystemExit("⛔ 登錄或燈檔 sha 不符")
    src = {f: sha16(os.path.join(HERE, f)) for f in ("research11.py", "rerun17.py", "listexit_lines.py", "researchT1fix.py", "researchLights108.py")}
    setup()
    cal, w0, w1, MC, reg, M = _G["cal"], _G["w0"], _G["w1"], _G["MC"], _G["reg"], _G["M"]
    log(f"[setup] 日曆 {len(cal)}（ncal {_G['ncal']}）主窗 {cal[w0].date()}～{cal[w1].date()}｜停止交易股 {len(_G['SF'])}｜段 {_G['segp']}｜燈檔覆蓋 {json.dumps({k: (v if isinstance(v, int) else len(v)) for k, v in _G['cov'].items()}, ensure_ascii=False)}")
    SIG = {}; DSIG = {}
    for sn, arms in ARMS.items():
        for arm in ["off"] + arms:
            SIG[(sn, arm)] = sig_for(sn, arm)
            DSIG[(sn, arm)] = dry_sig(SIG[(sn, arm)], STR[sn]["H"])
    base = {"營量": _G["ctx"]["sig13"], "營飆": _G["ctx"]["sig"]}
    for sn in ARMS:
        if not (SIG[(sn, "off")].index.equals(base[sn].index) and SIG[(sn, "off")].equals(base[sn])):
            raise SystemExit(f"⛔ {sn} 燈全關訊號表 ≠ 原版訊號表")
    _G.update(SIG=SIG, DSIG=DSIG)
    # ── 訊號層（與種子無關）──
    sigrows = {}
    pos_mis = {}
    for sn in ARMS:
        b = base[sn]; e = b["entry_pos"].to_numpy(); H = STR[sn]["H"]
        elig = (b[f"xpos_{H}"].to_numpy() >= 0) & b[f"xpos_{H}"].notna().to_numpy() & b[f"g_{H}"].notna().to_numpy()
        pos_mis[sn] = {"窗內列": int(len(b)), "pos ≠ e−1 列": int((b["pos"].to_numpy() != e - 1).sum()),
                       "其中燈判不同（A/B/C）": {k: int(((b["pos"].to_numpy() != e - 1) & (MC[k][e - 1] != MC[k][b["pos"].to_numpy()])).sum()) for k in ("A", "B", "C")}}
        sgm = seg_of(e)
        for arm in ARMS[sn]:
            for sg, m in sgm.items():
                if arm == "D":
                    A_ = _G["AND"]; ea = A_["entry_pos"].to_numpy(); sga = seg_of(ea)[sg]
                    ela = (A_[f"xpos_{H}"].to_numpy() >= 0) & A_[f"xpos_{H}"].notna().to_numpy() & A_[f"g_{H}"].notna().to_numpy()
                    add = _G["inwin"] & ~reg[ea - 1] & MC["D"][ea - 1] & sga
                    sigrows[(sn, arm, sg)] = {"可進場列": int(elig[m].sum()), "擋或放行_可進場列": int((add & ela).sum()), "擋或放行_全列": int(add.sum()),
                                              "D_放行後訊號表列（可進場）": int(((ea >= 0) & sga & (_G["inwin"] & (reg[ea - 1] | MC["D"][ea - 1])) & ela).sum())}
                else:
                    blk = MC[arm][e - 1]
                    sigrows[(sn, arm, sg)] = {"可進場列": int(elig[m].sum()), "擋或放行_可進場列": int((blk & elig & m).sum()), "擋或放行_全列": int((blk & m).sum())}
    log(f"[pos 與 e−1] {json.dumps(pos_mis, ensure_ascii=False)}")
    # 獨立段數
    RUNS = {}; RUNLIST = {}
    sig_lo = lambda x: cal[x - 1]
    for arm in ("A", "B", "C", "D", "B_alt"):
        RUNS[arm] = {}
        for sg, (x, y) in _G["segp"].items():
            RUNS[arm][sg] = dict(zip(("段數", "天數"), runs_in(M[arm], sig_lo(x), sig_lo(y))))
        RUNS[arm]["主窗_另讀（主窗日期直接數）"] = dict(zip(("段數", "天數"), runs_in(M[arm], cal[w0], cal[w1])))
        RUNLIST[arm] = run_list(M[arm], sig_lo(w0), sig_lo(w1))
    # D 有效（reg 假且解閘）
    dd = pd.Series(MC["D"][: len(cal)] & ~reg, index=cal)
    RUNS["D_有效（解閘且大盤閘原本擋）"] = {sg: dict(zip(("段數", "天數"), runs_in(dd, sig_lo(x), sig_lo(y)))) for sg, (x, y) in _G["segp"].items()}
    RUNLIST["D_有效"] = run_list(dd, sig_lo(w0), sig_lo(w1))
    # B 兩讀法差異天數（主窗）
    bdiff = int((M["B"] != M["B_alt"])[(M.index >= sig_lo(w0)) & (M.index <= sig_lo(w1))].sum())
    log(f"[獨立段數 主窗] " + "、".join(f"{k} {RUNS[k]['主窗']['段數']} 段／{RUNS[k]['主窗']['天數']} 天" for k in ("A", "B", "C", "D", "B_alt"))
        + f"｜D 有效 {RUNS['D_有效（解閘且大盤閘原本擋）']['主窗']}｜B 兩讀法差 {bdiff} 天")
    # ── 引擎 ──
    reps = {"營量": [0], "營飆": list(range(a.reps))}
    jobs = []
    for sn in ARMS:
        for r in reps[sn]:
            jobs += [(sn, "off", r, "official"), (sn, "off", r, "new_real"), (sn, "off", r, "dry")]
            jobs += [(sn, arm, r, "dry") for arm in ARMS[sn]]
    log(f"[引擎] {len(jobs)} 次")
    t0 = time.time()
    with Pool(a.procs) as pool:
        res = pool.map(job, jobs, chunksize=4)
    log(f"[引擎] 完成 {time.time() - t0:.0f}s")
    RES = {(sn, arm, r, mode): (eqs, au, f, e_, tr) for sn, arm, r, mode, eqs, au, f, e_, tr in res}
    # ── 等價檢查 ──
    ref = pd.read_csv(os.path.join(HERE, "resultsT1fix", "seeds.csv.gz"), dtype={"eq_sha": str})
    ref = ref[ref["var"] == "t1"]
    EQ = {}
    off_trades = []
    for sn, key in (("營量", "c13"), ("營飆", "c1")):
        rf = ref[ref["key"] == key].set_index("r")
        n_tr = n_same = 0; bad_seed = []; sha_off = 0; sha_new = 0; aud_same = 0; meta_same = 0
        allh = hashlib.sha256()
        for r in reps[sn]:
            eo, auo, fo, eno, tro = RES[(sn, "off", r, "official")]
            en, aun, fn, enn, trn = RES[(sn, "off", r, "new_real")]
            sha_off += eo == str(rf.at[r, "eq_sha"]); sha_new += en == str(rf.at[r, "eq_sha"])
            meta_same += (fo, eno, tro) == (fn, enn, trn) == (int(rf.at[r, "first"]), int(rf.at[r, "end"]), int(rf.at[r, "trades"]))
            aud_same += _audit_sha(auo) == _audit_sha(aun) and len(auo) == len(aun)
            To, Tn = trades_of(auo, cal), trades_of(aun, cal)
            n_tr += len(To); n_same += sum(x == y for x, y in zip(To, Tn)) if len(To) == len(Tn) else 0
            if To != Tn:
                bad_seed.append(r)
            allh.update(repr([(s, a_, b_, w) for s, a_, b_, w in Tn]).encode())
            if r == 0:
                off_trades += [{"策略": sn, "r": r, "代號": s, "進場日": str(cal[a_].date()), "出場日": (str(cal[b_].date()) if 0 <= b_ < len(cal) else ("墊檔日" if b_ == len(cal) else "未出")),
                                "進場位置": a_, "出場位置": b_} for s, a_, b_, w in Tn]
        nseed = len(reps[sn])
        EQ[sn] = {"顆數": nseed, "正式路徑 eq_sha ＝ resultsT1fix t1": f"{sha_off}/{nseed}", "本檔燈全關 eq_sha ＝ resultsT1fix t1": f"{sha_new}/{nseed}",
                  "first／end／trades 三者相同": f"{meta_same}/{nseed}", "audit 全欄逐筆相同（hash）": f"{aud_same}/{nseed}",
                  "逐筆交易比對筆數": n_tr, "逐筆相同筆數": n_same, "不同的顆": bad_seed[:20], "逐筆（代號、進場、出場、權重）hash": allh.hexdigest()[:16],
                  "對照": f"resultsT1fix/seeds.csv.gz key={key} var=t1"}
        # 乾跑 vs 真實價格（燈全關）
        nd = 0; ndt = 0; first_div = []
        for r in reps[sn]:
            bo, so = _bs(RES[(sn, "off", r, "official")][1]); bd, sd = _bs(RES[(sn, "off", r, "dry")][1])
            if (bo, so) != (bd, sd):
                nd += 1; ndt += len(set(bo) ^ set(bd))
                fd = next((i for i, (x, y) in enumerate(zip(sorted(bo), sorted(bd))) if x != y), min(len(bo), len(bd)))
                first_div.append(str(cal[sorted(bo)[fd][0]].date()) if fd < len(bo) else None)
        EQ[sn]["乾跑（燈全關）vs 真實價格原版"] = {"成交清單不同的顆": nd, "買進對稱差筆數合計": ndt, "第一個分歧日（前 10）": first_div[:10]}
    ok = all(EQ[sn]["逐筆相同筆數"] == EQ[sn]["逐筆交易比對筆數"] and not EQ[sn]["不同的顆"]
             and EQ[sn]["正式路徑 eq_sha ＝ resultsT1fix t1"] == EQ[sn]["本檔燈全關 eq_sha ＝ resultsT1fix t1"] == f"{len(reps[sn])}/{len(reps[sn])}" for sn in ARMS)
    log(f"[等價檢查 seq377] {'通過' if ok else '⛔ 不通過'}｜{json.dumps(EQ, ensure_ascii=False)}")
    # ── 乾跑頻率 ──
    rows = []
    viol = {}
    for sn in ARMS:
        N = STR[sn]["N"]
        PS = {(arm, r): path_stats(sn, *_bs(RES[(sn, arm, r, "dry")][1])) for arm in ["off"] + ARMS[sn] for r in reps[sn]}
        PR = {r: path_stats(sn, *_bs(RES[(sn, "off", r, "official")][1])) for r in reps[sn]}
        for arm in ARMS[sn]:
            # 閘有沒有守住
            v = 0
            for r in reps[sn]:
                for t, s in _bs(RES[(sn, arm, r, "dry")][1])[0]:
                    if arm == "D":
                        v += not (reg[t - 1] or MC["D"][t - 1])
                    else:
                        v += bool(MC[arm][t - 1])
            viol[f"{sn}{arm}"] = v
            for sg in ("探索", "確認", "主窗"):
                x, y = _G["segp"][sg]
                row = {"策略": sn, "格": arm, "段": sg, "N": N, "顆數": len(reps[sn]), **sigrows[(sn, arm, sg)]}
                key_ = "主窗" if sg == "主窗" else sg
                row["獨立段數"] = RUNS[arm][key_]["段數"]; row["擋或解閘天數（燈檔）"] = RUNS[arm][key_]["天數"]
                if arm == "D":
                    row["D_有效段數"] = RUNS["D_有效（解閘且大盤閘原本擋）"][key_]["段數"]; row["D_有效天數"] = RUNS["D_有效（解閘且大盤閘原本擋）"][key_]["天數"]
                if arm == "B":
                    row["B另讀_段數"] = RUNS["B_alt"][key_]["段數"]; row["B另讀_天數"] = RUNS["B_alt"][key_]["天數"]
                # 原版真實成交被擋／乾跑放行成交
                hit = []
                for r in reps[sn]:
                    if arm == "D":
                        bd = _bs(RES[(sn, "D", r, "dry")][1])[0]
                        hit.append(sum((x <= t <= y) and (not reg[t - 1]) for t, _ in bd))
                    else:
                        bo = _bs(RES[(sn, "off", r, "official")][1])[0]
                        hit.append(sum((x <= t <= y) and bool(MC[arm][t - 1]) for t, _ in bo))
                lab = "放行訊號實際進場（乾跑）" if arm == "D" else "原版實際買進中被擋（真實價格）"
                for k_, vv in q(hit).items():
                    row[f"{lab}_{k_}"] = vv
                for met in ("進場", "空槽日", "空槽槽日"):
                    g_ = [PS[(arm, r)][sg][met] for r in reps[sn]]; o_ = [PS[("off", r)][sg][met] for r in reps[sn]]
                    d_ = [gg - oo for gg, oo in zip(g_, o_)]
                    for nm, vv in (("套燈", g_), ("原版乾跑", o_), ("差", d_)):
                        for k_, val in q(vv).items():
                            row[f"{met}_{nm}_{k_}"] = val
                    for k_, val in q([PR[r][sg][met] for r in reps[sn]]).items():
                        row[f"{met}_原版真實_{k_}"] = val
                row["段交易日"] = y - x + 1
                rows.append(row)
    log(f"[閘守住檢查：套燈乾跑買進落在被擋訊號日的筆數（應 0）] {viol}")
    if any(viol.values()):
        raise SystemExit("⛔ 閘沒守住")
    FT = pd.DataFrame(rows)
    FT.to_csv(os.path.join(OUT, "freq.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(off_trades).to_csv(os.path.join(OUT, "trades_off_r0.csv"), index=False, encoding="utf-8-sig")
    L1 = lock_state("跑後")
    same_lock = L0["sha16"] == L1["sha16"]
    J = {"件": "研究 #108 訊號燈套營量營飆：等價檢查（seq377）＋訊號層頻率表（乾跑，seq366）", "台北": now_tpe(),
         "登錄sha16": hp, "燈檔sha16": hl, "裁定": "seq537-A", "程式sha16": src, "等價檢查通過": ok, "等價檢查": EQ,
         "閘守住（應全 0）": viol, "訊號日 pos vs e−1": pos_mis, "燈檔覆蓋": _G["cov"], "段界": {k: [str(cal[x].date()), str(cal[y].date())] for k, (x, y) in _G["segp"].items()},
         "獨立段數": RUNS, "獨立段數_情報線預期（主窗）": EXPECT_RUNS, "B兩讀法差異天數_主窗": bdiff, "段列表_主窗": RUNLIST,
         "停止交易股": len(_G["SF"]), "策略鎖": {"跑前": L0, "跑後": L1, "25支sha前後相同": same_lock}, "秒": round(time.time() - t00),
         "註": ["⛔ 未算、未印、未存任何本件報酬／年化／回落／淨值／比值；真實價格只跑燈全關（原版本身），權益只比 eq_sha",
               "頻率表的進場、空槽 ＝ 乾跑（價格 1、成本 0）；原版真實價格的同欄並列（乾跑無「現金不足」）"]}
    json.dump(J, open(os.path.join(OUT, "equiv.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    log(f"[完成] {time.time() - t00:.0f}s｜策略鎖前後相同 {same_lock}")


if __name__ == "__main__":
    main()
