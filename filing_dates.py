#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""filing_dates.py — 財報【上傳日期】（doc.twse t57sb01）逐家逐年抓進 data/meta/filing_dates.csv。

    python3 filing_dates.py --start-year 2015 --end-year 2026 --sleep 3.5 --budget-min 300

## 為什麼要有（2026-09-27）

G（台股 seq4）與 PREREG大師三套（裁定 seq210）都把財報的【可用日】定成
「t57sb01 上傳日期的下一個交易日」⇒ 要全市場逐季的上傳時點。
本線 2026-09-25 1549 已實測：一發只能問「一家 × 一年」、不帶 co_id 回 0 列 ⇒ 沒有全市場一次拿的路。

## 一發回什麼（2026-09-27 實測 2330／1342 民國 113）

    2330 | 113 年 第一季 | 財務報告書 | | | IFRSs合併財報 | | 202401_2330_AI1.pdf | 8,048,457 | 113/05/15 14:25:29 | 無
    1342 | 113 年 第一季 | 財務報告書 | | | IFRSs個別財報 | | 202401_1342_AI2.pdf | 1,305,118 | 113/05/09 10:54:03 | 無
  檔名尾碼：AI1 合併｜AI2 個別（沒有子公司的公司只有這一份）｜AI3 個體（Q4）｜AIA／AIB／AIC 英文版
  ⚠ Q4（年報）列在【該會計年度】那一頁，上傳日在隔年（2330 113 Q4 ＝ 114/02/27）⇒ 一家一年一發就夠
  ⭐ 讀的人要的「中文主報表」＝ 有 AI1 取 AI1，否則 AI2（本支全部照收，⛔ 不在這裡挑）

## ⛔ 判準（照 filing_probe.py 那兩條）

  ① 擋阻頁（HTTP 200 但內容是「因為安全性考量」）⇒ 失敗，⛔ 不是「那年沒有財報」
  ② 回應要自己講出它是哪一家、哪一年：每一列的代號＝送出的 co_id、民國年＝送出的 year，
     任何一列對不上 ⇒ 整發不採用
  ③ 頁面沒有「上傳日期」表頭 ⇒ 不是正常頁 ⇒ 失敗；有表頭但 0 列 ⇒ status=empty（那年確實沒有檔）
