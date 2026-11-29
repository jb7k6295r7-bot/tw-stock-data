# -*- coding: utf-8 -*-
"""集保大戶比例上升 全收版（只記不買）前瞻紀錄簿——每週自動記帳。
登錄：台股策略線 前瞻紀錄登錄 seq1（sha c319406f458790fb）；規則照組合層登錄 seq1（sha b6c00cb614caa84e）§一、§二；
裁定 seq535-A 發號（2026-11-29 20:26 台北）：N_組合 +1（判定 1 格＝全收版；10 檔版只描述）。
⛔ 不實際買、不進 LINE、不改營量／營飆。⛔ 不印報酬：淨值只寫 nav_monthly.csv，stdout、runlog、檢查點都不出。

═══ 重用（⛔ 不另寫選股或組合規則）═══
 訊號：researchBigHolderRise.build76()（＝ seq1 頻率表與正式跑同一支），只把模組常數 HOLD 暫設 1 叫一次：
   build76 裡 HOLD 只出現在「ex = ent + HOLD - 1」⇒ 設 1 後最近 12 週不會因「60 日出場超過資料尾」被丟掉；
   母體條件 ret.notna() 在 HOLD=1 時 ⇔ 進場開盤有值（AO 有值 ⇒ 當日 AC 有值 ⇒ ACf 到任何出場日都有值），與 HOLD=60 的條件相同
   （forward_bigholder_check.py ①：對 seq1 正式跑 commit 的 freq/signals.csv 全部週逐欄相等）。build76 原始碼若改到 HOLD 不只一處 ⇒ 停。
 持股：researchBigHolderRise.sim_full（12 份輪動）／sim_ten（10 檔版）——頻率表與正式跑同一條路。
 淨值：researchBigHolderRise.sim_book（主口徑成本 0.585%）；大盤 ＝ 同 sha data/history/market_tri.csv、0050 ＝ benchmark_rejudge.bench0050。

═══ 起點 ═══
 資料日 ≥ 2026-11-30 的集保週才記（＝ 發號後第一個可用的集保週資料；11-27 週資料 11-28 03:56 已進庫、屬發號前 ⇒ 不算）
 ⇒ 第一週預計資料日 2026-12-04（週五）、2026-12-07（週一）開盤虛擬進場。Δ4、20 日均額等回看值照規則用到起點前資料（輸入，不是紀錄）。

═══ 每次執行 ═══
 ① 便宜檢查（git ls-tree／calendar，幾秒）：起點後有沒有還沒記的集保週、它的進場日價量到了沒 ⇒ 沒有就退出（0）。
 ② 有：組資料夾 ~/h2data/bhfwd_<sha12>/data（stocks／adj／meta 用每日名單快照、tdcc 另抽）⇒ build76 ⇒ 依週序逐週記：
    signals.csv（當週訊號股、Δ4、名次、虛擬買進價＝進場日原始開盤）、ledger_full.csv、ledger_ten.csv（每週一列）。
    已記的週凍結不重寫；持股與淨值一律用已凍結的訊號模擬；重算與凍結不同 ⇒ 只記 runlog。
 ③ 已完整的月份（日曆已有下個月交易日、且該月底前進場的週都已記）⇒ nav_monthly.csv 追加（⛔ 數字不印）。
 ④ 全收版不同進場月數 ≥ 24 ⇒ state「判定」標待判（回測線依 seq1 §三另跑，含真實成本版）；
    資料日過 2030-12-31 仍 < 24 ⇒ 標「本方法範圍內測不到」並停。

用法：
    cd ~/tw-p17 && PYTHONPATH=$HOME/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.forward_bigholder [--sha <main sha>]
    ... -m backtest.forward_bigholder --checkpoint        # 半年檢查點：只出筆數、月數、平均持股數（⛔ 不出報酬）
    測試：--data-dir <快照>/data --sha <該快照 sha> --fwd-dir <暫存> [--start YYYY-MM-DD] [--asof YYYY-MM-DD（假今天）]
         （--start／--asof／--data-dir 只准配非正式 --fwd-dir）；驗證見 backtest/forward_bigholder_check.py
"""
from __future__ import annotations

