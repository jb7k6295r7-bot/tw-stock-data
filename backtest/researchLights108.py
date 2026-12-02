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


# ═════════════ 主程式（乾跑；預設）═════════════
def main_dry(a):
    global LOGF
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


# ═══════════════════════════════════════════════════════════════════════════════════════════════
# 報酬段（裁定 seq538 核可跑報酬；⛔ 套燈格的真實價格只在 --real --ruling seq538 時跑——由回測線本 session 下指令）
# ═══════════════════════════════════════════════════════════════════════════════════════════════
"""
══════════ 報酬段讀法（寫在跑任何套燈報酬之前，2026-12-02 晚；〔 〕內為另一讀法）══════════
 R1 年化、回落 ＝ rerun17.win_metrics(eq, first, end, x, y)（＝ researchT1fix／YLSell5 port_metrics 同式；段 [x, y] 為進場日段界，
      以 eq[x] 為起點、(y−x＋1)／245 年；主窗 ＝ resultsT1fix 正式口徑）；比值 ＝ 年化 ÷ |回落|。
      營飆 200 顆：年化中位、回落中位各自取中位，比值 ＝ 年化中位 ÷ |回落中位|（⛔ 不是逐顆比值的中位；rerun17 慣例）；另報 P10／P90。
 R2 合格（登錄 §三，基準 ＝ 同引擎原版燈全關）：主窗 年化 ＞ 原版 且 比值 ≥ 原版。判定欄只填營量 A、營飆 A（seq537 條件 2）；
      B／C／D 填「只描述（段數<24，seq537）」。探索、確認兩段的「年化 ＞ 原版 且 比值 ≥ 原版」另列（seq537 條件 3：A 兩段方向不一致 ⇒ 判語最多另列）。
      對 0050：researchT1fix.label（年化 ＞ 0.24020209886370614 且 比值 ≥ 0.7073712681980713 ⇒ 合格；只過第一條 ⇒ 另列），只主窗。
 R3 假訊號：該格的擋（D 為解閘）日子，在主窗訊號日範圍 [w0−1, w1−1]（2313 個交易日）內環移 k 日（np.roll，窗外不動）；
      k ＝ default_rng(108538).choice(1..2312, 50, 不放回)，七格共用同一組 50 個 k（寫進輸出）〔另一讀法：每格各抽、或排除小位移——登錄沒寫，不採〕。
      營飆每次用同一批 20 顆：r ＝ 0, 10, 20, …, 190（固定等距）；合格與否 ＝ 環移後 20 顆中位 vs 原版【同 20 顆】中位（主窗，R2 同式）
      〔另一讀法：vs 原版 200 顆中位——並列一欄〕；營量 r ＝ 0。合格比例 ＝ 50 次中合格次數 ÷ 50；≤ 10% 才可寫「比亂擋好」（且該格本身合格）。
 R4 擋掉那些筆的淨報酬（登錄 §三另報）：原版（真實價格、燈全關）實際買進中、訊號日 t−1 燈擋的那些筆；D ＝ 套 D 後實際買進中 reg[t−1] 為假（被放行）的那些筆。
      每筆淨報酬 ＝ 賣出金額 ÷ 買進金額 − 1 − COST（＝ 引擎入帳 amt×(1＋gross−COST)）；依進場日落段；
      營飆：逐顆平均 ⇒ 200 顆中位與 P10／P90；另報合併去重（代號, 進場）的平均。T1 墊檔日出場（資料尾仍持有）與停止交易強制出場的筆數另報（照同式算）。
 R5 真實價格的進場筆數、空槽日（主報持股 ＜ N 日數，附 Σ(N − 持股)；seq538 二 1）＝ path_stats 同式。
"""
REAL_RULING = "seq538"
PLACEBO_SEED, PLACEBO_N = 108538, 50
YF20 = list(range(0, 200, 10))
FIXTURE_OUT = "fixture.json"


def ratio(c, m):
    return c / abs(m) if (np.isfinite(c) and np.isfinite(m) and m < 0) else float("nan")


def better(c, m, c0, m0):
    return bool(c > c0 and ratio(c, m) >= ratio(c0, m0))