"""
import argparse
import csv
import glob
import html
import io
import os
import re
import sys
import time

import runlog
from backfill import visible_text
from filing_probe import DOC, hit, looks_blocked

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "meta", "filing_dates.csv")
ASKED = os.path.join(ROOT, "data", "meta", "_filing_dates_asked.csv")
FIN_HIST = os.path.join(ROOT, "data", "mops", "fin_hist")
FS_XBRL = os.path.join(ROOT, "data", "meta", "fs_xbrl")          # 2015 以前的財報有無（2026-10-18）
EARLY_DAILY = os.path.join(ROOT, "data", "early", "daily")       # 2015 以前的上市櫃日 K
DAILY = os.path.join(ROOT, "data", "universe", "daily")
HEADER = ["stock_id", "year", "season", "doc_code", "doc_type", "file", "bytes", "uploaded_at", "corrected"]
ASKED_HEADER = ["stock_id", "roc_year", "status", "rows", "asked_at"]
SEASON = {"第一季": 1, "第二季": 2, "第三季": 3, "第四季": 4}


def parse(body, co_id, roc_year):
    """→ (rows, status, note)。status ∈ ok｜empty｜bad。⛔ 對不上就 bad，不猜。"""
    if not body:
        return [], "bad", "空回應"
    if looks_blocked(body):
        return [], "bad", "擋阻頁"
    txt = body.decode("big5", "replace")
    if "上傳日期" not in txt:
        # ⭐ 把對方頁面講的話完整帶出來（run 36280880790 只記了「不是正常頁」，看不出是限流還是別的）
        return [], "bad", f"沒有「上傳日期」表頭（不是正常頁）：{visible_text(txt, ' ')}"
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", txt, re.S | re.I):
        cells = [html.unescape(visible_text(c, "")).strip()      # 取一格的值 ⇒ sep=""（四點五：去標籤只有一份）
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
        if len(cells) < 11 or not re.fullmatch(r"\d{2,3}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}", cells[9]):
            continue
        m = re.fullmatch(r"(\d{2,3})\s*年\s*(第.季)", cells[1])
        if cells[0] != str(co_id) or not m or m.group(1) != str(roc_year) or m.group(2) not in SEASON:
            return [], "bad", f"自述不符：{cells[:2]}（送 {co_id}／{roc_year}）"
        code = re.search(r"_([A-Z0-9]+)\.\w+$", cells[7])
        y, mo, d = cells[9][:cells[9].index(" ")].split("/")
        out.append([str(co_id), str(int(roc_year) + 1911), str(SEASON[m.group(2)]),
                    code.group(1) if code else "", cells[5], cells[7], cells[8].replace(",", ""),
                    "%04d-%s-%s %s" % (int(y) + 1911, mo, d, cells[9].split(" ")[1]), cells[10]])
    return out, ("ok" if out else "empty"), f"{len(out)} 列"


def is_fhc_menu(body):
    """金控（28xx）回的是「選子公司」頁 ⇒ 要多帶 check2858=Y 才回母公司本身的清單。

    ⛔ 2026-09-30 run 36642883554：2880～2890 那 13 發全落在這一頁（每發還白等 60＋180 秒退避）。
    ⭐ 那一頁上母公司那列是 <form> 送出，隱藏欄位 check2858=Y；本機實測 2880／114 帶上後回 4 列上傳日期，
       2330 帶不帶這個參數回應相同。
    """
    if not body or looks_blocked(body):
        return False
    txt = body.decode("big5", "replace")
    return "上傳日期" not in txt and "check2858" in txt


def universe(start, end):
    """→ {西元年: set(代號)}：該年【XBRL fin_hist 有財報】且【當年在上市櫃日 K 出現過】的公司。

    ⛔⛔ 2026-09-29 改：原本取 data/mops/fs_hist ⇒ 那份是 MOPS 彙總表，只列【今天還在】的公司
       （2015-06 後下市 165 家只收 1 家）⇒ 可用日也只查到存活者 ＝ 倖存者偏誤。
       fin_hist 是當季 XBRL 快照（含之後下市的）；再和當年日 K 取交集 ⇒ 排除興櫃與公開發行未上市。
    """
    u = {}
    for p in glob.glob(os.path.join(FIN_HIST, "*.csv")):
        y = int(os.path.basename(p)[:4])
        if start <= y <= end:
            with io.open(p, encoding="utf-8") as f:
                u.setdefault(y, set()).update(r["stock_id"] for r in csv.DictReader(f))
    # ⭐ 2026-10-18（裁定 seq352 §四：fs_xbrl 2013 起要可用日）：2015 以前 fin_hist／主窗日 K 都沒有
    #   ⇒ 財報有無改取 data/meta/fs_xbrl/fs_xbrl_<年>.csv（XBRL 整包，含之後下市的），上市櫃取早年日 K data/early/daily
    for y in range(start, min(end, 2014) + 1):
        p = os.path.join(FS_XBRL, f"fs_xbrl_{y}.csv")
        if os.path.exists(p):
            with io.open(p, encoding="utf-8") as f:
                u.setdefault(y, set()).update(r["stock_id"] for r in csv.DictReader(f))
    traded = {}
    for p in glob.glob(os.path.join(DAILY, "*.csv")) + glob.glob(os.path.join(EARLY_DAILY, "*.csv")):
        y = int(os.path.basename(p)[:4])
        if y in u:
            with io.open(p, encoding="utf-8") as f:
                traded.setdefault(y, set()).update(r["stock_id"] for r in csv.DictReader(f)
                                                   if r.get("market") in ("twse", "tpex"))
    return {y: u[y] & traded.get(y, set()) for y in u}


def _read(path, header):
    if not os.path.exists(path):
        return []
    with io.open(path, encoding="utf-8") as f:
        r = csv.reader(f)
        h = next(r, None)
        if h != header:
            raise SystemExit(f"⛔ {path} 表頭不符：{h}")
        return list(r)


def _write(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-year", type=int, default=2015)
    ap.add_argument("--end-year", type=int, default=2026)
    ap.add_argument("--sleep", type=float, default=3.5)
    ap.add_argument("--budget-min", type=float, default=300)
    ap.add_argument("--refresh-year", type=int, default=0, help="這一年已問過的也重問（當年還在出新季報）")
    ap.add_argument("--need-quarter", default="", help="例 2026Q3：那一年【還沒有這一季上傳紀錄】的公司才重問（每季排程用）")
    ap.add_argument("--max", type=int, default=10 ** 9)
    a = ap.parse_args()
    t0 = time.time()
    rl = runlog.Run("filing_dates")
    uni = universe(a.start_year, a.end_year)
    if not uni:
        raise SystemExit("⛔ data/mops/fin_hist 或 data/universe/daily 是空的 ⇒ 沒有公司清單（⛔ 不退回今天的名冊）")
    asked = {(r[0], r[1]): r for r in _read(ASKED, ASKED_HEADER)}
    rows = {tuple(r[:4]): r for r in _read(OUT, HEADER)}
    # ⭐ 2026-12-26（外部審查）：台帳記的是「這家這年問過了」⇒ 當年之後的新季報永遠不會再問（2026Q3 就這樣整季空白）
    #   ⇒ --need-quarter 用資料自己當進度：已經有那一季的公司跳過，其餘重問；補完再跑就沒有要問的
    ny, nq = (int(a.need_quarter[:4]), a.need_quarter[-1]) if a.need_quarter else (0, "")
    has_q = {tuple(k[:3]) for k in rows}
    # ⭐ 2026-09-29 使用者：先補 2025、2026，再往回 ⇒ 年份由新到舊
    todo = [(s, y) for y in sorted(uni, reverse=True) for s in sorted(uni[y])
            if (asked.get((s, str(y - 1911)), [None, None, ""])[2] not in ("ok", "empty")
                or y == a.refresh_year
                or (y == ny and (s, str(ny), nq) not in has_q))]
    rl.info("母體", "｜".join(f"{y}:{len(uni[y])}" for y in sorted(uni)))
    rl.info("待問", f"{len(todo)} 發（已問過 {sum(len(v) for v in uni.values()) - len(todo)}）")
    n = ok = empty = bad = 0
    streak = cools = 0
    first_bad = None
    bads = []
    for s, y in todo:
        if n >= a.max or (time.time() - t0) / 60 > a.budget_min:
            break
        roc = y - 1911
        url = f"{DOC}?step=1&colorchg=1&co_id={s}&year={roc}&mtype=A&"
        # ⛔ 2026-09-27 run 36280880790：525 發失敗 139（DNS 解析失敗＋不是正常頁），本機同一頁正常 ⇒ 暫時性
        #   run 36288031866（退避 30／60 秒）：139 發失敗 18，改成 Connection refused ⇒ 對 runner IP 的限流，一擋一段時間
        #   ⇒ 退避拉長（60、180 秒）；連續失敗改成【冷卻 15 分鐘再續】，⛔ 不直接收手（最多冷卻 4 次）
        for attempt in range(3):
            st, _, body, err = hit(url)
            if st == 200 and is_fhc_menu(body):
                st, _, body, err = hit(url + "check2858=Y")
            got, status, note = parse(body, s, roc) if st == 200 else ([], "bad", f"HTTP {st} {err}")
            if status != "bad" or attempt == 2:
                break
            time.sleep((60, 180)[attempt])
        n += 1
        asked[(s, str(roc))] = [s, str(roc), status, str(len(got)), time.strftime("%Y-%m-%d %H:%M:%S")]
        if status == "bad":
            bad += 1
            streak += 1
            bads.append((s, roc, note))        # ⛔ 錯誤訊息不砍尾巴（CLAUDE.md 六點六）
            first_bad = first_bad or (n, time.strftime("%H:%M:%S"))
        else:
            streak = 0
            ok += status == "ok"
            empty += status == "empty"
            for r in got:
                rows[tuple(r[:4])] = r
        if streak >= 8:
            if cools >= 4:
                print(f"[filing_dates] 連續 {streak} 發失敗、已冷卻 {cools} 次，收手（最後：{bads[-1]}）", file=sys.stderr)
                break
            cools += 1
            print(f"[filing_dates] 連續 {streak} 發失敗 ⇒ 冷卻 15 分鐘（第 {cools} 次）", flush=True)
            _write(OUT, HEADER, sorted(rows.values()))
            _write(ASKED, ASKED_HEADER, sorted(asked.values()))
            time.sleep(900)
            streak = 0
        if n % 200 == 0:
            _write(OUT, HEADER, sorted(rows.values()))
            _write(ASKED, ASKED_HEADER, sorted(asked.values()))
            print(f"[filing_dates] {n}/{len(todo)}｜ok {ok} empty {empty} bad {bad}｜{(time.time() - t0) / 60:.0f} 分")
        time.sleep(a.sleep)
    _write(OUT, HEADER, sorted(rows.values()))
    _write(ASKED, ASKED_HEADER, sorted(asked.values()))
    left = len(todo) - n
    rl.info("本趟", f"問 {n} 發｜ok {ok}｜empty（那年沒有檔）{empty}｜失敗 {bad}｜剩 {left} 發｜{(time.time() - t0) / 60:.0f} 分")
    rl.info("累計", f"上傳紀錄 {len(rows)} 列｜已問 (家, 年) {sum(1 for v in asked.values() if v[2] in ('ok', 'empty'))}")
    rl.info("限流跡象", f"第一次失敗在第 {first_bad[0]} 發（{first_bad[1]}）｜冷卻 {cools} 次" if first_bad else "沒有失敗")
    if bads:
        rl.info("失敗的（前 10）", str(bads[:10]))
    rl.check("沒有連續失敗而收手", streak < 8, f"最後連續 {streak} 發失敗｜冷卻 {cools} 次")
    rl.check("失敗 ≤ 本趟 2%", bad <= max(2, 0.02 * max(1, n)), f"{bad}／{n}")
    return rl.finish()


if __name__ == "__main__":
    sys.exit(main())