import argparse
import bisect
import csv
import fcntl
import glob
import hashlib
import inspect
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/tw-p17")
sys.path.insert(0, REPO)
FWD = os.path.join(REPO, "backtest", "forward", "bigholder_full")
H2 = os.path.expanduser("~/h2data")
LOCKF = os.path.expanduser("~/.cache/forward_bigholder.lock")
START_MIN = "2026-11-30"          # 資料日 ≥ 這天的集保週才記（seq535-A 起點）
ISSUE = "2026-11-29 20:26"        # 發號時間（台北）
STOP_BY = "2030-12-31"            # 資料日過這天仍 < 24 個進場月 ⇒ 停
NEED_MONTHS = 24
WK0 = "2017-01-02"                # ＝ researchBigHolderRise.WK0（執行時核對）
READY_FRAC = 0.95                 # 進場日有效成交檔數 ≥ 前一交易日 95% 才記（防只進了一半的價量）
LCOLS = ["週資料日", "週序", "進場日", "狀態", "份", "訊號數", "進場", "出場", "持股", "持股部位數", "持股檔數", "資料commit", "記錄時間（台北）"]
SCOLS = ["週資料日", "週序", "前4週資料日", "進場日", "sid", "升幅_pp", "當週名次", "當週母體", "第95百分位_pp", "虛擬買進價_進場日開盤", "資料commit"]
NCOLS = ["月份", "月底交易日", "基準日", "全收版累積淨值", "10檔版累積淨值_描述", "大盤報酬指數累積", "0050累積", "資料commit", "記錄時間（台北）"]


def now_tpe():
    return pd.Timestamp.now(tz="Asia/Taipei").strftime("%Y-%m-%d %H:%M")