def roll_mask(m, w0, w1, k):
    """主窗訊號日 [w0−1, w1−1] 內環移 k 日；窗外不動。"""
    out = np.asarray(m, bool).copy()
    a, b = w0 - 1, w1                                  # [a, b)
    out[a:b] = np.roll(out[a:b], k)
    return out


def placebo_shifts(w0, w1):
    Lw = w1 - w0 + 1
    return [int(x) for x in np.random.default_rng(PLACEBO_SEED).choice(np.arange(1, Lw), PLACEBO_N, replace=False)]


def sig_with_mask(sn, arm, mask):
    """arm A／B／C ⇒ mask 為擋日；D ⇒ mask 為解閘日（營飆）。與 sig_for 同式，只換 mask。"""
    ctx, reg, AND = _G["ctx"], _G["reg"], _G["AND"]
    zero = np.zeros(len(mask), bool)
    blk = mask if arm in ("A", "B", "C") else zero
    if sn == "營量":
        base = ctx["sig13"]; e = base["entry_pos"].to_numpy()
        return base[~blk[e - 1]]
    unlock = mask if arm == "D" else zero
    e = AND["entry_pos"].to_numpy()
    return AND[(reg[e - 1] | unlock[e - 1]) & ~blk[e - 1] & _G["inwin"]]


def trade_nets(au, cost):
    """audit ⇒ [(代號, 進場 t, 出場 t, 淨報酬)]；淨 ＝ 賣金額 ÷ 買金額 − 1 − cost。未出場 ⇒ 出場 −1、淨 NaN。"""
    open_ = {}; out = []
    for a in au:
        if a["side"] == "buy":
            open_[a["sid"]] = (int(a["t"]), float(a["amt"]))
        else:
            t0, amt = open_.pop(a["sid"])
            out.append((a["sid"], t0, int(a["t"]), float(a["amt"]) / amt - 1.0 - cost))
    for s, (t0, amt) in open_.items():
        out.append((s, t0, -1, float("nan")))
    return out


def job_real(a):
    """真實價格一條路徑 ⇒ 段指標（年化、回落）、path_stats、指定筆的淨報酬；⛔ 不回傳權益。"""
    sn, arm, sh, r = a
    ctx = _G["ctx"]; au = []
    sig = _G["SIG"][(sn, arm)] if sh is None else _G["SIGX"][(sn, arm, sh)]
    if _G.get("REAL_DRY"):                           # 管線自測：價格 1、g 0、成本 0（⛔ 不是報酬）
        R.COST = 0.0
        try:
            o = _engine(sn, dry_sig(sig, STR[sn]["H"]), r, _G["ONES"], _G["ONES"], au)
        finally:
            R.COST = _G["COST0"]
    else:
        if arm != "off" and not _G.get("REAL_OK"):
            raise RuntimeError("⛔ 套燈格真實價格只准 --real --ruling seq538")
        o = _engine(sn, sig, r, ctx["closes"], ctx["opens"], au)
    eq = np.asarray(o["equity"], float)
    met = {sg: tuple(float(v) for v in RR.win_metrics(eq, o["first"], o["end"], x, y)[:2]) for sg, (x, y) in _G["segp"].items()}
    eqs = hashlib.sha256(eq.tobytes()).hexdigest()[:16] if arm == "off" else None
    del eq
    out = {"sn": sn, "arm": arm, "sh": sh, "r": r, "met": met, "eq_sha": eqs, "sf_n": int(o.get("x_stop_force_n", -1))}
    if sh is None:
        b, s = _bs(au)
        out["ps"] = path_stats(sn, b, s)
        out["nets"] = trade_nets(au, R.COST)
    return out


def blocked_nets(nets, sel):
    """sel(t) ⇒ 該筆是否計入；回 {段: [淨報酬]}（依進場日）＋截尾、強制出場計數。"""
    ncal_c = len(_G["cal"]); SF = _G["SF"]
    out = {}
    for sg, (x, y) in _G["segp"].items():
        v = [(s, t0, t1, n) for s, t0, t1, n in nets if x <= t0 <= y and sel(t0)]
        out[sg] = {"淨": [n for *_, n in v], "鍵": [(s, t0) for s, t0, *_ in v],
                   "墊檔日出場": sum(t1 >= ncal_c for _, _, t1, _ in v), "強制出場": sum((s in SF and t1 == SF[s] + 1) for s, _, t1, _ in v),
                   "未出場": sum(t1 < 0 for _, _, t1, _ in v)}
    return out


def _mean(v):
    v = [x for x in v if np.isfinite(x)]
    return float(np.mean(v)) if v else float("nan")


def fixture(a):
    """合成 fixture（不讀任何本件真實價格）：F1 年化／回落、F2 環移、F3 引擎＋閘＋補位＋逐筆淨報酬＋權益、F4 位移清單。"""
    global LOGF
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "fixture.log"); open(LOGF, "w").close()
    res = {}

    def ok(name, cond, detail=""):
        res[name] = {"通過": bool(cond), "說明": str(detail)}
        log(f"  [{'✔' if cond else '✘'}] {name} {detail}")

    # F1：win_metrics 對已知答案
    t = np.arange(600, dtype=float); eq = 1.001 ** t; eq[400:] *= 0.8
    w0, w1 = 100, 549
    c, m, _ = RR.win_metrics(eq, 0, 600, w0, w1)
    c_exp = (eq[w1] / eq[w0]) ** (245.0 / (w1 - w0 + 1)) - 1.0
    c_exp2 = (0.8 * 1.001 ** (w1 - w0)) ** (245.0 / 450) - 1.0
    m_exp = 0.8 * 1.001 - 1.0
    ok("F1a 年化 ＝ (eq[w1]/eq[w0])^(245/天數) − 1", abs(c - c_exp) < 1e-12 and abs(c - c_exp2) < 1e-12, f"{c!r} vs {c_exp2!r}")
    ok("F1b 回落 ＝ 0.8×1.001 − 1（峰 399、谷 400）", abs(m - m_exp) < 1e-12, f"{m!r} vs {m_exp!r}")
    ok("F1c 比值 ＝ 年化 ÷ |回落|；回落 ≥ 0 ⇒ NaN", abs(ratio(c, m) - c / abs(m_exp)) < 1e-9 and np.isnan(ratio(0.1, 0.0)))
    ok("F1d 合格式：年化較高但比值較低 ⇒ 不合格；兩者都高 ⇒ 合格", (not better(0.30, -0.40, 0.25, -0.30)) and better(0.30, -0.30, 0.25, -0.30))
    # F2：環移
    msk = np.zeros(50, bool); msk[[5, 6, 7, 20, 30, 31, 48]] = True
    r_ = roll_mask(msk, 10, 40, 3)                     # 窗 [9, 40)
    exp = msk.copy(); exp[9:40] = np.roll(msk[9:40], 3)
    ok("F2a 環移只在 [w0−1, w1−1]，窗外不動、窗內 ＝ np.roll", np.array_equal(r_, exp) and np.array_equal(r_[:9], msk[:9]) and np.array_equal(r_[40:], msk[40:]))
    ok("F2b 環移保留窗內天數；k ＝ 窗長 ⇒ 原樣", r_[9:40].sum() == msk[9:40].sum() and np.array_equal(roll_mask(msk, 10, 40, 31), msk))
    r10 = roll_mask(msk, 10, 40, 10)
    ok("F2c 手算：窗 [9, 39] 內 {20, 30, 31} 移 10 ⇒ {30, 9, 10}（尾端繞回窗頭）；窗外 {5, 6, 7, 48} 不動",
       set(np.flatnonzero(r10)) == {5, 6, 7, 48, 30, 9, 10}, f"{sorted(np.flatnonzero(r10).tolist())}")
    ks = placebo_shifts(523, 2835)
    ok("F4 位移：50 個、不重複、1 ≤ k ≤ 2312、固定種子可重現", len(ks) == 50 and len(set(ks)) == 50 and min(ks) >= 1 and max(ks) <= 2312 and ks == placebo_shifts(523, 2835),
       f"前 5 {ks[:5]}")
    # F3：合成引擎（營量規則：H60、20 槽、relvol 排序、停止交易強制出場開但空）
    ncal = 400; e = 100; x = 160
    sids = [f"S{i:02d}" for i in range(22)]
    rets = {s: 0.01 * (i - 5) for i, s in enumerate(sids)}       # 已知每筆毛報酬
    cl, op = {}, {}
    for s in sids:
        c_ = np.full(ncal, 10.0); c_[x:] = 10.0 * (1 + rets[s]); cl[s] = c_; op[s] = np.full(ncal, 10.0)
    sig = pd.DataFrame({"sid": sids, "k": e - 1, "pos": e - 1, "entry_pos": e, "month": "2020-01",
                        "g_H60": [rets[s] for s in sids], "xpos_H60": x, "relvol": np.arange(22, 0, -1, dtype=float),
                        "g_H120": 0.0, "xpos_H120": x})
    saved = dict(_G)
    try:
        _G.clear(); _G.update(ncal=ncal, SF={}, cal=pd.DatetimeIndex(pd.bdate_range("2020-01-01", periods=ncal)),
                              segp={"全": (e, ncal - 2)})
        blk = np.zeros(ncal, bool)
        au0 = []; o0 = _engine("營量", sig, 0, cl, op, au0)
        b0, s0 = _bs(au0)
        ok("F3a 燈全關：relvol 前 20 檔進場（S00～S19）", sorted(s for _, s in b0) == sids[:20], f"{len(b0)} 筆")
        blk[e - 1] = True
        sig_b = sig[~(blk[sig["entry_pos"].to_numpy() - 1] & (sig["sid"] == "S03").to_numpy())]   # 只擋 S03 那一列
        au1 = []; o1 = _engine("營量", sig_b, 0, cl, op, au1)
        b1, _ = _bs(au1)
        ok("F3b 擋掉 S03 ⇒ 引擎補位第 21 名 S20（＝ 被擋的槽照原本補位）", sorted(s for _, s in b1) == sorted(set(sids[:21]) - {"S03"}))
        nets = trade_nets(au0, R.COST)
        ok("F3c 逐筆淨報酬 ＝ 毛報酬 − COST（全 20 筆）", all(abs(n - (rets[s] - R.COST)) < 1e-12 for s, _, _, n in nets) and len(nets) == 20,
           f"COST {R.COST}")
        eqf = np.asarray(o0["equity"], float)
        exp_end = 1.0 + sum((rets[s] - R.COST) / 20 for s in sids[:20])
        ok("F3d 權益：全部出場後 ＝ 1 ＋ Σ(毛 − COST)/20；出場前市值 ＝ 1 ＋ Σ毛/20", abs(eqf[x] - exp_end) < 1e-12 and abs(eqf[x - 1] - 1.0) < 1e-12,
           f"{eqf[x]!r} vs {exp_end!r}")
        bn = blocked_nets(nets, lambda t0: bool(blk[t0 - 1]))
        ok("F3e 擋掉那些筆的淨報酬：訊號日擋 ⇒ 全 20 筆計入、平均 ＝ 手算", len(bn["全"]["淨"]) == 20 and
           abs(_mean(bn["全"]["淨"]) - np.mean([rets[s] - R.COST for s in sids[:20]])) < 1e-12)
        c0_, m0_, _ = RR.win_metrics(eqf, o0["first"], o0["end"], 0, ncal - 2)
        ok("F3f 引擎權益走 win_metrics 與手算一致", abs(c0_ - ((eqf[ncal - 2] / eqf[0]) ** (245 / (ncal - 1)) - 1)) < 1e-12)
        # 營飆規則：抽籤、10 槽；擋掉後仍只從未擋的挑
        au2 = []; _engine("營飆", sig_b.assign(xpos_H120=x, g_H120=sig_b["g_H60"]), 3, cl, op, au2)
        b2, _ = _bs(au2)
        ok("F3g 營飆規則：10 檔、都不是被擋的 S03", len(b2) == 10 and "S03" not in {s for _, s in b2})
    finally:
        _G.clear(); _G.update(saved)
    allok = all(v["通過"] for v in res.values())
    json.dump({"台北": now_tpe(), "全過": allok, "結果": res, "位移": ks}, open(os.path.join(OUT, FIXTURE_OUT), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"[fixture] {'全過' if allok else '⛔ 有不過'}")
    if not allok:
        raise SystemExit(1)


def verify_off(a):
    """燈全關 ＋ 真實價格（＝ 原版本身）：主窗年化、回落 ＝ resultsT1fix 正式（逐顆 repr、中位 repr）；0050 錨核對。只報相等與否。"""
    global LOGF
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "verify_off.log"); open(LOGF, "w").close()
    L0 = lock_state("跑前")
    setup()
    _G["SIG"] = {(sn, "off"): sig_for(sn, "off") for sn in ARMS}
    jobs = [("營量", "off", None, 0)] + [("營飆", "off", None, r) for r in range(a.reps)]
    t0 = time.time()
    with Pool(a.procs) as pool:
        res = pool.map(job_real, jobs, chunksize=4)
    sec = time.time() - t0
    S = json.load(open(os.path.join(HERE, "resultsT1fix", "summary.json"), encoding="utf-8"))
    off = {r_["key"]: r_ for r_ in S["格"]}
    sd = pd.read_csv(os.path.join(HERE, "resultsT1fix", "seeds.csv.gz"), dtype={"eq_sha": str}, float_precision="round_trip")
    sd = sd[sd["var"] == "t1"]
    out = {}
    for sn, key in (("營量", "c13"), ("營飆", "c1")):
        rr = [x for x in res if x["sn"] == sn]
        ref = sd[sd["key"] == key].set_index("r")
        seed_ok = sum(repr(x["met"]["主窗"][0]) == repr(float(ref.at[x["r"], "cagr"])) and repr(x["met"]["主窗"][1]) == repr(float(ref.at[x["r"], "mdd"]))
                      and x["eq_sha"] == str(ref.at[x["r"], "eq_sha"]) for x in rr)
        cm = float(np.median([x["met"]["主窗"][0] for x in rr])); mm = float(np.median([x["met"]["主窗"][1] for x in rr]))
        # 營量 relvol 無抽籤 ⇒ 正式 200 顆全同；r0 ＝ 正式中位
        out[sn] = {"逐顆 年化／回落／eq_sha 逐位元相同": f"{seed_ok}/{len(rr)}",
                   "中位 年化 ＝ resultsT1fix summary t1_年化（repr）": repr(cm) == repr(float(off[key]["t1_年化"])),
                   "中位 回落 ＝ resultsT1fix summary t1_回落（repr）": repr(mm) == repr(float(off[key]["t1_回落"]))}
    cal, w0, w1 = _G["cal"], _G["w0"], _G["w1"]
    bw = RR.bench_row(cal, RR.load_bench(cal), w0, w1 + 1)
    anc = {"0050 主窗 bench_row ＝ rerun17.ANCHOR（repr）": repr(bw["cagr"]) == repr(RR.ANCHOR[0]) and repr(bw["mdd"]) == repr(RR.ANCHOR[1]),
           "researchT1fix.C50 ＝ ANCHOR 年化": T.C50 == RR.ANCHOR[0],
           "researchT1fix.R50 ＝ ANCHOR 年化 ÷ |回落|（差 < 1e-15）": abs(T.R50 - RR.ANCHOR[0] / abs(RR.ANCHOR[1])) < 1e-15,
           "登錄 24.02% ＝ round(C50×100, 2)": round(T.C50 * 100, 2) == 24.02, "登錄 0.7074 ＝ round(R50, 4)": round(T.R50, 4) == 0.7074,
           "resultsT1fix summary 判準 ＝ C50／R50": S["判準"] == {"C50": T.C50, "R50": T.R50}, "出處": "rerun17.ANCHOR（P17 W0 釘死值）、researchT1fix.C50／R50、resultsT1fix/summary.json 判準"}
    L1 = lock_state("跑後")
    J = {"台北": now_tpe(), "原版真實價格對 resultsT1fix": out, "0050 錨": anc, "200 顆＋r0 秒": round(sec, 1), "procs": a.procs,
         "策略鎖前後相同": L0["sha16"] == L1["sha16"], "註": "⛔ 只存相等與否，不存數值"}
    json.dump(J, open(os.path.join(OUT, "verify_off.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"[verify_off] {json.dumps(J, ensure_ascii=False)}")


def main_real(a):
    """正式報酬（⛔ 只由回測線本 session 下；需 --real --ruling seq538）。"""
    global LOGF, OUT
    pipe_dry = bool(a.pipeline_dry)
    if pipe_dry:                                     # 管線自測：乾跑價格、輸出到另一夾（⛔ 不是交件）
        OUT = a.pipeline_dry
    elif a.ruling != REAL_RULING:
        raise SystemExit(f"⛔ --real 需要 --ruling {REAL_RULING}")
    os.makedirs(OUT, exist_ok=True); LOGF = os.path.join(OUT, "real.log"); open(LOGF, "w").close()
    t00 = time.time()
    log(f"===== researchLights108 --real（裁定 {REAL_RULING}）{now_tpe()}（台北）procs={a.procs} reps={a.reps} placebo={a.placebo} =====")
    L0 = lock_state("跑前")
    if sha16(PREREG) != PREREG_SHA or sha16(LIGHTS) != LIGHTS_SHA:
        raise SystemExit("⛔ 登錄或燈檔 sha 不符")
    setup()
    cal, w0, w1, MC, reg = _G["cal"], _G["w0"], _G["w1"], _G["MC"], _G["reg"]
    SIG = {(sn, arm): sig_for(sn, arm) for sn in ARMS for arm in ["off"] + ARMS[sn]}
    for sn, b in (("營量", _G["ctx"]["sig13"]), ("營飆", _G["ctx"]["sig"])):
        if not SIG[(sn, "off")].equals(b):
            raise SystemExit("⛔ 燈全關訊號表 ≠ 原版")
    ks = placebo_shifts(w0, w1)[: a.placebo]
    SIGX = {}
    for sn in ARMS:
        for arm in ARMS[sn]:
            for i, k in enumerate(ks):
                SIGX[(sn, arm, i)] = sig_with_mask(sn, arm, roll_mask(MC[arm], w0, w1, k))
    _G.update(SIG=SIG, SIGX=SIGX, REAL_OK=not pipe_dry, REAL_DRY=pipe_dry, ONES={s: np.ones(_G["ncal"]) for s in _G["ctx"]["closes"]})
    reps = {"營量": [0], "營飆": list(range(a.reps))}
    jobs = [(sn, arm, None, r) for sn in ARMS for arm in ["off"] + ARMS[sn] for r in reps[sn]]
    pr = {"營量": [0], "營飆": [r for r in YF20 if r < a.reps]}
    jobs += [(sn, arm, i, r) for sn in ARMS for arm in ARMS[sn] for i in range(len(ks)) for r in pr[sn]]
    log(f"[引擎] {len(jobs)} 次（正式 {sum(j[2] is None for j in jobs)}、假訊號 {sum(j[2] is not None for j in jobs)}）")
    t0 = time.time()
    with Pool(a.procs) as pool:
        res = pool.map(job_real, jobs, chunksize=4)
    log(f"[引擎] 完成 {time.time() - t0:.0f}s")
    RES = {(x["sn"], x["arm"], x["sh"], x["r"]): x for x in res}
    # 原版閘：燈全關 eq_sha ＝ resultsT1fix
    sd = pd.read_csv(os.path.join(HERE, "resultsT1fix", "seeds.csv.gz"), dtype={"eq_sha": str})
    sd = sd[sd["var"] == "t1"]
    for sn, key in (("營量", "c13"), ("營飆", "c1")):
        ref = sd[sd["key"] == key].set_index("r")
        bad = [r for r in reps[sn] if RES[(sn, "off", None, r)]["eq_sha"] != str(ref.at[r, "eq_sha"])]
        if bad and not pipe_dry:
            raise SystemExit(f"⛔ {sn} 燈全關 eq_sha ≠ resultsT1fix：{bad[:10]}")
    log("[閘] 管線自測（乾跑價格）：eq_sha 閘略過" if pipe_dry else "[閘] 燈全關 eq_sha ＝ resultsT1fix（營量 r0、營飆全部）")
    # 逐顆
    seeds = []
    for (sn, arm, sh, r), x in RES.items():
        for sg, (c, m) in x["met"].items():
            seeds.append({"策略": sn, "格": arm, "假訊號位移序": -1 if sh is None else sh, "位移k": None if sh is None else ks[sh], "r": r, "段": sg,
                          "年化": c, "回落": m, "強制出場": x["sf_n"]})
    SD = pd.DataFrame(seeds)
    SD.to_csv(os.path.join(OUT, "real_seeds.csv.gz"), index=False)
    def med(sn, arm, sg, rs, sh=None):
        cs = [RES[(sn, arm, sh, r)]["met"][sg][0] for r in rs]; ms = [RES[(sn, arm, sh, r)]["met"][sg][1] for r in rs]
        return float(np.median(cs)), float(np.median(ms)), cs, ms
    # 正式格
    rows = []; PLB = []; BL = []
    for sn in ARMS:
        N = STR[sn]["N"]; rs = reps[sn]
        for arm in ARMS[sn]:
            # 假訊號
            c0_20, m0_20, *_ = med(sn, "off", "主窗", pr[sn]); c0_all, m0_all, *_ = med(sn, "off", "主窗", rs)
            hits20 = hitsall = 0
            for i, k in enumerate(ks):
                cp, mp, *_ = med(sn, arm, "主窗", pr[sn], sh=i)
                h20 = better(cp, mp, c0_20, m0_20); ha = better(cp, mp, c0_all, m0_all)
                hits20 += h20; hitsall += ha
                PLB.append({"策略": sn, "格": arm, "位移序": i, "位移k": k, "顆": len(pr[sn]), "年化中位": cp, "回落中位": mp, "比值": ratio(cp, mp),
                            "合格_對原版同20顆": h20, "合格_對原版200顆（另讀）": ha})
            cg20, mg20, *_ = med(sn, arm, "主窗", pr[sn])
            for sg in ("探索", "確認", "主窗"):
                c, m, cs, ms = med(sn, arm, sg, rs); c0, m0, cs0, ms0 = med(sn, "off", sg, rs)
                row = {"策略": sn, "格": arm, "段": sg, "顆數": len(rs), "年化中位": c, "年化P10": float(np.quantile(cs, .1)), "年化P90": float(np.quantile(cs, .9)),
                       "回落中位": m, "回落P10": float(np.quantile(ms, .1)), "回落P90": float(np.quantile(ms, .9)), "比值": ratio(c, m),
                       "原版_年化中位": c0, "原版_年化P10": float(np.quantile(cs0, .1)), "原版_年化P90": float(np.quantile(cs0, .9)),
                       "原版_回落中位": m0, "原版_回落P10": float(np.quantile(ms0, .1)), "原版_回落P90": float(np.quantile(ms0, .9)), "原版_比值": ratio(c0, m0),
                       "差_年化pt": (c - c0) * 100, "差_回落pt": (m - m0) * 100, "差_比值": ratio(c, m) - ratio(c0, m0),
                       "年化高且比值不低於原版": better(c, m, c0, m0)}
                if sn == "營飆":
                    pc = [better(a_, b_, a0, b0) for a_, b_, a0, b0 in zip(cs, ms, cs0, ms0)]
                    row["逐顆同顆配對_兩條都過比例"] = float(np.mean(pc))
                if sg == "主窗":
                    if arm == "A":
                        two = (rows[-2]["年化高且比值不低於原版"], rows[-1]["年化高且比值不低於原版"])
                        row["判定"] = ("合格" if better(c, m, c0, m0) else "不合格") + "（暫定上限，seq537 條件 1）" + \
                                      ("" if two[0] == two[1] else "；⚠ 兩段方向不一致 ⇒ 判語最多另列（seq537 條件 3）")
                    else:
                        row["判定"] = "只描述（段數<24，seq537）"
                    lab = lambda c_, m_: T.label(c_, m_)[0] if (np.isfinite(c_) and np.isfinite(m_) and m_ < 0) else "—（回落非負）"
                    row["對0050"] = lab(c, m); row["原版_對0050"] = lab(c0, m0)
                    row["主窗獨立段數"] = int(runs_in(_G["M"][arm], cal[w0 - 1], cal[w1 - 1])[0])
                    row["假訊號_次數"] = len(ks); row["假訊號_顆"] = len(pr[sn])
                    row["假訊號_合格比例_對原版同20顆"] = hits20 / len(ks) if ks else float("nan")
                    row["假訊號_合格比例_對原版200顆（另讀）"] = hitsall / len(ks) if ks else float("nan")
                    row["本格_20顆中位_合格（對原版同20顆）"] = better(cg20, mg20, c0_20, m0_20)
                # 真實價格頻率（R5）
                for met in ("進場", "空槽日", "空槽槽日"):
                    g_ = [RES[(sn, arm, None, r)]["ps"][sg][met] for r in rs]; o_ = [RES[(sn, "off", None, r)]["ps"][sg][met] for r in rs]
                    row[f"{met}_套燈中位"] = float(np.median(g_)); row[f"{met}_原版中位"] = float(np.median(o_))
                    d_ = np.asarray(g_, float) - np.asarray(o_, float)
                    row[f"{met}_差中位"] = float(np.median(d_)); row[f"{met}_差P10"] = float(np.quantile(d_, .1)); row[f"{met}_差P90"] = float(np.quantile(d_, .9))
                rows.append(row)
            # 擋掉（D 放行）那些筆的淨報酬（R4）
            for sg in ("探索", "確認", "主窗"):
                per = []; pool_ = {}; cens = []; sfc = []; ns = []
                for r in rs:
                    if arm == "D":
                        nets = RES[(sn, "D", None, r)]["nets"]; sel = (lambda t0: not reg[t0 - 1])
                    else:
                        nets = RES[(sn, "off", None, r)]["nets"]; sel = (lambda t0, a_=arm: bool(MC[a_][t0 - 1]))
                    bn = blocked_nets(nets, sel)[sg]
                    per.append(_mean(bn["淨"])); ns.append(len(bn["淨"])); cens.append(bn["墊檔日出場"]); sfc.append(bn["強制出場"])
                    for kk, nn in zip(bn["鍵"], bn["淨"]):
                        pool_[kk] = nn
                per_f = [p for p in per if np.isfinite(p)]
                BL.append({"策略": sn, "格": arm, "段": sg, "對象": "套 D 後被放行而買進" if arm == "D" else "原版實際買進中被擋",
                           "筆數中位": float(np.median(ns)), "平均淨報酬_逐顆中位": float(np.median(per_f)) if per_f else float("nan"),
                           "P10": float(np.quantile(per_f, .1)) if per_f else float("nan"), "P90": float(np.quantile(per_f, .9)) if per_f else float("nan"),
                           "合併去重筆數": len(pool_), "合併去重平均淨報酬": _mean(list(pool_.values())),
                           "墊檔日出場_中位": float(np.median(cens)), "強制出場_中位": float(np.median(sfc))})
    CT = pd.DataFrame(rows); CT.to_csv(os.path.join(OUT, "real_cells.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(PLB).to_csv(os.path.join(OUT, "real_placebo.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(BL).to_csv(os.path.join(OUT, "real_blocked.csv"), index=False, encoding="utf-8-sig")
    L1 = lock_state("跑後")
    J = {"件": "研究 #108 報酬段（裁定 seq538）", "台北": now_tpe(), "位移k": ks, "假訊號營飆顆": pr["營飆"], "假訊號種子": PLACEBO_SEED,
         "0050錨": {"C50": T.C50, "R50": T.R50}, "策略鎖前後相同": L0["sha16"] == L1["sha16"], "秒": round(time.time() - t00),
         "程式sha16": sha16(os.path.join(HERE, "researchLights108.py"))}
    json.dump(J, open(os.path.join(OUT, "real.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    log(f"[完成] {time.time() - t00:.0f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=3); ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--real", action="store_true", help="正式報酬（需 --ruling seq538）")
    ap.add_argument("--ruling", default="")
    ap.add_argument("--placebo", type=int, default=PLACEBO_N, help="假訊號環移次數（正式 50）")
    ap.add_argument("--fixture", action="store_true", help="合成 fixture（不讀本件真實價格）")
    ap.add_argument("--verify-off", action="store_true", help="燈全關＋真實價格 ＝ resultsT1fix（只報相等與否）")
    ap.add_argument("--pipeline-dry", default="", help="（自測）--real 整條管線改用乾跑價格，輸出到此夾；⛔ 不是交件")
    a = ap.parse_args()
    if a.fixture:
        fixture(a)
    elif a.verify_off:
        verify_off(a)
    elif a.real or a.pipeline_dry:
        main_real(a)
    else:
        main_dry(a)


if __name__ == "__main__":
    main()