def week_no(d) -> int:
    return int((pd.Timestamp(d) - pd.Timestamp(WK0)).days // 7)


def git(*a) -> str:
    return subprocess.check_output(["git", "-C", REPO, *a]).decode("utf-8")


def say(s):
    print(s, flush=True)


# ═════════════ 紀錄檔 ═════════════
def fp(fwd, name):
    return os.path.join(fwd, name)


def load_state(fwd):
    p = fp(fwd, "state.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(fwd, st):
    st["寫入時間"] = now_tpe()
    tmp = fp(fwd, "state.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, fp(fwd, "state.json"))


def runlog(fwd, line):
    p = fp(fwd, "runlog.md")
    new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8") as f:
        if new:
            f.write("# runlog（只追加）\n\n")
        f.write(f"- {now_tpe()}｜{line}\n")


def read_csv(fwd, name, cols):
    p = fp(fwd, name)
    if not os.path.exists(p):
        return pd.DataFrame(columns=cols)
    return pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def append_csv(fwd, name, cols, rows):
    p = fp(fwd, name)
    new = not os.path.exists(p) or os.path.getsize(p) == 0
    with open(p, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})


# ═════════════ 便宜檢查（不讀價量）═════════════
def listing(a, sha):
    """回 (集保資料日 list[str]、交易日曆 list[str])。"""
    if a.data_dir:
        dd = a.data_dir
        dates = sorted(os.path.basename(f)[:-4] for f in glob.glob(os.path.join(dd, "tdcc", "*.csv")))
        if not dates or a.start < dates[0]:
            hist = set()
            for f in sorted(glob.glob(os.path.join(dd, "tdcc_hist", "*.parquet"))):
                t = pd.read_parquet(f, columns=["date"])
                hist |= set(pd.to_datetime(t["date"].astype(str)).dt.strftime("%Y-%m-%d"))
            dates = sorted(hist | set(dates))
        cal = pd.read_csv(os.path.join(dd, "meta", "calendar_twse.csv"), dtype=str)["date"].tolist()
    else:
        names = git("ls-tree", "--name-only", sha, "data/tdcc/").split()
        dates = sorted(os.path.basename(x)[:-4] for x in names if x.endswith(".csv"))
        if dates and a.start < dates[0]:
            raise SystemExit(f"⛔ 起點 {a.start} 早於 data/tdcc 最早一份 {dates[0]}：正式模式只看 tdcc csv ⇒ 請用 --data-dir")
        cal = [ln.split(",")[0] for ln in git("show", f"{sha}:data/meta/calendar_twse.csv").splitlines()[1:] if ln.strip()]
    return dates, sorted(cal)


def pending_weeks(dates, start, asof, rec):
    """起點後、≤ 假今天、還沒記的週：{週序: 該週最晚資料日}（同週取較晚那份，同 build76）。"""
    byw = {}
    for d in dates:
        if d < start or (asof and d > asof):
            continue
        w = week_no(d)
        byw[w] = max(byw.get(w, ""), d)
    return sorted((w, d) for w, d in byw.items() if w not in rec)


def first_entry(cal, d):
    """資料日 +2 日曆日當天或之後第一個交易日（cal ＝ 已排序字串）；沒有 ⇒ None。"""
    k = (pd.Timestamp(d) + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    i = bisect.bisect_left(cal, k)
    return cal[i] if i < len(cal) else None


# ═════════════ 資料夾（唯讀 archive）═════════════
def _tree_key(sha, paths):
    ids = [git("rev-parse", f"{sha}:{p}").strip() for p in paths]
    return hashlib.sha1("\n".join(ids).encode()).hexdigest()[:16]


def _archive(sha, paths, dest):
    if all(os.path.isdir(os.path.join(dest, p)) for p in paths):
        return
    tmp = dest + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    p1 = subprocess.Popen(["git", "-C", REPO, "archive", sha, *paths], stdout=subprocess.PIPE)
    subprocess.check_call(["tar", "-x", "-C", tmp], stdin=p1.stdout)
    p1.stdout.close()
    if p1.wait() != 0:
        raise SystemExit(f"⛔ git archive {sha[:10]} 失敗")
    shutil.rmtree(dest, ignore_errors=True); os.replace(tmp, dest)


def ensure_data(sha):
    px = os.path.join(H2, sha, "data")                     # run_daily_list.sh 當晚已抽的快照（stocks／adj／meta）
    keep = []
    if not os.path.isdir(os.path.join(px, "stocks")):
        d = os.path.join(H2, "bhpx_" + _tree_key(sha, ["data/adj", "data/meta", "data/stocks"]))
        _archive(sha, ["data/adj", "data/meta", "data/stocks"], d); px = os.path.join(d, "data"); keep.append(d)
    td = os.path.join(H2, "bhtdcc_" + _tree_key(sha, ["data/tdcc", "data/tdcc_hist"]))
    _archive(sha, ["data/tdcc", "data/tdcc_hist"], td); keep.append(td)
    comp = os.path.join(H2, f"bhfwd_{sha[:12]}")
    os.makedirs(os.path.join(comp, "data"), exist_ok=True); keep.append(comp)
    for name, base in (("stocks", px), ("adj", px), ("meta", px), ("tdcc", os.path.join(td, "data")), ("tdcc_hist", os.path.join(td, "data"))):
        link = os.path.join(comp, "data", name); tgt = os.path.realpath(os.path.join(base, name))
        if os.path.islink(link) and os.readlink(link) == tgt:
            continue
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(tgt, link)
    for k in keep:
        os.utime(k)
    for pfx in ("bhfwd_", "bhpx_", "bhtdcc_"):                # 只留最新 2 份（⛔ 不碰別的快照）
        ds = sorted(glob.glob(os.path.join(H2, pfx + "*")), key=os.path.getmtime, reverse=True)
        for d in ds[2:]:
            if d not in keep:
                shutil.rmtree(d, ignore_errors=True)
    return os.path.join(comp, "data")


# ═════════════ 原程式 ═════════════
def build(datadir):
    from backtest import data as D
    from backtest import researchBigHolderRise as RB
    if RB.WK0 != WK0:
        raise SystemExit("⛔ researchBigHolderRise.WK0 與本簿不同 ⇒ 停")
    src = inspect.getsource(RB.build76)
    if src.count("HOLD") != 1 or "ex = ent + HOLD - 1" not in src:
        raise SystemExit("⛔ researchBigHolderRise.build76 的 HOLD 用法已變（不再只有 ex = ent + HOLD - 1 一處）⇒ 停，需重驗等價")
    RB.DATA = datadir; D.DATA = datadir
    old = RB.HOLD; RB.HOLD = 1
    try:
        Bx = RB.build76()
    finally:
        RB.HOLD = old
    return RB, Bx


def raw_open(datadir, sid, day):
    d = pd.read_csv(os.path.join(datadir, "stocks", f"{sid}.csv"), usecols=["date", "market", "open"], dtype={"market": str})
    d = d[d.market.isin(["twse", "tpex"]) & (pd.to_datetime(d.date) == pd.Timestamp(day))]
    return float(d.open.iloc[-1]) if len(d) else float("nan")


def frozen_weeks(L, S, cal):
    """已凍結的週（ledger_full 每週一列 ＋ signals 名次序）⇒ sim_full／sim_ten 用的週列表。"""
    by = {}
    for _, r in S.iterrows():
        by.setdefault(r["週序"], []).append((int(r["當週名次"]), r["sid"]))
    W = []
    for _, r in L.iterrows():
        sids = [s for _, s in sorted(by.get(r["週序"], []))]
        e = int(cal.searchsorted(pd.Timestamp(r["進場日"])))
        if e >= len(cal) or cal[e] != pd.Timestamp(r["進場日"]):
            raise SystemExit(f"⛔ 已記進場日 {r['進場日']} 不在本次交易日曆 ⇒ 停")
        W.append({"wk": int(r["週序"]), "d": pd.Timestamp(r["週資料日"]), "e": e, "buys": sids, "buys_ranked": sids})
    return W


def tok(cal, p):
    return f"{p['sid']}:{cal[p['e']].date()}>{cal[p['x']].date()}"


def ledger_rows(RB, cal, W, wk):
    """W ＝ 已凍結週（含本週，依序）；回本週 全收版、10 檔版 兩列的部位欄。"""
    cohorts, pos, conflict = RB.sim_full(W, cal, None, None, None)
    tpos, _ = RB.sim_ten(W)
    i = next(k for k, w in enumerate(W) if w["wk"] == wk)
    w = W[i]; e = w["e"]; prev_e = W[i - 1]["e"] if i > 0 else e
    out = {}
    # 全收版
    c = [z for z in cohorts if z["d"] == w["d"]]
    if not w["buys"]:
        part, buys = "—（無訊號 ⇒ 放現金）", []
    elif any(z["d"] == w["d"] for z in conflict):
        part, buys = "略過（12 份都未出場）", []
    else:
        k = c[-1]["slot"]; part = str(k + 1)
        buys = [p for p in pos if p["e"] == e and p["slot"] == k]
    out["full"] = _cols(cal, pos, buys, part, e, prev_e)
    tb = set(w["buys"])
    tbuys = [p for p in tpos if p["e"] == e and p["sid"] in tb]
    out["ten"] = _cols(cal, tpos, tbuys, str(len(tbuys)), e, prev_e)
    return out, pos


def _cols(cal, pos, buys, part, e, prev_e):
    exits = [p for p in pos if prev_e <= p["x"] < e]
    held = [p for p in pos if p["e"] <= e <= p["x"]]
    return {"份": part, "進場": " ".join(p["sid"] for p in buys),
            "出場": " ".join(tok(cal, p) for p in sorted(exits, key=lambda p: (p["x"], p["e"], p["sid"]))),
            "持股": " ".join(sorted({p["sid"] for p in held})), "持股部位數": len(held), "持股檔數": len({p["sid"] for p in held})}


def nav_rows(RB, Bx, W, done, asof_i, blocked_e, tdcc_last, sha, datadir):
    """完整月份的月底累積淨值（主口徑）；⛔ 只回列、不印。
    月份 M 要寫：日曆已有 M 之後的交易日、M 月底前進場的週都已記（沒有被擋的待記週、且最新集保資料日 +2 ≥ M 月底 ⇒ 下一個未知週的進場一定在月底之後）。"""
    cal = Bx["cal"]
    if not W:
        return []
    x0 = W[0]["e"]; last_m = cal[asof_i].strftime("%Y-%m")
    lim = pd.Timestamp(tdcc_last) + pd.Timedelta(days=2)
    me = {}
    for i in range(x0, asof_i + 1):
        me[cal[i].strftime("%Y-%m")] = i
    todo = [m for m in sorted(me) if m < last_m and m not in done and cal[me[m]] <= lim and all(be > me[m] for be in blocked_e)]
    if todo and any(m2 not in done for m2 in sorted(me) if m2 < todo[0]):
        return []                                         # 只依序追加，⛔ 不跳月
    if not todo:
        return []
    from backtest import benchmark_rejudge as BR
    cols = {s: j for j, s in enumerate(Bx["ACf"].columns)}
    C = Bx["ACf"].to_numpy(float); O = Bx["AO"].to_numpy(float)
    Wb = [{"e": w["e"], "d": w["d"], "sids": list(w["buys"]), "cols": [cols[s] for s in w["buys"]]} for w in W if w["buys"]]
    y = me[todo[-1]]
    rf = RB.sim_book("full", Wb, x0, y, C, O); rt = RB.sim_book("ten", Wb, x0, y, C, O)
    tri = BR.read_series(f"git:{sha}:data/history/market_tri.csv").reindex(cal).ffill().to_numpy(float)
    b50 = BR.bench0050(datadir).reindex(cal).ffill().to_numpy(float)
    b = x0 - 1; t = now_tpe()
    return [{"月份": m, "月底交易日": str(cal[me[m]].date()), "基準日": str(cal[b].date()),
             "全收版累積淨值": "%.8g" % rf["eq"][me[m] - x0], "10檔版累積淨值_描述": "%.8g" % rt["eq"][me[m] - x0],
             "大盤報酬指數累積": "%.8g" % (tri[me[m]] / tri[b]), "0050累積": "%.8g" % (b50[me[m]] / b50[b]),
             "資料commit": sha, "記錄時間（台北）": t} for m in todo]


# ═════════════ 檢查點（⛔ 不出報酬）═════════════
def checkpoint(fwd):
    st = load_state(fwd)
    say(f"# 集保大戶比例上升 全收版 前瞻 檢查點（{now_tpe()} 台北；⛔ 只報筆數、月數、平均持股數）")
    for name, lab in (("ledger_full.csv", "全收版（判定格）"), ("ledger_ten.csv", "10 檔版（只描述）")):
        L = read_csv(fwd, name, LCOLS)
        if L.empty:
            say(f"- {lab}：還沒有紀錄（起點：資料日 ≥ {START_MIN} 的第一個集保週）"); continue
        nb = sum(len(x.split()) for x in L["進場"])
        mo = L.loc[L["進場"] != "", "進場日"].str[:7].nunique()
        say(f"- {lab}：週 {len(L)}（{L['週資料日'].iloc[0]}～{L['週資料日'].iloc[-1]}）｜筆數 {nb}｜不同進場月數 {mo}／{NEED_MONTHS}"
            f"｜平均持股部位數 {pd.to_numeric(L['持股部位數']).mean():.1f}｜平均持股檔數 {pd.to_numeric(L['持股檔數']).mean():.1f}")
    say(f"- 判定：{st.get('判定', '—')}")


# ═════════════ 主流程 ═════════════
def parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sha", default="")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--data-dir", default="")
    ap.add_argument("--fwd-dir", default=FWD)
    ap.add_argument("--start", default=START_MIN)
    ap.add_argument("--asof", default="")
    ap.add_argument("--checkpoint", action="store_true")
    a = ap.parse_args(argv)
    if (a.data_dir or a.asof or a.start != START_MIN) and os.path.realpath(a.fwd_dir) == os.path.realpath(FWD):
        raise SystemExit("⛔ --data-dir／--asof／--start 只准配非正式 --fwd-dir（測試用）")
    if a.data_dir and not a.sha:
        raise SystemExit("⛔ --data-dir 要配 --sha（該快照的 commit）")
    return a


def main(argv=None):
    t0 = time.time()
    a = parse_args(sys.argv[1:] if argv is None else argv)
    fwd = a.fwd_dir; os.makedirs(fwd, exist_ok=True)
    if a.checkpoint:
        checkpoint(fwd); return 0
    os.makedirs(os.path.dirname(LOCKF), exist_ok=True)
    lk = open(LOCKF if os.path.realpath(fwd) == os.path.realpath(FWD) else fp(fwd, ".lock"), "w")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        say("大戶前瞻：略過（已有一個在跑）"); return 0
    st = load_state(fwd)
    if st.get("停"):
        say(f"大戶前瞻：已停（{st['停']}）"); return 0
    sha = a.sha
    if not sha:
        if not a.no_fetch:
            subprocess.run(["git", "-C", REPO, "fetch", "-q", "origin", "main"], check=True)
        sha = git("rev-parse", "origin/main").strip()
    dates, calc = listing(a, sha)
    asof = a.asof or calc[-1]
    rec = {int(w) for w in st.get("已記週序", [])}
    pend = pending_weeks(dates, a.start, asof, rec)
    last_t = max([d for d in dates if d <= asof], default="—")
    if not pend:
        say(f"大戶前瞻：無新週（最新集保 {last_t}；已記 {len(rec)} 週；起點 資料日 ≥ {a.start}）｜{time.time() - t0:.1f}s"); return 0
    calc = [c for c in calc if c <= asof]
    ready = [(w, d) for w, d in pend if (first_entry(calc, d) or "9999") <= asof]
    if not ready:
        w, d = pend[0]
        say(f"大戶前瞻：等進場日價量（集保 {d} 週已到；進場日 ＝ {pd.Timestamp(d) + pd.Timedelta(days=2):%Y-%m-%d} 起第一個交易日，價量尚未進庫）｜{time.time() - t0:.1f}s")
        return 0

    # ── 重算 ──
    datadir = a.data_dir or ensure_data(sha)
    RB, Bx = build(datadir)
    cal = Bx["cal"]; OK = Bx["OK"]
    asof_i = int(cal.searchsorted(pd.Timestamp(asof), side="right")) - 1
    byw = {w["wk"]: w for w in Bx["weeks"]}
    L = read_csv(fwd, "ledger_full.csv", LCOLS); S = read_csv(fwd, "signals.csv", SCOLS)
    # 凍結週 vs 重算（只記 runlog）
    ndiff = 0
    for _, r in L.iterrows():
        w = byw.get(int(r["週序"]))
        g = S[S["週序"] == r["週序"]]
        now_b = list(w["buys"]) if (w is not None and w["status"] == "ok") else []
        if list(g.sort_values("當週名次", key=lambda s: s.astype(int))["sid"]) != now_b:
            ndiff += 1
    done_n = 0; blocked = []; msgs = []
    for wk, d in pend:
        w = byw.get(wk)
        e_str = first_entry([str(x.date()) for x in cal], d)
        if w is not None and w["e"] is not None:
            e = int(w["e"])
        elif e_str is not None:
            e = int(cal.searchsorted(pd.Timestamp(e_str)))
        else:
            e = None
        if e is None or e > asof_i:
            blocked.append(e if e is not None else 10 ** 9); msgs.append(f"{d} 週等進場日"); break
        if OK.iloc[e].sum() < READY_FRAC * OK.iloc[e - 1].sum():
            blocked.append(e); msgs.append(f"{d} 週進場日 {cal[e].date()} 有效成交 {int(OK.iloc[e].sum())} 檔 < 前一日 95% ⇒ 等資料補齊"); break
        dd = str(w["d"].date()) if w is not None else d
        if dd > STOP_BY:
            st["停"] = st.get("停") or f"已過停排期限 {STOP_BY}"
            break
        status = w["status"] if w is not None else "本週沒有集保比例（排除日或空）"
        t = now_tpe()
        srows = []
        if w is not None and status == "ok":
            for rk, (s, v) in enumerate(zip(w["buys"], w["d4"]), 1):
                srows.append({"週資料日": dd, "週序": wk, "前4週資料日": (str(w["lag"].date()) if pd.notna(w["lag"]) else ""),
                              "進場日": str(cal[e].date()), "sid": s, "升幅_pp": round(v * 100, 6), "當週名次": rk, "當週母體": w["uni"],
                              "第95百分位_pp": round(w["q95"] * 100, 6), "虛擬買進價_進場日開盤": raw_open(datadir, s, cal[e]), "資料commit": sha})
        base = {"週資料日": dd, "週序": wk, "進場日": str(cal[e].date()), "狀態": status, "訊號數": len(srows), "資料commit": sha, "記錄時間（台北）": t}
        S2 = pd.concat([S, pd.DataFrame(srows, columns=SCOLS).astype(str)], ignore_index=True)
        L2 = pd.concat([L, pd.DataFrame([base], columns=LCOLS).astype(str)], ignore_index=True)
        W = frozen_weeks(L2, S2, cal)
        cols, pos = ledger_rows(RB, cal, W, wk)
        append_csv(fwd, "signals.csv", SCOLS, srows)
        append_csv(fwd, "ledger_full.csv", LCOLS, [base | cols["full"]])
        append_csv(fwd, "ledger_ten.csv", LCOLS, [base | cols["ten"]])
        L, S = L2, S2
        rec.add(wk); done_n += 1
        msgs.append(f"記 {dd} 週（進場 {cal[e].date()}）：{status}｜訊號 {len(srows)}｜全收版 份 {cols['full']['份']}、持股部位 {cols['full']['持股部位數']}"
                    f"｜10 檔版 持股 {cols['ten']['持股部位數']}")
    # 月底淨值（⛔ 不印）
    Wall = frozen_weeks(L, S, cal) if len(L) else []
    nav = read_csv(fwd, "nav_monthly.csv", NCOLS)
    nr = nav_rows(RB, Bx, Wall, set(nav["月份"]), asof_i, blocked, last_t, sha, datadir)
    if nr:
        append_csv(fwd, "nav_monthly.csv", NCOLS, nr)
        msgs.append(f"月底淨值記 {nr[0]['月份']}～{nr[-1]['月份']}（數字只在 nav_monthly.csv）")
    # 狀態
    pos = RB.sim_full(Wall, cal, None, None, None)[1] if Wall else []
    months = sorted({cal[p["e"]].strftime("%Y-%m") for p in pos})
    last_d = L["週資料日"].iloc[-1] if len(L) else None
    st.update({"件": "集保大戶比例上升 全收版（只記不買）前瞻紀錄", "登錄sha": "c319406f458790fb", "規則": "組合層登錄 seq1（sha b6c00cb614caa84e）§一、§二",
               "裁定": "seq535-A（2026-11-29 20:26 發號；N_組合 +1：判定 1 格＝全收版、10 檔版只描述）",
               "起點": f"資料日 ≥ {a.start} 的第一個集保週", "起點週": L["週資料日"].iloc[0] if len(L) else None,
               "已記週序": sorted(rec), "已記週數": len(L), "最後週資料日": last_d,
               "全收版筆數": len(pos), "全收版不同進場月數": len(months), "已記淨值月份": sorted(set(nav["月份"]) | {r["月份"] for r in nr}),
               "資料commit": sha})
    if len(months) >= NEED_MONTHS:
        st["判定"] = f"待判：全收版不同進場月數 {len(months)} ≥ {NEED_MONTHS}（回測線依 seq1 §三另跑，含真實成本版）"
    else:
        st["判定"] = f"未判：不同進場月數 {len(months)}／{NEED_MONTHS}（〈四十九〉）"
        if st.get("停"):
            st["停"] = f"本方法範圍內測不到（2030-12 仍未滿 {NEED_MONTHS} 個進場月）"
            msgs.append(st["停"])
    if ndiff:
        msgs.append(f"⚠ 重算與凍結訊號不同的已記週 {ndiff} 週（凍結不改）")
    save_state(fwd, st)
    line = f"資料 {sha[:10]}｜" + "；".join(msgs) + f"｜{time.time() - t0:.0f}s"
    runlog(fwd, line)
    say(f"大戶前瞻：記 {done_n} 週｜已記 {len(L)} 週、不同進場月 {len(months)}／{NEED_MONTHS}｜{'；'.join(msgs[-2:]) if msgs else ''}｜{time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
