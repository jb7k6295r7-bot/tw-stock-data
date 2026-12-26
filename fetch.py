#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
台股資料抓取腳本 —— 在「你自己的」GitHub Actions 上執行。

為什麼存在：Claude 的排程在凌晨無人值守時，WebFetch 每一條網址都會跳核可對話框，
沒有人按就逾時，什麼都拿不到（2026-08-30 / 08-31 連續實測）。
這支腳本把「抓資料」搬到你自己這端——那是你本來就有權做的事——
Claude 的排程只讀這個 repo 產出的固定網址檔案。

設計原則（照專案的資料品質規範走）：
  1. 只用標準函式庫，不需要 pip install。
  2. 每一批資料都驗 stock_id 與日期，**驗不過就標 failed，絕不靜默填補**。
  3. 缺的就寫缺。任何欄位都不推估、不內插。
  4. 每個檔案都帶 meta（來源網址、抓取時間、筆數、最新日期），讓下游能自己複查。

輸出（**下游一律讀 CSV，不要讀 JSON**）：
  data/history/<代號>_price.csv    日K（append-only，這才是資料庫）
  data/history/<代號>_inst.csv     三大法人，一天一列
  data/history/<代號>_per.csv      本益比／股價淨值比／殖利率   ← v6
  data/history/<代號>_revenue.csv  月營收                        ← v6
  data/history/<代號>_margin.csv   融資融券餘額                  ← v6
  data/history/<代號>_capital.csv  股本（找得到才有）            ← v6
  data/history/market_*.csv        大盤指數／漲跌家數／成交統計  ← v6
  data/latest/*.csv                以上各檔的最後 300 列（報告讀這裡）
  data/latest/market_tables_raw.txt TWSE 各表的欄位偵察檔        ← v6
  data/meta/<代號>_fs_types.txt    財報裡出現過的所有 type       ← v6
  data/latest/<代號>.json、market.json  原始回應，供回頭查
  data/latest/_manifest.json       這一輪的總表（誰成功誰失敗、基準日是哪天）
  ── v7 全市場層（2026-09-02 起）──
  data/universe/daily/YYYY-MM-DD.csv  **當日全市場**日K（一天一檔，不是一檔一股）
  data/meta/stocks.csv                代號↔名稱↔市場別＋first_seen／last_seen
  data/universe/_coverage_daily.csv   每天各市場抓到幾列（回補寫 _coverage_backfill.csv）（**回測分辨「沒交易」與「沒抓到」的唯一依據**）
  data/latest/endpoint_probe.txt      端點偵察：哪一條通、位元組數、實際欄位名

v6（2026-09-02）補的是「報告一直缺、每天都寫查無」的那幾項：
本益比／淨值比、月營收、融資融券、股本（→ 周轉率與法人佔股本比重），
以及大盤的指數、漲跌家數與成交統計。
**新項目全部做成「抓不到就記錯誤、不影響其他項」**——
第一次執行的 _manifest.json 會自己回答哪幾個 dataset 真的可用。
"""

import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
# ⭐ 補上 TPEx 漏送的憑證鏈（⛔ 不降低驗證，見 `ca_chain.py`）。
#   import 就生效：它把 urllib 的預設 SSLContext 換成「系統預設＋補鏈」。
import ca_chain  # noqa: F401
from datetime import datetime, timedelta, timezone

import runlog
from twparse import roc_iso as _roc_iso

# ────────────────────────────────────────────────────────────
# 設定：要抓哪些股票
# 只放代號。這裡不放持股成本、張數或任何個人資料——repo 是公開的。
# ────────────────────────────────────────────────────────────
# 核心：持股與正式追蹤清單（claude/holdings.md、claude/watchlist.md）
CORE = [
    "7879",  # 益材科技（興櫃）
    "8289",  # 泰藝
    "2609",  # 陽明
    "6209",  # 今國光
    "3017",  # 奇鋐
]
# 2026-09-03 移出（不要再加回來，除非使用者說要）：
#   8996 高力  三大法人連續 10 個交易日淨賣超，命中 watchlist「連續 5 日法人賣超 → 移出」
#              移出理由是籌碼面不是技術面；它是上市股，日K 與法人歷史在資料庫裡查得到

# 論壇追蹤池（2026-09-02 起）。規則見專案的 claude/forum_watch.md。
# ★ 這裡的每一個代號都已用 FinMind TaiwanStockInfo 對過「代號↔名稱」（規範第 9 條），
#   名稱與市場別寫在註解裡，**下次改動也要照對一次再加**。
# ★ 這一批只是**候選來源**，不是正式追蹤清單；分數 <40 就從池子淘汰，
#   淘汰後要把它從這個清單移除，免得每天白抓。
FORUM = [
    "3406",  # 玉晶光        上市・光電業        觀察分 74（2026-09-02）
    "3661",  # 世芯-KY       上市・半導體業      觀察分 64
    "3234",  # 光環          上櫃・通信網路業    觀察分 61
    "3008",  # 大立光        上市・光電業        觀察分 54（留池觀察）
    "3443",  # 創意          上市・半導體業      觀察分 49（留池觀察）
]
# 2026-09-02 首次評分後淘汰、已從清單移除（不要再加回來，除非規則改變）：
#   2454 聯發科      觀察分 34（<40）
#   3711 日月光投控  觀察分 17（<40）
#   5267 龍翩        排除：20 日均額 0.03 億，未達 5,000 萬流動性門檻（興櫃）

STOCKS = CORE + FORUM

PRICE_START = "2025-01-01"   # 日K起日：要夠長才算得出 240MA
INST_START = "2026-01-01"    # 三大法人起日

TPE = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (compatible; tw-stock-data/1.0; +https://github.com/)"
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUT_DIR = os.path.join(_ROOT, "latest")      # 最近視窗的快照，報告讀這裡
HIST_DIR = os.path.join(_ROOT, "history")    # 累積歷史，**只增不減**，這才是資料庫
DIV_DIR = os.path.join(_ROOT, "dividend")    # 除權息事件（抓得到才有）
CHANGES = os.path.join(_ROOT, "_changes.log")
CALENDAR = os.path.join(_ROOT, "calendar.csv")

# latest 只放最近這麼多個交易日。**目的是把檔案做小**——
# 下游用 WebFetch 讀，大檔會被截斷而且會被憑空補齊（2026-08-31 實測）。
LATEST_WINDOW = 300

# 除權息事件的 dataset 名稱。**這是一個尚未在本環境驗證過的假設**，
# 所以做成「抓不到就記錯誤、不影響其他項」——讓第一次執行自己回答可不可用，
# 不要我在這裡猜完就當成事實。可用性確認後再寫進 tw-data-sources。
DIVIDEND_DATASET = "TaiwanStockDividend"

# ── v6（2026-09-02）新增的 dataset：一次把「報告一直缺的那幾項」補起來 ──
# 每一項都做成**抓不到就記錯誤、不影響其他項**，讓第一次執行自己回答可不可用，
# 不要在這裡猜完就當成事實（專案工作方法第 3、4 條）。
#
#   per      每日本益比／股價淨值比／殖利率 → 報告的 pe_pb 與 data/valuation 不必再另外抓
#   revenue  月營收 → C1 基本面
#   margin   融資融券餘額 → 融資水位、券資比、槓桿風險
#   fs       財務報表 → 財報警示三條，**同時用來找「股本」**（在外流通股數目前完全查無，
#            導致周轉率與法人佔股本比重每天都寫「查無」）
EXTRA_DATASETS = {
    "per":     "TaiwanStockPER",
    "revenue": "TaiwanStockMonthRevenue",
    "margin":  "TaiwanStockMarginPurchaseShortSale",
    "fs":      "TaiwanStockFinancialStatements",
    # ★ v6.1（2026-09-02 實測修正）：**股本不在損益表裡**。
    #   v6 第一次跑完，六檔的 capital_not_found 全中，
    #   `meta/<代號>_fs_types.txt` 顯示 TaiwanStockFinancialStatements 只有
    #   Revenue／GrossProfit／EPS 這類損益項，**完全沒有股本**。
    #   股本屬於資產負債表，所以改抓這一個。
    "bs":      "TaiwanStockBalanceSheet",
}

# 財報裡「股本」可能的 type 名稱。**不確定 FinMind 用哪一個**，所以列一組候選，
# 並且把當次看到的所有 type 另外寫成檔案（見 FS_TYPES_FILE）——
# 對不上時不要靜默放棄，要留下證據讓下次能查（與 inst_unknown_names 同一個設計）。
_CAPITAL_TYPES = ("OrdinaryShare", "CommonStock", "CommonStocks", "CapitalStock",
                  "ShareCapital", "股本", "普通股股本")
# 上面是**照優先順序**的候選；對不上時用這個較寬的樣式再撈一次當候選回報，
# 把 type 與最新的值寫進 meta/<代號>_capital_candidates.txt，下次直接照著改就好。
_CAPITAL_HINT = ("stock", "share", "capital", "股本")

# 損益表要留下來的科目（v6.3，2026-09-02）。
# 觀察分的「基本面」那一項要算**毛利率與營益率有沒有較上一季改善**，
# 先前只把 type 清單 dump 出來、沒落成 CSV，那 5 分全體都拿不到。
# 科目名稱來自 2026-09-02 實測的 meta/<代號>_fs_types.txt，**不是猜的**。
_FS_KEEP = ("Revenue", "GrossProfit", "OperatingIncome", "OperatingExpenses",
            "PreTaxIncome", "IncomeAfterTaxes", "EPS",
            "TotalNonoperatingIncomeAndExpense")

META_DIR = os.path.join(_ROOT, "meta")

FINMIND = "https://api.finmindtrade.com/api/v4/data"
TWSE = "https://www.twse.com.tw/rwd/zh"


def now_tpe():
    return datetime.now(TPE)


def get(url, retries=3, timeout=30):
    """回傳 (bytes, error)。失敗不丟例外，讓呼叫端決定怎麼記錄。

    ★ HTTPError 要把**狀態碼與回應內容的開頭**一起記下來（2026-08-31 加）。
      只記 `HTTP Error 400: Bad Request` 這種字串，看不出是額度用完、要 token、
      還是參數不合——那三種的處理方式完全不同。伺服器通常會在 body 裡講清楚。
    """
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), None
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode("utf-8", "replace")[:300]
            except Exception:  # noqa: BLE001
                body = "(讀不到 body)"
            last = f"HTTP {e.code} {e.reason} | body: {body}"
            # 4xx 重試沒有意義（額度、權限、參數錯），直接放棄
            if 400 <= e.code < 500 and e.code not in (408, 429):
                return None, last
        except Exception as e:  # noqa: BLE001 — 這裡就是要吞下所有錯並記錄
            last = f"{type(e).__name__}: {e}"
        if i < retries - 1:
            time.sleep(2 * (i + 1))
    return None, last


def get_json(url, **kw):
    raw, err = get(url, **kw)
    if err:
        return None, err
    try:
        return json.loads(raw.decode("utf-8")), None
    except Exception as e:  # noqa: BLE001
        return None, f"JSON 解析失敗 {type(e).__name__}: {e}"


def finmind(dataset, data_id, start, end):
    url = (f"{FINMIND}?dataset={dataset}&data_id={data_id}"
           f"&start_date={start}&end_date={end}")
    d, err = get_json(url)
    if err:
        return None, url, err
    if not isinstance(d, dict) or d.get("msg") != "success":
        # 把整個回應的開頭留下來——FinMind 會在 msg 裡寫明原因（額度、token、參數）
        return None, url, f"回傳非 success：{str(d)[:300]}"
    rows = d.get("data") or []
    if not rows:
        return None, url, "回傳 0 筆"
    return rows, url, None


def check_stock_id(rows, code):
    """逐筆核對代號。這是唯一能擋住『張冠李戴』的防線，不可省。"""
    bad = {str(r.get("stock_id")) for r in rows} - {str(code)}
    if bad:
        return f"stock_id 不符，出現 {sorted(bad)[:5]}"
    return None


def date_range(rows):
    ds = sorted(str(r.get("date", "")) for r in rows if r.get("date"))
    return (ds[0], ds[-1]) if ds else ("", "")


def fetch_stock(code, today):
    """單一檔股票。任何一項失敗都照實記錄，不影響其他項。"""
    out = {
        "stock_id": code,
        "fetched_at": now_tpe().isoformat(timespec="seconds"),
        "price": None,
        "institutional": None,
        "dividend": None,
        "errors": {},
    }

    rows, url, err = finmind("TaiwanStockPrice", code, PRICE_START, today)
    if err:
        out["errors"]["price"] = err
    else:
        bad = check_stock_id(rows, code)
        if bad:
            out["errors"]["price"] = bad          # 整批丟棄，不是只換欄位
        else:
            lo, hi = date_range(rows)
            out["price"] = {
                "source": url, "rows": len(rows),
                "date_min": lo, "date_max": hi, "data": rows,
            }

    rows, url, err = finmind(
        "TaiwanStockInstitutionalInvestorsBuySell", code, INST_START, today)
    if err:
        out["errors"]["institutional"] = err
    else:
        bad = check_stock_id(rows, code)
        if bad:
            out["errors"]["institutional"] = bad
        else:
            lo, hi = date_range(rows)
            out["institutional"] = {
                "source": url, "rows": len(rows),
                "date_min": lo, "date_max": hi, "data": rows,
            }

    # 除權息事件（可選）。**這個 dataset 名稱尚未在本環境驗證過**，
    # 所以抓不到只記錯誤、不影響其他項——讓第一次執行自己回答可不可用。
    rows, url, err = finmind(DIVIDEND_DATASET, code, PRICE_START, today)
    if err:
        out["errors"]["dividend"] = err
    else:
        out["dividend"] = {"source": url, "rows": len(rows), "data": rows}

    # ── v6：本益比／月營收／融資融券／財報。每一項獨立，失敗只記錯誤 ──
    # 起日各自不同：per 跟日K一樣長（要畫本益比河流圖也夠），
    # revenue 與 fs 要往前多拿一年才看得出年增與去年同期。
    starts = {"per": PRICE_START, "revenue": "2024-01-01",
              "margin": INST_START, "fs": "2024-01-01", "bs": "2024-01-01"}
    out["extra"] = {}
    for kind, dataset in EXTRA_DATASETS.items():
        rows, url, err = finmind(dataset, code, starts[kind], today)
        if err:
            out["errors"][kind] = err
            continue
        bad = check_stock_id(rows, code)
        if bad:
            out["errors"][kind] = bad          # 一樣是整批丟棄
            continue
        lo, hi = date_range(rows)
        out["extra"][kind] = {"source": url, "rows": len(rows),
                              "date_min": lo, "date_max": hi, "data": rows}

    return out


# ────────────────────────────────────────────────────────────
# 精簡 CSV 輸出（2026-08-31 加）
#
# 為什麼要有這個：下游用 WebFetch 讀檔，而 **WebFetch 對大檔會靜默截斷，
# 而且被要求「逐字輸出」時會憑空補齊到宣稱的筆數**（當日實測 77KB 的 3017.json：
# 價格段完整、籌碼段只到 1/8，後面全是 1234567、987654 這種湊出來的假數字）。
#
# 解法不是叫它「不要編」——那管不住——而是**把檔案做小**。
# 同一批資料，JSON 約 77KB，CSV 約 14KB，一次就讀得完，也就沒有補的餘地。
# JSON 仍然保留（完整、可回頭查），但**下游一律讀 CSV**。
# ────────────────────────────────────────────────────────────

# FinMind 的 name 欄位 → 三大類。
#
# 自營商有兩種寫法：上市櫃通常拆成 Dealer_self（自行買賣）＋ Dealer_Hedging（避險），
# **興櫃則是單一的 Dealer**（2026-08-31 由 7879 的 inst_unknown_names 發現）。
# ★ 兩種寫法**不可以同時累加**——那會把自營商算成兩倍。
#   所以 Dealer 只在「當天沒有出現拆開的那兩種」時才採用，邏輯在 inst_lines()。
_INST_MAP = {
    "Foreign_Investor": "foreign",
    "Foreign_Dealer_Self": "foreign",
    "Investment_Trust": "trust",
    "Dealer_self": "dealer",
    "Dealer_Hedging": "dealer",
}
_DEALER_SPLIT = {"Dealer_self", "Dealer_Hedging"}
_DEALER_TOTAL = "Dealer"

PRICE_HEADER = ["date", "open", "high", "low", "close", "volume"]
INST_HEADER = ["date", "foreign", "trust", "dealer", "total"]
PER_HEADER = ["date", "per", "pbr", "dividend_yield"]
REVENUE_HEADER = ["date", "revenue_year", "revenue_month", "revenue"]
MARGIN_HEADER = ["date", "margin_balance", "short_balance",
                 "margin_limit", "offset"]
CAPITAL_HEADER = ["date", "type", "value"]
FS_HEADER = ["key", "date", "type", "value"]
MKT_INDEX_HEADER = ["date", "close", "change", "change_pct"]
MKT_BREADTH_HEADER = ["date", "up", "down", "flat", "limit_up", "limit_down"]
MKT_AMOUNT_HEADER = ["date", "trade_value", "trade_volume", "transactions"]
MKT_INST_HEADER = ["date", "foreign", "trust", "dealer", "total"]


def _read_csv(path):
    """回傳 (header, {鍵: [欄位…]})。檔案不存在就回 (None, {})。"""
    if not os.path.exists(path):
        return None, {}
    rows = {}
    header = None
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.rstrip("\n")
            if not line:
                continue
            if i == 0:
                header = line.split(",")
                continue
            parts = line.split(",")
            rows[parts[0]] = parts
    return header, rows


def merge_history(path, header, new_lines, tag):
    """把 new_lines（已是 CSV 欄位 list）併進 path。

    回傳 (total, added, changed)，changed 是 [(date, 舊列, 新列), ...]。
    **主鍵是第一欄（date）**，同一天重跑不會產生重複列——排程會重試，必須冪等。
    """
    old_header, old = _read_csv(path)
    if old_header is not None and old_header != header:
        # 欄位變了就不要硬併——那是結構改變，要人看過
        raise ValueError(f"{path} 的欄位與現行不符：{old_header} vs {header}")
    changed = []
    added = 0
    merged = dict(old)
    for parts in new_lines:
        k = parts[0]
        if k not in merged:
            merged[k] = parts
            added += 1
        elif merged[k] != parts:
            changed.append((k, merged[k], parts))
            merged[k] = parts
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(",".join(header) + "\n")
        for k in sorted(merged):
            f.write(",".join(str(x) for x in merged[k]) + "\n")
    if changed:
        with open(CHANGES, "a", encoding="utf-8") as f:
            for k, oldrow, newrow in changed:
                f.write("{}\t{}\t{}\t舊:{}\t新:{}\n".format(
                    now_tpe().isoformat(timespec="seconds"), tag, k,
                    ",".join(str(x) for x in oldrow),
                    ",".join(str(x) for x in newrow)))
    return len(merged), added, changed


def write_window(src_path, dst_path, n=LATEST_WINDOW):
    """把歷史檔的最後 n 列複製成 latest 的小檔。"""
    header, rows = _read_csv(src_path)
    if header is None:
        return 0
    keys = sorted(rows)[-n:]
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    with open(dst_path, "w", encoding="utf-8") as f:
        f.write(",".join(header) + "\n")
        for k in keys:
            f.write(",".join(str(x) for x in rows[k]) + "\n")
    return len(keys)


def price_lines(rows):
    """FinMind 日K → CSV 欄位 list（已排序）。"""
    out = []
    for r in sorted(rows, key=lambda r: str(r.get("date", ""))):
        out.append([str(r.get("date", "")), str(r.get("open", "")),
                    str(r.get("max", "")), str(r.get("min", "")),
                    str(r.get("close", "")), str(r.get("Trading_Volume", ""))])
    return out


def inst_lines(rows):
    """FinMind 三大法人 → **一天一列**的 CSV 欄位 list。

    回傳 (lines, unknown_names)。未知的 name 會被回報，**不會被默默丟掉**。
    """
    # 先看每一天各自出現了哪些 name，才能決定自營商要用拆開的還是總計的
    names_by_day = {}
    for r in rows:
        d = str(r.get("date", ""))
        if d:
            names_by_day.setdefault(d, set()).add(str(r.get("name", "")))

    by_day, unknown = {}, set()
    for r in rows:
        d = str(r.get("date", ""))
        if not d:
            continue
        name = str(r.get("name", ""))
        if name == _DEALER_TOTAL:
            # 當天若已有拆開的自營商，總計那筆要跳過，否則自營商會被算兩次
            if names_by_day.get(d, set()) & _DEALER_SPLIT:
                continue
            col = "dealer"
        else:
            col = _INST_MAP.get(name)
        if col is None:
            unknown.add(name)
            continue
        try:
            net = int(r.get("buy", 0)) - int(r.get("sell", 0))
        except (TypeError, ValueError):
            continue
        day = by_day.setdefault(d, {"foreign": 0, "trust": 0, "dealer": 0})
        day[col] += net
    lines = []
    for d in sorted(by_day):
        v = by_day[d]
        lines.append([d, str(v["foreign"]), str(v["trust"]), str(v["dealer"]),
                      str(v["foreign"] + v["trust"] + v["dealer"])])
    return lines, sorted(unknown)


# ⭐ 2026-09-10：官方的「這格沒有值」不是一種寫法，是**一族**。
#   TWSE 寫 `--`、TPEx 同一件事寫 `----`（情報分析線 2026-09-10 實測回報）。
#   ⛔ 舊版只列舉了 `"-"`／`"--"`，`----` 是靠底下 `float()` 失敗**順便**被擋掉的
#     ——擋得住，但沒有人知道它在擋這個，也沒有人測過它。
#   ⚠ 這種「意外免疫」的代價已經看得到：情報分析線自己那一版把 `----` 轉成 NaN，
#     `JSON.stringify(NaN)` 印出來是 `null`，於是「我方 null、官方 null」
#     長得一模一樣卻被判成不符，差一點被回報成資料瑕疵。
#   ⇒ 改成明示規則：**整串都是破折號就是空值**，而且測它（selftest_num.py）。
# ⚠ 只認「整串」——`-3.40` 的負號不在此列（它不是整串破折號）。
_DASHES = "-\u2010\u2011\u2012\u2013\u2014\u2015\u2212\uff0d\u2500\u30fc"


def _is_dash(t):
    """整串（>=1 個字元）都是破折號／連字號 ⇒ 官方的「無資料」寫法。"""
    return bool(t) and all(ch in _DASHES for ch in t)


def _num(v):
    """TWSE／FinMind 的數字字串 → 純數字字串。轉不了就回空字串（**不填 0**）。

    填 0 會讓「沒有資料」看起來像「當天是 0」，那是靜默造假。
    """
    if v is None:
        return ""
    t = str(v).replace(",", "").replace("+", "").replace("%", "").strip()
    # ⛔⛔ 2026-09-26：TPEx 舊格式的漲跌寫成「- 0.35」（號與數字中間有空白）⇒ float 失敗 ⇒ 整格空白
    #   ⇒ 上櫃【所有下跌日】的漲跌都被清掉（早年 2007～2014 約 47% 的列、主窗 2015 初也有），
    #   ⚠ 而正數、0.00 照常 ⇒ 看起來只是「部分缺值」。⇒ 先拿掉字串內所有空白再判。
    t = "".join(t.split())
    if t in ("", "X", "N/A", "null", "None") or _is_dash(t):
        return ""
    try:
        float(t)
    except ValueError:
        return ""
    return t


def _isz(v):
    """`_num()` 的輸出是**字串**，`"0.00"` 是 truthy ⇒ 要判零一律走這支。

    ⛔ 這一支原本只有 `backfill.py` 有，於是 `fetch.py` 的興櫃那段用 `if not c`
      判零，`"0"` 判不掉——2026-09-10 才由 K線線量到 52 列 `close=0` 寫進去了。
    ⇒ 只留這一份，`backfill.py` 從這裡 import。
    """
    try:
        return float(v) == 0.0
    except (TypeError, ValueError):
        return True


def extra_lines(kind, rows):
    """v6 的四個新 dataset → CSV 欄位 list。欄位名照抄 FinMind 的原始欄位。"""
    out = []
    for r in sorted(rows, key=lambda r: str(r.get("date", ""))):
        d = str(r.get("date", ""))
        if not d:
            continue
        if kind == "per":
            out.append([d, _num(r.get("PER")), _num(r.get("PBR")),
                        _num(r.get("dividend_yield"))])
        elif kind == "revenue":
            out.append([d, str(r.get("revenue_year", "")),
                        str(r.get("revenue_month", "")), _num(r.get("revenue"))])
        elif kind == "margin":
            out.append([d,
                        _num(r.get("MarginPurchaseTodayBalance")),
                        _num(r.get("ShortSaleTodayBalance")),
                        _num(r.get("MarginPurchaseLimit")),
                        _num(r.get("OffsetLoanAndShort"))])
    return out


def fs_capital_lines(rows):
    """資產負債表 → 只抽「股本」那幾列，順便回報看到的所有 type 與候選。

    回傳 (lines, types_seen, candidates)。
    **對不上候選名單時不要靜默放棄**——types_seen 與 candidates 會被寫成檔案，
    下次照著改 _CAPITAL_TYPES 就好（與 inst_unknown_names 同一個設計）。
    """
    types, by_type = set(), {}
    for r in rows:
        t = str(r.get("type", ""))
        types.add(t)
        d, v = str(r.get("date", "")), _num(r.get("value"))
        if d and v:
            by_type.setdefault(t, []).append((d, v))

    pick = next((t for t in _CAPITAL_TYPES if t in by_type), None)
    lines = []
    if pick:
        for d, v in sorted(by_type[pick]):
            lines.append([d, pick, v])

    # 沒中就把「看起來像股本」的都列出來當候選，附最新一筆的值
    candidates = []
    if not pick:
        for t in sorted(by_type):
            low = t.lower()
            if any(h in low for h in _CAPITAL_HINT):
                d, v = sorted(by_type[t])[-1]
                candidates.append(f"{t}\t{d}\t{v}")
    return lines, sorted(types), candidates


# ────────────────────────────────────────────────────────────
# 大盤：從 market.json 抽成小 CSV（v6，2026-09-02）
#
# 為什麼要抽：market.json 裡的 T86 是全市場約 1,000 檔，檔案很大，
# **下游用 WebFetch 讀大檔會被截斷並憑空補齊**（規範第 14 條）。
# 所以大盤也照個股的作法：JSON 留著回頭查，另外產出一天一列的小 CSV。
#
# ★ TWSE 這幾張表的實際欄位順序**尚未在本環境驗證過**，所以：
#   1. 解析失敗只記錯誤，不影響其他項；
#   2. 不論成功失敗，都把表名與前幾列原樣寫進 market_tables_raw.txt，
#      讓下一次可以照著改，而不是靠猜。
# ────────────────────────────────────────────────────────────

def _twse_tables(d):
    """TWSE 的 json 有兩種形狀：新的 {"tables":[…]}、舊的 {"fields":…,"data":…}。"""
    if not isinstance(d, dict):
        return []
    if isinstance(d.get("tables"), list):
        return [t for t in d["tables"] if isinstance(t, dict)]
    if d.get("fields") and d.get("data"):
        return [{"title": d.get("title", ""), "fields": d["fields"], "data": d["data"]}]
    # ★ 第三種形狀：**編號鍵**（`fields1`/`data1` … `fields9`/`data9`）。
    #   TWSE 舊版 MI_INDEX 就是這樣回的——一個回應裡塞好幾張表，
    #   用序號區分而不是放進 tables 陣列。
    #   2026-09-03 實測：2015 年整年回補時 twse 每一天都「失敗」，
    #   而 2026-08-28 的同一條端點卻正常，差別只在日期 → 高度懷疑是這個。
    #   不支援它的話，症狀是「連得上、stat=OK、解析出 0 列」，
    #   看起來跟「那天沒有資料」一模一樣。
    out = []
    for k in sorted(d.keys()):
        if not k.startswith("fields"):
            continue
        suffix = k[len("fields"):]
        dk = "data" + suffix
        if isinstance(d.get(k), list) and isinstance(d.get(dk), list):
            out.append({"title": d.get("title" + suffix, d.get("title", "")),
                        "fields": d[k], "data": d[dk]})
    if out:
        return out
    return []


def _dump_tables(market, path):
    """把所有表的標題、欄位名與前兩列寫成純文字。**這是給人看的偵察檔。**"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for key in ("index", "summary", "bfi82u"):
            blk = market.get(key)
            if not blk:
                f.write(f"== {key}: （未取得）\n")
                continue
            for t in _twse_tables(blk.get("data")):
                f.write(f"== {key} / {t.get('title', '')}\n")
                f.write(f"   fields: {t.get('fields')}\n")
                for row in (t.get("data") or [])[:2]:
                    f.write(f"   row: {row}\n")
        f.write("（本檔只供對欄位，解析穩定後可以不必再看）\n")


def _find_table(market, key, title_kws=(), field_kw=None):
    """在某個區塊裡找出符合條件的表。title_kws 任一命中即可。"""
    blk = market.get(key)
    if not blk:
        return None
    for t in _twse_tables(blk.get("data")):
        title = str(t.get("title", ""))
        fields = [str(x) for x in (t.get("fields") or [])]
        if title_kws and not any(k in title for k in title_kws):
            continue
        if field_kw and not any(field_kw in f for f in fields):
            continue
        return t
    return None


def _find_row(market, key, title_kw, row_kw):
    """在某個表裡找出第一欄含 row_kw 的那一列。找不到回 None。"""
    blk = market.get(key)
    if not blk:
        return None
    for t in _twse_tables(blk.get("data")):
        if title_kw and title_kw not in str(t.get("title", "")):
            continue
        for row in (t.get("data") or []):
            if row and row_kw in str(row[0]):
                return [str(x) for x in row]
    return None


def _split_paren(v):
    """『587(19)』→ ('587', '19')。沒有括號就回 (值, '')。"""
    t = str(v).strip()
    if "(" in t and t.endswith(")"):
        main, _, rest = t.partition("(")
        return _num(main), _num(rest[:-1])
    return _num(t), ""


# 三大法人買賣金額統計表的單位名稱 → 三大類。
# ★ 與個股籌碼同一個雙重計算陷阱：自營商有「自行買賣」「避險」兩列，
#   有些日期還會多一列合計。**拆開的兩列存在時，合計那列要跳過。**
_BFI_MAP = [
    ("外資及陸資(不含外資自營商)", "foreign"),
    ("外資自營商", "foreign"),
    ("外資及陸資", "foreign"),
    ("投信", "trust"),
    ("自營商(自行買賣)", "dealer"),
    ("自營商(避險)", "dealer"),
]
_BFI_DEALER_TOTAL = "自營商"
_BFI_SKIP = ("合計", "總計")


def _fix_index_sign(path):
    """market_index.csv：change 與 change_pct 正負號不一致的列 ⇒ change_pct 跟著 change 的號。→ 修了幾列。

    ⭐ 冪等、每趟跑：修 2026-09-02 起被負負得正寫錯的舊列（情報 1112-0120），之後正常就是 0 列。
    ⛔ 只動 change_pct 的正負號，不動數值與其他欄；change 為 0 或空的列不動。
    """
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0][:4] != ["date", "close", "change", "change_pct"]:
        return 0
    n = 0
    for r in rows[1:]:
        if len(r) < 4 or not r[2] or not r[3]:
            continue
        try:
            c, p = float(r[2]), float(r[3])
        except ValueError:
            continue
        if c != 0 and p != 0 and (c < 0) != (p < 0):
            r[3] = str(-p)
            n += 1
    if n:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
        os.replace(tmp, path)
    return n


def market_lines(market, day):
    """回傳 ({名稱: CSV 欄位 list}, errors)。抽不到的那一項就不放進 dict。

    ★ 三張表的實際形狀已於 2026-09-02 由 market_tables_raw.txt 確認，
      v6 的第一版三項有兩項解析失敗，就是因為當時是用猜的：
      - 大盤統計資訊的標題是「115年09月01日 大盤統計資訊」，**不含「成交」兩字**
      - 成交統計的欄位順序是 金額 → 股數 → 筆數，不是股數在前
      - 漲跌證券數合計是 **欄位＝整體市場／股票，列＝上漲／下跌／持平**，
        不是一列裡塞五個數字
    """
    out, errs = {}, {}

    # ── 加權指數 ──────────────────────────────────────────────
    # fields: ['指數','收盤指數','漲跌(+/-)','漲跌點數','漲跌百分比(%)','特殊處理註記']
    r = _find_row(market, "index", "價格指數(臺灣證券交易所)", "發行量加權股價指數") or \
        _find_row(market, "index", "", "發行量加權股價指數")
    if r and len(r) >= 5:
        sign = -1 if "-" in r[2] else 1
        chg, pct = _num(r[3]), _num(r[4])
        # ⛔ 2026-11-15（情報 1112-0120）：證交所約 9 月起「漲跌百分比」自己就帶負號 ⇒ 再乘 sign 變成負負得正
        #   （09-02 起 24 個下跌日 change_pct 全是正的）⇒ 兩欄都先取絕對值，正負號只由「漲跌(+/-)」決定
        out["index"] = [day, _num(r[1]),
                        (str(sign * abs(float(chg))) if chg else ""),
                        (str(sign * abs(float(pct))) if pct else "")]
    else:
        errs["index"] = "找不到『發行量加權股價指數』那一列"

    # ── 漲跌家數 ──────────────────────────────────────────────
    # fields: ['類型','整體市場','股票'] ／ 列：上漲(漲停)、下跌(跌停)、持平…
    # ★ 一律取「股票」那一欄，**不是整體市場**（後者含權證與 ETF）。
    t = _find_table(market, "summary", ("漲跌證券數",), None)
    if t:
        fields = [str(x) for x in (t.get("fields") or [])]
        col = fields.index("股票") if "股票" in fields else 2
        if "股票" not in fields:
            errs["breadth_scope"] = f"欄位沒有『股票』，改用第 {col} 欄：{fields}"
        vals = {"up": "", "down": "", "flat": "", "lu": "", "ld": ""}
        for row in (t.get("data") or []):
            if not row or len(row) <= col:
                continue
            label = str(row[0])
            main, paren = _split_paren(row[col])
            if "上漲" in label:
                vals["up"], vals["lu"] = main, paren
            elif "下跌" in label:
                vals["down"], vals["ld"] = main, paren
            elif "持平" in label or "平盤" in label:
                vals["flat"] = main
        if vals["up"] and vals["down"]:
            out["breadth"] = [day, vals["up"], vals["down"], vals["flat"],
                              vals["lu"], vals["ld"]]
        else:
            errs["breadth"] = f"漲跌證券數表找到了但取不到值：{[r[:1] for r in (t.get('data') or [])][:6]}"
    else:
        errs["breadth"] = "找不到漲跌證券數合計那張表"

    # ── 成交統計 ──────────────────────────────────────────────
    # fields: ['成交統計','成交金額(元)','成交股數(股)','成交筆數']
    t = _find_table(market, "summary", ("大盤統計",), "成交金額")
    if t:
        # ★ 列名是「1.一般股票」，**不是「股票」**（2026-09-02 實測；
        #   同一張表還有 2.台灣存託憑證、認購售權證等，不可誤取）。
        def _is_stock_row(r):
            lab = str(r[0]).strip()
            return "一般股票" in lab or lab.split(".")[-1].strip() == "股票"
        row = next((r for r in (t.get("data") or []) if r and _is_stock_row(r)), None)
        if row and len(row) >= 4:
            out["amount"] = [day, _num(row[1]), _num(row[2]), _num(row[3])]
        else:
            errs["amount"] = "大盤統計資訊裡沒有『股票』那一列"
    else:
        errs["amount"] = "找不到大盤統計資訊那張表"

    # ── 三大法人買賣金額（單位：元） ────────────────────────────
    # fields: ['單位名稱','買進金額','賣出金額','買賣差額']
    t = _find_table(market, "bfi82u", ("三大法人",), "買賣差額")
    if t:
        rows = [[str(x) for x in r] for r in (t.get("data") or []) if r]
        names = {r[0].strip() for r in rows}
        has_split = any("自營商(" in n for n in names)
        agg = {"foreign": 0.0, "trust": 0.0, "dealer": 0.0}
        unknown, got = [], False
        for r in rows:
            name = r[0].strip()
            if any(k in name for k in _BFI_SKIP):
                continue
            if name == _BFI_DEALER_TOTAL and has_split:
                continue          # 拆開的已經算過，合計要跳過，否則自營商算兩次
            col = next((c for k, c in _BFI_MAP if name.startswith(k)), None)
            if col is None:
                col = "dealer" if name.startswith(_BFI_DEALER_TOTAL) else None
            if col is None:
                unknown.append(name)
                continue
            v = _num(r[3]) if len(r) >= 4 else ""
            if v:
                agg[col] += float(v)
                got = True
        if got:
            tot = agg["foreign"] + agg["trust"] + agg["dealer"]
            out["inst"] = [day, str(int(agg["foreign"])), str(int(agg["trust"])),
                           str(int(agg["dealer"])), str(int(tot))]
        else:
            errs["inst"] = "三大法人表找到了但取不到買賣差額"
        if unknown:
            errs["inst_unknown_names"] = unknown
    elif "bfi82u" not in market:
        errs["inst"] = "BFI82U 未取得"
    else:
        errs["inst"] = "找不到三大法人買賣金額統計表"

    return out, errs


def write_calendar(all_dates):
    """交易日曆：各檔日期集合的聯集。

    **用日期集合比對，不要用筆數。** 台股有颱風停市這類不規則缺口，
    比筆數會漏掉——這個專案已經踩過（見規範第 8 條）。
    """
    os.makedirs(os.path.dirname(CALENDAR), exist_ok=True)
    with open(CALENDAR, "w", encoding="utf-8") as f:
        f.write("date\n")
        for d in sorted(all_dates):
            f.write(d + "\n")
    return len(all_dates)


# ══════════════════════════════════════════════════════════
# 全市場層（v7，2026-09-02）
#
# 為什麼要有這一層：使用者要把資料庫擴到全市場（約 2,100 檔）。
# **逐檔抓是錯的做法**——2,100 檔 × 每天 2 個 dataset = 4,200 個請求，
# FinMind 免費版跑不完。交易所本來就有「當日全市場」端點，
# **一天幾個請求就涵蓋整個市場，800 檔和 2,100 檔成本一樣**。
#
# ★ 檔案是「一天一檔」，不是「一檔一股」。
#   git 存的是整個檔案的新版本，不是新增的那一列。2,100 個檔案每天各加一列，
#   等於每天把整個資料庫重存一遍（約 300MB/天）。一天一檔則是 200KB/天。
#
# ★ 端點路徑都是**待驗證的假設**。所以每個都給候選清單、逐一試，
#   並把實際的 HTTP 狀態、位元組數、欄位名寫進 endpoint_probe.txt。
#   **第一次執行自己回答哪一條可用**，不要用猜的當結論。
# ══════════════════════════════════════════════════════════

UNI_DIR = os.path.join(_ROOT, "universe")
PROBE = "endpoint_probe.txt"

UNIVERSE_HEADER = ["key", "date", "stock_id", "name", "market",
                   "open", "high", "low", "close", "volume", "amount",
                   "change", "limit", "shares", "transactions", "price_basis",
                   "last_price"]
# ⭐ last_price（2026-09-10 加，**接在最後**）＝官方的「最後成交價」。
#   ⛔ 只有興櫃會有值：上市／上櫃的 `close` 本來就是最後撮合價，不必再存一次。
#
#   ⚠ 為什麼不直接把興櫃的 `close` 換成它（K線線 13:10 背書、我方同裁）：
#     換掉的話 `close` 這一欄在**時間軸上會斷成兩段**（補之前是均價、補之後是收盤價），
#     ⇒ **任何跨那個時點的長區間統計都會靜默錯掉，而且沒有任何欄位標記它。**
#   ⇒ `close` 維持均價（`price_basis` 標著），最後成交價另存這一欄。
#
#   ⚠ 兩者**真的不同**：K線線 09-09 量到 363 檔裡有 **318 檔**兩者不一樣。
#     興櫃流動性極低，最後成交價可能由**一筆 1 股**的交易決定 ⇒
#     ⛔ 拿它算報酬序列要自己知道在做什麼；均價才是這個市場比較有代表性的那個數。
#
#   ⚠ 範圍：**2026-09-10 之前的日檔沒有這一欄**（空字串），
#     而且這一欄**不會回補**——興櫃的歷史逐日檔我方本來就沒有全市場來源
#     （`data/universe/esb/` 是逐檔逐月，另一條路）。
# shares＝發行股數。**只有上櫃那條端點有給**，上市與興櫃留空
#（上市與興櫃改由 capital.py 補進 data/meta/capital.csv，不寫回這裡）。
# transactions＝成交筆數。上市與上櫃都有；興櫃端點沒有，留空。
# ★ price_basis＝這一列的 close 是什麼價（v7.8，2026-09-03 加）。
#   上市／上櫃留空＝收盤價。興櫃填「均價/額推算」——因為興櫃根本沒有收盤價，
#   而 daily 與 esb 兩份檔如果一個存最後成交價、一個存加權均價，
#   同一檔同一天會有兩個價，**而且看不出來哪個是哪個**。
#   2026-09-02 實測差異：5267 差 4.8%、6434 差 2.1%、7879 差 0.9%。
#   興櫃流動性極低，最後成交價可能由一筆 1 股的交易決定，所以一律採均價。
def _lock_dir(chg):
    """鎖死（開＝高＝低＝收）那一天的方向：`up` / `down` / `flat`。

    ⛔ **不可以寫 `"down" if chg else "flat"`**——`chg` 是**字串**，
       而 `"0.0"` 是 truthy，於是「整天鎖死在平盤」會被判成**跌停**。
       2026-09-09 全庫實測：`limit=down` 但 `change` 恰為 0 的有 **50,382 列**，
       佔所有 `down` 的 **47.7%**；而 `flat` 只在 `change` 是空字串時出現過（5,379 列）
       ——也就是說「平盤鎖死」這個值**結構上根本走不到**。
       例：2015-01-05 1516 開＝高＝低＝收＝14.00、change 0.0，被標成跌停。

    ⚠ 這與 2026-09-08 抓到的 `str(v or "")` 是**同一族**：
       0 在兩種寫法裡都被當成「沒有值」。差別只在一個是數字 0、一個是字串 "0.0"。

    ⚠ 解析不出來的（空字串、非數字）維持原行為回 `flat`，不在這次一起改——
       那是另一個語意問題（「不知道」不等於「平盤」），要改要先講。
    """
    try:
        v = float(str(chg).replace(",", "").strip())
    except (TypeError, ValueError):
        return "flat"
    return "up" if v > 0 else ("down" if v < 0 else "flat")


def one_price(o, h, l, c, chg):
    """→ `limit` 欄的值：一價到底就回方向（`up`／`down`／`flat`），否則回 `""`。

    ⭐ **只有這一份實作**（CLAUDE.md 四點五）：`parse_twse_daily` 與
      `parse_openapi_daily` 共用。⚠ 2026-09-13 之前這三行**在兩支各抄一份**，
      ⛔ 而那正是本專案六次事故的形狀（「改一邊，另一邊沒跟上，沒有人會發現」）。

    ⛔⛔ 這一欄叫 `limit`，⚠ 而它**不是漲跌停旗標**——判準只有
      「開＝高＝低＝收」，**從來沒有跟當天的漲跌停價比過**。
      2026-09-13 全庫實測（5,529,865 列）：非空 177,153 列裡
      |漲跌幅| ≥ 9.5% 的只有 10,710 列 ⇒ **精確度上限 6.0%**。
    ⇒ 它誠實回答的只有那一句字面：**這一天這一檔只成交在一個價位**
      （拿來當流動性／可成交性旗標是對的）。
    ⚠ 欄名取錯了，⛔ 而改名會動到每一個日檔 ⇒ 定義寫死在
      `docs/READ_CONTRACT.md`〈`limit` 欄不是漲跌停旗標〉。
    """
    if o and h and l and c and o == h == l == c:
        return _lock_dir(chg)
    return ""


STOCKS_HEADER = ["stock_id", "name", "market", "kind", "first_seen", "last_seen"]

# ⭐⭐ 台灣存託憑證（TDR）：**官方證券種類欄**＝`data/meta/industry.csv` 的
#   `industry_code == 91`（市場情報分析線 2026-09-17 0010 裁）。
#   ⚠ 雙向驗過：`industry_code == 91` 的恰好 10 檔、名稱全部以 `-DR` 結尾；
#     而在市的 `-DR` 結尾檔，代碼**全部**是 91（`docs/READ_CONTRACT.md` 第 122 行）。
INDUSTRY_CSV = os.path.join(META_DIR, "industry.csv")
DR_INDUSTRY_CODE = "91"

# ⛔ 名稱退路，**只有這三檔**：它們已停止交易 ⇒ 不在 `industry.csv` 裡，
#   而它們是**四碼**⇒ 沒有這一行的話會落在 `kind="stock"`（＝普通股母體裡多 3 檔）。
# ⭐⭐ 而 0010 §二要求這一行旁邊逐字寫下（⛔ 不可以刪，它是這三格的出處）：
#     **本 3 檔是名稱比對、官方欄無覆蓋**
# ⚠ 而它**刻意不是**一條「名稱以 -DR 結尾就算」的通則：
#   `stocks.csv` 裡 `-DR` 結尾共 21 檔，其中 11 檔已停 ⇒ 另外 8 檔是**六碼**
#   ⇒ 它們本來就落在 `kind="other"`、⛔ 不在任何母體裡 ⇒ 改不改都沒有後果。
#   ⇒ ⭐ 具名三檔是**可稽核**的，⛔ 而「猜名稱」是這支分類器一開始就否決的做法。
NAME_FALLBACK_DR = ("9106", "9157", "9188")

_DR_CACHE = None


def dr_codes(path=None):
    """→ 台灣存託憑證的代號集合（官方欄 ∪ 具名的三檔名稱退路）。

    ⛔ **讀不到對照表就大聲失敗**（四點六）：靜靜回一個空集合的話，
    那 4 檔在市 TDR 會**無聲地**回到普通股母體裡，⚠ 而畫面上完全正常。
    ⭐ 而判準是「**對照表有沒有內容**」，⛔ 不是 `os.path.exists`
    ——一個空殼檔會讓後者靜靜放行（`otc_adj.check_official_table()` 同一條）。

    ⚠ 而「`industry_code == 91` 有幾列」**不可以**拿來當斷言：
    ⛔ TDR 全部下市的那一天它就是 0，而那是**對的**
    （七點⑦：一條要有壞樣本才驗得到的斷言，壽命等於那個壞樣本）。
    """
    global _DR_CACHE
    if path is None and _DR_CACHE is not None:
        return _DR_CACHE
    p = path or INDUSTRY_CSV
    rows = []
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    if not rows:
        raise RuntimeError(
            f"⛔ 讀不到證券種類對照表（{p}）⇒ TDR 會被分回普通股母體。"
            "⚠ 判準是『對照表有沒有內容』，⛔ 不是檔案在不在")
    got = {(r.get("stock_id") or "").strip() for r in rows
           if (r.get("industry_code") or "").strip() == DR_INDUSTRY_CODE}
    got |= set(NAME_FALLBACK_DR)
    got.discard("")
    if path is None:
        _DR_CACHE = got
    return got


def _kind(code, name=None):
    """粗分類，只用代號規則，**不猜**。

    ⚠ `name` 保留只是為了舊呼叫端（它從來沒被用到——⭐ 這一支的重點就是
      「只看代號、不看名稱」）。`backfill._kind` 原本是另一份一模一樣的實作，
      2026-09-10 收成這一份。

    2026-09-02 實測（v7.0 第一次全市場執行）：
    - 上市走 `ALLBUT0999`，**本來就不含權證**；1,371 列 = 4碼 1,092 ＋ 5碼 134 ＋ 6碼 145。
    - **上櫃的 openapi 沒有這個過濾**：5,709 列裡有 **4,844 是權證**
      （`706985 原相永豐5B購02` 這種，代號 70～73 開頭）。
    → 權證必須排除：它不是股票，而且佔了 70% 的體積。

    ## ⚠⚠ 已知後果（2026-09-16 量到）：**TDR 被代號長度切成兩半**

    「只用代號規則」是刻意的（⛔ 猜名稱更糟），⚠ 而它有一個**看得見的後果**，
    在這裡寫下來是因為下游已經踩到了：

    ```
    （2026-09-16 當時）data/meta/stocks.csv 裡名稱含 `-DR` 的共 10 檔（全部 twse）
      4 碼   9103 9105 9110 9136          ⇒ 落在 **kind="stock"**
      6 碼   910322 910861 911608 911622 911868 912000  ⇒ 落在 kind="other"
    ```

    ⚠⚠ **上面那個 10 是 2026-09-16 的母體，⛔ 不是現況**（⭐ 這一行 09-24 補的：
    一個沒有標日期的數字，讀的人會當成現在的）。2026-09-24 逐檔實測：

    ```
    名稱含 `-DR` 共 **21 檔**（全部 twse）
      4 碼  7 檔（9103 9105 9106 9110 9136 9157 9188）⇒ 全部 kind="dr" ✅
      6 碼 14 檔 ⇒ kind="dr" 6 檔、kind="other" **8 檔**
        那 8 檔（910482 910708 910801 911611 911616 911619 911626 912398）
        共同點：六碼、都已停止交易（last_seen 2016-05 ~ 2021-12）、
        ⛔ 而且【不在】`industry.csv` 也不在 `industry_esb` ⇒ 拿不到 91 ⇒ 掉進下面的⑤
    ⇒ ⭐ 根因是 `kind` 由一份【當前值】清單推出來 ——
      在那份清單拍下來之前就退場的代號沒有列。
    ⇒ ✅ 而母體不受影響：六碼永遠進不了 `kind=="stock"`
      （2026-09-24 實測 `kind=="stock" ∧ market∈{twse,tpex}` ＝ 2,126 檔，其中 DR **0 檔**）
    ⇒ ⚠ 但「要 DR 全集」的地方⛔ 不可以用 `kind=="dr"`（只找到 13／21）
      ⇒ 用名稱含 `-DR`。
    ```

    ⇒ ⛔ 它們**十檔都是台灣存託憑證**，而這支分類器把它們分進兩類。
    ⚠ 後果：`backtest/data.load_universe()`（`kind=="stock"` ＋ twse/tpex ＝ 2,130 檔）
    的「普通股」母體裡**有 4 檔 TDR**。
    ⇒ 回測線 2026-09-16 的「TDR 部分覆蓋、結構缺 1 檔／10 股-月」就是 9103
    落在那個母體裡、而它沒有月營收面板（9105 反而有 140 期）。

    ## ✅ 已裁、已改（市場情報分析線 2026-09-17 0010）

    裁的是**一次到底、不分批**，理由是：真正讀 `stocks.csv` 的 `kind` 是 13 支，
    ⭐ 而**只有 2 支影響結果**（`load_universe` 與 `official_stats` 的母體），
    其餘 11 支是稽核／覆蓋率／分格 ⇒ 它們沒有前瞻紀錄 ⇒ 不需要版本邊界。

    ⇒ ⭐ 判準改成**官方證券種類欄**（`industry.csv` 的 `industry_code == 91`），
    ⛔ 不是代號長度、⛔ 也不是名稱——⚠ 只有已停交易的**三檔**走具名退路
    （`NAME_FALLBACK_DR`，那一行旁邊寫著它的出處）。
    ⇒ 後果（實測重算 `stocks.csv` 全表）：**13 檔**改類，其中**四碼的 7 檔**
    （在市 9103／9105／9110／9136 ＋ 已停 9106／9157／9188）從 `kind="stock"`
    變成 `kind="dr"` ⇒ ⭐ 普通股母體 **2,130 → 2,123**（＝ 0006／0010 釘死的那個數）；
    另外 6 檔是六碼、本來就在 `other`（⛔ 不在任何母體裡）⇒ 對結果沒有影響。

    ⚠ 而 `kind="dr"` 是一個**新的值** ⇒ 下游凡是把 kind 當列舉在分格的，
    會多出一格；⛔ 把它讀成「未知」而丟掉的地方要自己補。
    """
    c = str(code)
    if c in dr_codes():
        return "dr"           # 台灣存託憑證（官方證券種類欄 91 ∪ 具名三檔）
    if len(c) == 6 and c[0] == "7":
        return "warrant"      # 權證（上櫃 70～73 開頭），**不寫進 daily**
    if c.startswith("00"):
        return "etf"          # ETF／ETN／期信
    if len(c) == 5:
        return "special"      # 特別股、TDR 等
    if len(c) == 6:
        return "other"        # 受益證券、REITs 等
    return "stock"            # 四碼＝真正的股票


def _candidates(ymd, day_slash=""):
    """每個市場的候選端點，依序試，第一個成功的就用。

    ymd = 20260902（TWSE 用）；day_slash = 2026/09/02（TPEx 新站用）。
    """
    return {
        "twse": [
            # 每日收盤行情（全部，**不含權證與債券**）
            f"{TWSE}/afterTrading/MI_INDEX?date={ymd}&type=ALLBUT0999&response=json",
            f"https://www.twse.com.tw/exchangeReport/MI_INDEX?date={ymd}&type=ALLBUT0999&response=json",
            # ⚠ 這一條**沒有 date 參數**，永遠回「最近一個交易日」。
            #   ⛔ 留著是因為它在前兩條被限流時仍拿得到當天資料，
            #     但**只有在它自述的日期正好等於 today 時才會被採用**
            #     （上面那道 `_same_day`）。⛔ 不可以把這道拿掉。
            f"{TWSE}/afterTrading/STOCK_DAY_ALL?response=json",
        ],
        # ★ 2026-09-02 回補 probe 證實：`afterTrading/otc` 比 openapi 好很多，改為第一順位。
        #   openapi 回 5,709 列（含 4,844 檔權證）；這一條回 998 列、**原生就不含權證**，
        #   而且多了「發行股數」（＝在外流通股數，可直接算市值與周轉率）
        #   與「次日漲停價／次日跌停價」。**回補與每日用同一條，形狀才會一致。**
        "tpex": [
            f"https://www.tpex.org.tw/www/zh-tw/afterTrading/otc?date={day_slash}&type=EW&id=&response=json",
            "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes",
        ],
        "emerging": [
            "https://www.tpex.org.tw/openapi/v1/tpex_esb_latest_statistics",
        ],
    }


def _probe_write(lines):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, PROBE), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ── ⭐ 上市的「發行股數」：`data/universe/daily/` 的 `shares` 欄十一年來全期是空的 ──
#
#   實測（2026-09-10，我方本地檔）：
#       2026-09-08 twse 1,382 列｜shares 空 1,382（100.0%）
#       2020-06-30 twse 1,100 列｜shares 空 1,100（100.0%）
#       2015-01-05 twse   903 列｜shares 空   903（100.0%）
#       上櫃同期：0.0%
#   ⇒ 上市那一半**從來沒有過**。根因：`MI_INDEX?type=ALLBUT0999` 沒有那一欄，
#     而上櫃的 `afterTrading/otc` 有 ⇒ 同一支解析器、兩種結果，看不出來。
#   ⚠ `_data_audit.md` 也沒點名這件事（它只說「上櫃股數」是 B 級）。
#
#   市場情報分析線 2026-09-10 01:45 找到 `fund/MI_QFIIS` 有「發行股數」，
#   實測 1,362 檔、涵蓋我方 1,374 檔裡的 1,357 檔。
#
# ⛔ 三道守門（每一道都對應今晚踩過的一個坑）：
#   ① **回應日期必須是我請求的那一天**——TWSE 這一族端點對錯的日期參數
#      **不報錯、靜靜回今天**（`dailyMarktVal` 今晚才踩過）。
#   ② 欄位用**名稱**定位，對不上就整批拒收並回欄名，⛔ 不猜位置。
#   ③ **0 列一律當失敗**，不是「那天沒有股票」。
QFIIS_URL = (TWSE + "/fund/MI_QFIIS?date={ymd}&selectType=ALLBUT0999&response=json")


def twse_shares(day, getter=None):
    """→ ({代號: 發行股數字串}, note)。⛔ 拿不到回 ({}, 原因)，不丟例外、不擋當天其他資料。"""
    ymd = day.replace("-", "")
    raw, err = (getter or get)(QFIIS_URL.format(ymd=ymd))
    if err or not raw:
        return {}, f"抓不到：{str(err)[:90]}"
    try:
        d = json.loads(raw.decode("utf-8", "replace"))
    except ValueError as ex:                                     # noqa: BLE001
        # ⛔ 這裡**不可以**只當成「解析失敗」：TWSE 會被 CDN 擋成 HTTP 428 並回 HTML，
        #   看起來就像 JSON 壞掉。市場情報分析線 2026-09-10 01:15 實測到的。
        head = raw[:80].decode("utf-8", "replace").replace("\n", " ")
        return {}, (f"回的不是 JSON（{str(ex)[:40]}）｜開頭={head!r}"
                    "　⚠ 若開頭是 HTML，多半是**被 CDN 擋**，不是端點壞了")
    tabs = _twse_tables(d)
    if not tabs:
        return {}, f"回應裡沒有表（stat={d.get('stat')!r}）"
    t = tabs[0]
    fields = [str(x) for x in (t.get("fields") or [])]
    said = f"{t.get('title', '')} {d.get('date', '')}"
    roc = f"{int(day[:4]) - 1911}年{int(day[5:7])}月{int(day[8:10])}日"
    if ymd not in said and roc not in said.replace(" ", ""):
        return {}, (f"⛔ 回應沒有講出我請求的日期（要 {ymd} 或 {roc}）"
                    f"｜它說的是 {said[:70]!r}"
                    "　⚠ 這一族端點日期參數寫錯會**靜靜回今天**")
    # ⚠ 2026-09-10 市場情報分析線實測：這張表**四個年代欄位不同**——
    #   2005 版 11 欄、2010 起 12 欄；2009 以後欄名從「外資…」全部改成「外資**及陸資**…」。
    #   ⭐ 但 `發行股數` 那一欄名**四個年代完全相同**（都在索引 3）⇒ 我要的那一欄不受影響。
    #   ⇒ 這裡只定位「代號」與「發行股數」兩欄，其餘一概不碰 ⇒ 改名不影響本支。
    #   ⛔ 代號欄用「結尾是代號」比對，不要用 `"代號" in f`——
    #     那會先撞上 `ISIN代號`（同一張表裡就有），把 ISIN 當成股票代號，
    #     然後**每一列都對不上**，而且看起來像「官方那張表沒有這幾檔」。
    i_code = i_sh = None
    for i, f in enumerate(fields):
        g = str(f).strip()
        if i_code is None and g.endswith("代號") and "ISIN" not in g.upper():
            i_code = i
        if i_sh is None and "發行股數" in g:
            i_sh = i
    if i_code is None or i_sh is None:
        return {}, f"欄位對不上（缺 {'代號' if i_code is None else '發行股數'}）：{fields}"
    rows = t.get("data") or []
    if not rows:
        # ⚠ 2026-09-10 情報分析線實測：2015-01-01／01-02（非交易日）也是
        #   `stat:OK`＋日期正確＋**0 列** ⇒ 那時候 0 列是**正確答案**不是失敗。
        #   ⭐ 本支只在「那一天已經解析出行情列」之後才被呼叫（見 `fill_twse_shares`
        #     的呼叫端 `if all_lines:`），所以走到這裡就一定是交易日 ⇒ 0 列是真的失敗。
        return {}, (f"回了 0 列（{said[:50]!r}）⛔ 當失敗——"
                    "本支只在有行情列的日子才會被呼叫，所以這天一定是交易日")
    out = {}
    for r in rows:
        if not isinstance(r, list) or len(r) <= max(i_code, i_sh):
            continue
        code = str(r[i_code]).strip()
        sh = str(r[i_sh]).replace(",", "").strip()
        if code and sh and sh not in ("-", "--"):
            out[code] = sh
    return out, f"{len(rows)} 列｜取得 {len(out)} 檔的發行股數"


def fill_twse_shares(lines, day, getter=None):
    """把上市列的空 `shares` 補上。→ (補了幾列, note)

    ⛔ **只補空的**：已經有值的不動（那是端點自己給的，優先）。
    ⛔ 補不到不是錯誤——這一天照樣寫出去，只是那一欄仍然空。
      ⚠ 但 note 一定要帶出去，否則「補不到」會被讀成「本來就沒有上市股」。
    """
    need = [r for r in lines
            if str(r[4]) == "twse" and not str(r[13] or "").strip()]
    if not need:
        return 0, "上市列的 shares 都已經有值（或今天沒有上市列）"
    m, note = twse_shares(day, getter=getter)
    if not m:
        return 0, f"✗ {note}"
    n = 0
    for r in need:
        v = m.get(str(r[2]).strip())
        if v:
            r[13] = v
            n += 1
    return n, (f"{note}｜補上 {n}／{len(need)} 列"
               + ("" if n == len(need) else
                  f"　⚠ 有 {len(need) - n} 檔官方那張表沒有"))


def first_date_compact(v):
    r"""抽出字串裡**第一個**日期，正規化成西元 YYYYMMDD；抽不到回空字串。

    ★ 不可以用「把所有數字串起來再取前 8 碼」——
      `title` 長成「104年07月16日 至 104年07月16日」，
      串起來會變成 `10407161040716`，取前 8 碼得到 `10407161`，是垃圾。

    ## ⛔⛔ 2026-09-10 第二次修這一支，而這一次它**算出了一個錯日期**

    `feeds:tib` 整段回補失敗，訊息是
    `日期不符(title=2021年07月02日每日創新板股票成交量值)`。

    ⚠ 表面看像「解不出來」，**實際上是解出來了，解成 1932-07-02**：
    舊的第一條規則是 `(\d{2,3})\s*年`（只認民國年），
    `re.search` 會**往後挪一格**，從 `2021` 裡抓走 `021`
    ⇒ 民國 21 年 ⇒ 1932。⛔ 而 1932-07-02 是一個**看起來完全合理的日期**。

    ⭐ 這一族今天出現三種面貌，底層是同一件事：
        早上：斜線日期抽不出來 ⇒ 這道守門**靜靜放行**（該擋沒擋）
        現在：西元年月日被當成民國 ⇒ **不該擋卻擋了**，而且擋了 1,050 天的回補
        ⛔ 而真正的病是：**它自己編了一個日期出來，然後拿它去比。**

    ⇒ 改成「**先切出候選片段，再交給 `roc_iso` 判**」：
      `roc_iso` 民國／西元分得開（靠長度，⛔ 不靠數值），格式與反例都測過。
      ⛔ 這裡不再自己算年份——第四點五：同一件事只准有一份實作。
    """
    t = str(v).strip()
    # ⚠ 只有一條路：切出**第一個**日期形狀的片段，交給 `roc_iso` 判民國／西元。
    #   ⛔ 這裡原本還有一條「乾淨字串直接丟給 `roc_iso`」的捷徑——
    #     突變測試證明**拿掉它一條斷言都不會紅**（下面的切片本來就涵蓋了它）
    #     ⇒ 那是死路徑，留著只是多一條沒有人驗過的分支。
    #   ⭐ 「沒證明過會失敗的測試不算測試」的另一面：
    #     **沒證明過會被走到的分支，也不算實作。**
    for pat in (r"(?<!\d)(\d{2,4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)",
                r"(?<!\d)(\d{2,4}[/\-.]\d{1,2}[/\-.]\d{1,2})(?!\d)",
                r"(?<!\d)(\d{8})(?!\d)",
                r"(?<!\d)(\d{7})(?!\d)"):
        m = re.search(pat, t)
        if m:
            iso = _roc_iso(m.group(1))
            if iso:
                return iso.replace("-", "")
    return ""


def _list_said_day(rows):
    """list 形的回應（TPEx openapi）每列自述的日期 → 西元 YYYYMMDD；
    沒有日期欄回空字串（無從判斷就不擋），各列日期不一致就全部列出（一定不等於任何一天 ⇒ 擋）。"""
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        return ""
    k = next((k for k in ("Date", "日期", "資料日期") if k in rows[0]), None)
    if k is None:
        return ""
    got = {first_date_compact(r.get(k, "")) for r in rows if isinstance(r, dict)}
    got.discard("")
    return "/".join(sorted(got))


def _same_day(d, day):
    """回應自己宣告的日期，是不是我們要的那一天。→ (是否相符, 它說的日期)

    ★ 這是回補的最後一道防線。端點「不吃日期參數」或「查無就回最近一天」時，
      HTTP 200、stat=OK、欄位全對、每個數字都是真的——**只是屬於別的日子**。
      2026-09-03 就是這樣把 2026-09-02 的資料寫成 2015-01-01。
      沒有這個檢查，錯誤在檔案裡完全看不出來。
    """
    want = day.replace("-", "")
    if not isinstance(d, dict):
        return True, ""            # 無從判斷就不擋，交給呼叫端的其他檢查

    _norm = first_date_compact


    # ★★ 2026-09-04：**只看 `date` 會被參數回音打穿。**
    #   TWSE `TWT49U` 不吃 `date`（它要的是 startDate/endDate），
    #   但會把收到的 `date` **原樣放回 response**——於是 `date=20150123` 通過檢查，
    #   實際回的卻是 `strDate:20260907` 那天的四列。
    #   結果是 2026-09-07 的資料被寫進 2015 年的每一個日期檔，
    #   HTTP 200、stat=OK、欄位全對、數字全是真的，**只是屬於別的年代**。
    #   → 所以要**看它自己宣告服務了哪一天**（title／strDate／endDate），
    #     而不是只看它把我們的參數抄回來的那一欄。
    #     任何一個自述欄位與 want 矛盾，就判定不符。
    said, mism = [], []
    for k in ("strDate", "endDate", "title", "date", "Date"):
        v = d.get(k)
        if v in (None, ""):
            continue
        n = _norm(v)
        if not n:
            continue
        said.append(f"{k}={v}")
        if n != want:
            mism.append(f"{k}={v}")
    if mism:
        return False, "；".join(mism)
    if not said:
        return True, ""
    return True, "；".join(said)


def _rows_from_twse(d):
    """TWSE 的 tables 裡找出「有證券代號與收盤價」的那張表。

    不寫死表名——TWSE 的表標題含民國日期，每天都不一樣（2026-09-02 踩過）。
    改用**欄位名**辨識，那個才穩定。
    """
    for t in _twse_tables(d):
        fields = [str(x) for x in (t.get("fields") or [])]
        # 條件放寬到「有代號欄 ＋ 有收盤欄」：TPEx 用「代號」、TWSE 用「證券代號」
        if any("代號" in f for f in fields) and any("收盤" in f for f in fields):
            return t, fields
    return None, []


def _idx(fields, *kws):
    for i, f in enumerate(fields):
        if all(k in f for k in kws):
            return i
    return None


def _idx_any(fields, *options):
    """依序試多組關鍵字，回第一個命中的欄位位置。

    ★ 不可以寫成 `_idx(a) or _idx(b)`——**第一欄的索引是 0，在 Python 是 falsy**，
      證券代號正好就在第 0 欄，寫 `or` 會讓整張表解析出 0 列（2026-09-02 實測踩到）。
    """
    for kws in options:
        i = _idx(fields, *(kws if isinstance(kws, tuple) else (kws,)))
        if i is not None:
            return i
    return None


def parse_twse_daily(d, day, market="twse"):
    """→ (lines, note)。抓不到就回 ([], 原因)。"""
    t, fields = _rows_from_twse(d)
    if not t:
        return [], "找不到含『證券代號』與『收盤』欄位的表"
    i_code = _idx_any(fields, "證券代號", "股票代號", "代號")
    i_name = _idx_any(fields, "證券名稱", "股票名稱", "名稱")
    i_open, i_high = _idx_any(fields, "開盤"), _idx_any(fields, "最高")
    i_low, i_close = _idx_any(fields, "最低"), _idx_any(fields, "收盤")
    i_vol = _idx_any(fields, "成交股數")
    i_amt = _idx_any(fields, "成交金額")
    i_chg = _idx_any(fields, "漲跌價差")
    # 漲跌有兩種寫法：TWSE 拆成「方向欄（HTML 的 +/-）＋ 漲跌價差」；
    # TPEx 是單一「漲跌」欄、正負號直接寫在值裡。**兩種都要吃**
    #（2026-09-02：只修了 backfill.py 沒同步這裡，TPEx 的漲跌整欄變空）。
    i_sign = _idx_any(fields, ("漲跌", "+"), "漲跌(+/-)", "漲跌")
    i_shares = _idx_any(fields, "發行股數")
    i_txn = _idx_any(fields, "成交筆數")
    need = [i_code, i_open, i_high, i_low, i_close]
    if any(x is None for x in need):
        return [], f"欄位對不上：{fields}"
    raw = t.get("data") or []
    # ★ 休市時 TPEx 回的是「欄位齊全但沒有資料列」的空表，不是 stat=休市。
    #   要跟「有資料卻解析不出來」分開，否則休市會被記成端點故障。
    if not raw:
        return [], "no_rows:空表（休市或無成交）"
    out = []
    for r in raw:
        if not r or len(r) <= max(x for x in need if x is not None):
            continue
        code = str(r[i_code]).strip()
        if not code or not code[0].isdigit():
            continue
        o, h, l, c = (_num(r[i_open]), _num(r[i_high]),
                      _num(r[i_low]), _num(r[i_close]))
        # ⛔⛔ 2026-09-10：這裡原本是 `if not c: continue`，
        #   而 `backfill.py` 那一份**已經照使用者裁定的「甲」拿掉了**。
        #   ⇒ 只修一份的話：回補把十一年的漏列補回來，
        #     **而每日這一支從明天開始繼續製造新的洞**——
        #     補到哪一天為止會變成一條看不出來的分界線。
        #   ⚠ 這正是 `limit` 那個 bug 的病（同一段邏輯抄兩份、只修了天天跑的那份），
        #     這次方向相反：只修了回補那份。⇒ 兩份一起改，並且用 selftest 釘住。
        #   理由與代價全文寫在 `backfill.parse_twse` 同一段，⛔ 不在這裡再抄一次。
        no_close = not c
        basis = "無成交" if no_close else ""
        if i_chg is not None:
            sign = -1 if (i_sign is not None and "-" in str(r[i_sign])) else 1
            chg = _num(r[i_chg])
            chg = str(sign * float(chg)) if chg else ""
        elif i_sign is not None:
            # 正負號已在值裡，_num() 只清 "+"、保留 "-"——**不要再乘一次 -1**
            chg = _num(r[i_sign])
        else:
            chg = ""
        lim = one_price(o, h, l, c, chg)      # ⛔ 不是漲跌停，見該函式的說明
        out.append([f"{day}_{code}", day, code,
                    str(r[i_name]).strip() if i_name is not None else "",
                    market, o, h, l, c,
                    _num(r[i_vol]) if i_vol is not None else "",
                    _num(r[i_amt]) if i_amt is not None else "",
                    chg, lim,
                    _num(r[i_shares]) if i_shares is not None else "",
                    _num(r[i_txn]) if i_txn is not None else "",
                    basis,         # price_basis：有成交＝收盤價（留空）／無成交＝`無成交`
                    # ⛔ last_price 只有興櫃有意義：上市／上櫃的 close 就是最後撮合價，
                    #   在這裡填一份等於同一個數字存兩欄，⚠ 而兩欄以後會走岔。
                    ""])
    return out, f"欄位={fields}"


def parse_openapi_daily(rows, day, market):
    """TPEx openapi 是一個 list of dict，欄位名為英文或中文，兩種都試。

    ⭐ 2026-09-10 起這一支是**唯一一份**：`backfill.parse_openapi` 改成指到它。
      理由見 `backfill.py` 那兩行別名旁邊的說明（同一族的錯已經第四次）。
    """
    if not isinstance(rows, list):
        return [], "回傳不是 list"
    # ⛔ 空 list 與「不是 list」要**分開回**：呼叫端靠 `note.startswith("no_rows")`
    #   判「這一天休市」。混在一起的話，休市會被當成端點故障，
    #   於是換下一條候選端點、退避、重試——⚠ 而那三件事在假日**每天**都會發生。
    if not rows:
        return [], "no_rows:空 list（休市或無成交）"
    keys = list(rows[0].keys())

    def pick(*names):
        for n in names:
            for k in keys:
                if n.lower() == k.lower() or n in k:
                    return k
        return None

    k_code = pick("SecuritiesCompanyCode", "Code", "證券代號", "股票代號")
    k_name = pick("CompanyName", "Name", "證券名稱")
    # ★ 興櫃（tpex_esb_latest_statistics）沒有 Open/Close，只有 LatestPrice／Highest／
    #   Lowest／TransactionVolume（2026-09-02 實測，v7.0 因此解析出 0 列）。
    #   **開盤價刻意不映射**——興櫃的開盤是參考價，會落在當日高低之外，
    #   依專案規範本來就不可拿來畫K棒實體。
    # ★ 興櫃的價格基準（v7.8，2026-09-03）：改採 **Average（加權均價）**，
    #   不用 LatestPrice。理由見 UNIVERSE_HEADER 的註解——最後成交價可能由
    #   一筆 1 股的交易決定，而 esb 逐月檔存的也是均價，兩邊要對得起來。
    def exact(*names):
        """完全相等才算。**不可用 pick()**：pick 是「包含」比對，
        `pick("Average")` 會先撞上 `PreviousAveragePrice`（前一日均價），
        把昨天的價格當成今天的收盤——靜默、而且每一列都錯。"""
        for n in names:
            for k in keys:
                if str(k).strip() == n:
                    return k
        return None

    k_avg = exact("Average") if "PreviousAveragePrice" in keys else None
    k_close = k_avg or pick("Close", "LatestPrice", "收盤")
    k_open = pick("Open", "開盤")
    k_high = pick("High", "Highest", "最高")
    k_low = pick("Low", "Lowest", "最低")
    k_vol = pick("TradingShares", "TransactionVolume", "成交股數")
    k_amt = pick("TransactionAmount", "成交金額")
    k_chg = pick("Change", "漲跌")
    # 成交筆數：**不可用 pick("Transaction")**，會撞上 TransactionVolume（成交量）
    k_txn = exact("成交筆數", "NumberOfTransactions", "Transactions", "Transaction")
    # 興櫃沒有漲跌欄，但有前一日均價 → 自己算。**這是相減，不是估計**。
    k_prev = exact("PreviousAveragePrice") if k_avg else None
    # ⭐ 官方的「最後成交價」。⛔ 用 `exact()` 不用 `pick()`——`pick` 是包含比對，
    #   會撞上 `PreviousLatestPrice` 之類的鄰居，把昨天的價寫成今天的，
    #   ⚠ 而那種錯每一列都會發生、每一列看起來都正常。
    #   ⛔ 而且只在「close 存的是均價」時才有意義：上市／上櫃的 close 就是它。
    k_last = exact("LatestPrice") if k_avg else None
    if not (k_code and k_close):
        return [], f"欄位對不上：{keys}"
    out = []
    for r in rows:
        code = str(r.get(k_code, "")).strip()
        if not code or not code[0].isdigit():
            continue
        o, h, l, c = (_num(r.get(k_open)), _num(r.get(k_high)),
                      _num(r.get(k_low)), _num(r.get(k_close)))
        chg = _num(r.get(k_chg))
        vol = _num(r.get(k_vol))
        amt = _num(r.get(k_amt))
        # ⛔⛔ 2026-09-10：興櫃的無成交日**不是空字串，是 0**。
        #   K線線 09-09 稽核量到：4 個交易日內 34 檔／52 列的價格是 `0`。
        #   ⚠ 舊的 `if not c: continue` 擋不掉它——`_num()` 回的是**字串**，
        #     `"0.00"` 是 truthy ⇒ 那 52 列是帶著 `close=0` **寫進去的**，
        #     而下游讀到「均價 0」會算出 -100% 報酬且完全不報錯。
        #   ⚠ `data/universe/esb/`（逐月檔）那一份**早就用 `_isz()` 擋掉了**——
        #     又是同一段判斷抄兩份、只修了一份。⇒ 這裡改成同一套。
        #
        # ⭐ 回 K線線 13:00 的 Q2：「一列同時是興櫃又無成交，`price_basis` 裝得下嗎？」
        #   ⇒ **裝得下，因為那兩件事根本不在同一個問題上。**
        #     `price_basis` 回答的是「**`close` 這一格是怎麼來的**」；
        #     無成交 ⇒ 根本沒有 `close` ⇒ 答案就是「沒有」＝ `無成交`。
        #     「這一列是興櫃」由 `market` 欄回答，⛔ 一直都不該由 `price_basis` 回答。
        #   ⇒ 三個值互斥且窮盡：`無成交` ／ `均價`（含 `均價/額推算`） ／ 空（收盤價）。
        #   ⛔ 所以下游要挑興櫃列**必須看 `market`**，不可以看 `price_basis == '均價%'`
        #     ——那樣會漏掉興櫃的無成交日。這一條寫進 `docs/READ_CONTRACT.md`。
        if _isz(c):
            o = h = l = c = ""
            basis = "無成交"
            out.append([f"{day}_{code}", day, code,
                        str(r.get(k_name, "")).strip(), market,
                        o, h, l, c, vol, amt, "", "", "",
                        _num(r.get(k_txn)) if k_txn else "", basis,
                        # ⛔ 無成交日連最後成交價都不該有值——**照官方原文**，
                        #   而官方在那種列給的是 0 ⇒ 用 `_isz` 擋掉，留空。
                        "" if (k_last is None or _isz(_num(r.get(k_last))))
                        else _num(r.get(k_last))])
            continue
        basis = ""
        if k_avg:
            basis = "均價"
            if not chg and k_prev:
                prev = _num(r.get(k_prev))
                if prev and float(prev):
                    chg = f"{float(c) - float(prev):.2f}"
            if not amt and vol:
                # ★ 興櫃端點沒有成交金額（2026-09-03 實測欄位清單可證）。
                #   加權均價的定義就是 金額÷股數，所以 均價×股數 是**恆等式**，
                #   不是內插或估計——esb 逐月檔驗算過：1,650,513÷28,863＝57.1836
                #   對上均價 57.18，只差四捨五入。
                #   但它終究不是官方公告值，所以 price_basis 一定要標出來。
                amt = str(int(round(float(c) * float(vol))))
                basis = "均價/額推算"
        lim = one_price(o, h, l, c, chg)      # ⛔ 不是漲跌停，見該函式的說明
        out.append([f"{day}_{code}", day, code,
                    str(r.get(k_name, "")).strip(), market,
                    o, h, l, c, vol, amt, chg, lim, "",
                    _num(r.get(k_txn)) if k_txn else "", basis,
                    _num(r.get(k_last)) if k_last else ""])
    return out, f"欄位={keys}"


def fetch_universe(today):
    """全市場日K。回傳 (manifest 片段, 所有列)。任何一個市場失敗都不影響其他。"""
    ymd = today.replace("-", "")
    probe, all_lines, counts, errs = [], [], {}, {}
    probe.append(f"# 端點偵察 {now_tpe().isoformat(timespec='seconds')} 目標日 {today}")

    for market, urls in _candidates(ymd, today.replace("-", "/")).items():
        got = False
        for u in urls:
            raw, err = get(u, retries=2, timeout=40)
            if err:
                probe.append(f"{market} FAIL {u}\n    {err}")
                continue
            probe.append(f"{market} OK   {u}\n    bytes={len(raw)}")
            try:
                d = json.loads(raw.decode("utf-8"))
            except Exception as e:  # noqa: BLE001
                probe.append(f"    JSON 解析失敗 {type(e).__name__}")
                continue
            if isinstance(d, list) and not d:
                probe.append("    no_rows:空 list（休市或無成交）")
                errs[market] = "休市或無成交"
                got = True
                break
            if isinstance(d, list):
                # ⛔⛔ 2026-09-26 補上：**list 這條路也要回應自述日期**（第九道原本只守 dict 那條）。
                #   `tpex_esb_latest_statistics`（興櫃）沒有 date 參數、永遠回最近一個交易日；
                #   2026-09-25 中秋休市，上市／上櫃都正確回「休市」，
                #   ⚠ 而興櫃回的是 09-24 的 361 列（每列 `Date=1150924`）⇒ 被寫成 2026-09-25 的日檔
                #   ⇒ 平白多出一個【只有興櫃在交易】的假交易日。
                said = _list_said_day(d)
                if said and said != ymd:
                    probe.append(f"    ✗ 回應說它是 {said}，不是 {today} ⇒ 不採用（休市日端點回最近一個交易日）")
                    errs[market] = f"回應是 {said}，不是 {today}（不採用）"
                    continue
                lines, note = parse_openapi_daily(d, today, market)
            else:
                stat = d.get("stat")
                if stat and str(stat).strip().lower() not in ("ok", "success"):
                    probe.append(f"    stat={stat}（休市或查無）")
                    errs[market] = f"stat={stat}"
                    got = True          # 明確的「今天沒有」，不要再試下一條
                    break
                # ⛔⛔ 2026-09-10 補上的第九道：**回應要自己講出它是哪一天。**
                #   `backfill.fetch_day_market` 早就有這一道，**每日這一支沒有**
                #   ——同一族的第九份，而且這一份的後果最直接：
                #
                #   ⚠ `today` 是 `latest_trading_day_guess()` **猜**出來的
                #     （只跳過週六日，⛔ 不知道國定假日與颱風停市）。
                #   ⚠ 而候選清單的最後一條 `STOCK_DAY_ALL` **根本沒有 date 參數**
                #     ⇒ 前兩條被限流時就會落到它，而它**永遠回最近一個交易日**。
                #   ⇒ 兩件事湊在一起：把上一個交易日的行情，寫進「今天」的日檔。
                #     ⛔ HTTP 200、stat=OK、欄位全對、每個數字都是真的
                #        ——**只是屬於別的一天**。回補那邊已經踩過同一個坑
                #        （把 2026-09-02 的 980 檔寫成 2015-01-01）。
                #   ⇒ 不符就**換下一條候選，絕不採用**。
                same, said = _same_day(d, today)
                if not same:
                    probe.append(f"    ✗ 回應說它是 {said}，不是 {today} ⇒ 不採用")
                    continue
                lines, note = parse_twse_daily(d, today, market)
                if not lines and str(note).startswith("no_rows"):
                    probe.append(f"    {note}")
                    errs[market] = "休市或無成交"
                    got = True
                    break
            probe.append(f"    {note}")
            probe.append(f"    解析出 {len(lines)} 列")
            if lines:
                all_lines.extend(lines)
                counts[market] = len(lines)
                errs.pop(market, None)      # 前一條候選「日期不符」的紀錄，後一條成功就作廢
                got = True
                break
        if not got and market not in errs:
            errs[market] = "所有候選端點都失敗"

    # ⭐ 上市的發行股數要另外補一發（`MI_INDEX` 沒有那一欄，見 `twse_shares` 的說明）。
    #   ⛔ 補不到不擋當天的資料，但 note 一定要印出來——
    #     否則「補不到」會被讀成「本來就沒有上市股」。
    _n_sh, _note_sh = fill_twse_shares(all_lines, today)
    probe.append(f"  發行股數（上市，MI_QFIIS）：{_note_sh}")
    print(f"[fetch] 上市發行股數：{_note_sh}")

    # ★ 權證不寫進資料庫：不是股票，而且 2026-09-02 實測佔了上櫃回傳的 70%（4,844/5,709）。
    #   **排除幾檔要回報**，不要靜靜地丟掉。
    kept, dropped = [], 0
    for r in all_lines:
        if _kind(r[2], r[3]) == "warrant":
            dropped += 1
            continue
        kept.append(r)
    counts["warrants_excluded"] = dropped
    counts["total"] = len(kept)
    # 依類型細分，讓「到底幾檔股票」有明確答案
    bykind = {}
    for r in kept:
        k = _kind(r[2], r[3])
        bykind[k] = bykind.get(k, 0) + 1
    counts["by_kind"] = bykind
    _probe_write(probe)
    return {"counts": counts, "errors": errs or None}, kept


# ★ 2026-09-04：coverage 依「寫入者」拆檔（見 backfill.py 同一處註解）。
#   每日與回補原本寫同一份、又都是整份重寫，git 撞在一起就是內容衝突，
#   結果整趟回補 push 不上去、資料全丟。**兩邊各寫各的，audit 讀取時再合併。**
COVERAGE = os.path.join(UNI_DIR, "_coverage_daily.csv")
COV_HEADER = ["date", "twse", "tpex", "emerging", "total", "note"]


def both_markets_down(errs):
    """上市、上櫃的候選端點全部失敗（⛔ 不是休市）。"""
    return all((errs or {}).get(m) == "所有候選端點都失敗" for m in ("twse", "tpex"))


def append_coverage(day, counts, errs):
    """每天各市場抓到幾列，**永久留存**。格式與 backfill.py 的 _coverage.csv 相同。

    ★ 為什麼非有不可：`_manifest.json` 每天被覆蓋，只留最後一次。
      假設某天上櫃端點掛掉，當天的 daily 檔就只有上市——
      **半年後回測讀到那一天，會以為上櫃股全部沒有交易**，
      而不是「這天沒抓到」。那會讓任何「全市場排序」的策略靜默失真，
      且完全查不出來。這一列就是事後唯一能分辨這兩件事的證據。
    """
    os.makedirs(UNI_DIR, exist_ok=True)
    old = {}
    if os.path.exists(COVERAGE):
        with open(COVERAGE, encoding="utf-8") as f:
            for i, ln in enumerate(f):
                q = ln.rstrip("\n").split(",")
                if i and q and q[0][:1].isdigit():
                    old[q[0]] = q
    note = ";".join(f"{k}={v}" for k, v in (errs or {}).items()) or "ok"
    new = [int(counts.get(k, 0) or 0) for k in ("twse", "tpex", "emerging")]
    # ⭐ 2026-12-26：同一天重抓時某市場掛掉（列數掉到前一趟的一半以下）⇒ 留前一趟的列數並註明，
    #   ⛔ 不可以蓋成 0（11-26、11-30、12-09 就是這樣被蓋掉，而那天的日檔其實是好的）。
    kept = []
    for i, k in enumerate(("twse", "tpex", "emerging")):
        try:
            prev = int(old[day][i + 1])
        except (KeyError, IndexError, ValueError):
            prev = 0
        if new[i] < prev * 0.5:
            kept.append(f"{k} 這一趟只有 {new[i]}，沿用前一趟 {prev}")
            new[i] = prev
    total = sum(new) if kept else int(counts.get("total", 0) or 0)
    if kept:
        note = note + ";" + ";".join(kept)
    old[day] = [day] + [str(x) for x in new] + [str(total), note.replace(",", "，")]
    with open(COVERAGE, "w", encoding="utf-8") as f:
        f.write(",".join(COV_HEADER) + "\n")
        for k in sorted(old):
            f.write(",".join(old[k]) + "\n")
    return len(old)


def assert_row_width(header, rows, where):
    """⛔ 列的長度必須等於表頭。不等就**大聲失敗**，⚠ 不寫半個檔。

    ## ⛔⛔ 2026-09-10 的實例：少一格 ⇒ 後面每一欄整片左移，而且不報錯

    `otc_adj.RD_HEADER` 加了 `official_factor`（第 8 欄），
    而 FinMind 那條路的列是**照位置**堆的 8 個值 ⇒ 表頭 9 欄、列 8 格：

        date,stock_id,pre_close,ref_price,reason,open_base,ex_ref_price,official_factor,source
        2026-09-09,6461,16.65,26.92,彌補虧損,26.9,0.0,finmind          ← 少一格

    ⇒ `"finmind"` 落到 `official_factor`、`source` 變成**空的**。
    ⚠ 而 `data/adj/6461.csv` 照樣長出來、數字全對——
    只有 K線線裁定的「還原用官方換股比例」對那一檔**靜靜沒有生效**，
    ⭐ 而 `source` 空掉更遠：「FinMind 不可以蓋掉官方」那條靠的就是它。

    ⚠ 同一族第三次（`adjust.py` 的 `r[6]`、`selftest_reduce.py` 的 `body[0][2]`）
    ——⛔ 每一次都是「新欄插進中間、取值寫死位置」。
    ⇒ ⭐ **一份**實作，寫檔的每一支都在寫之前叫它（CLAUDE.md 第四點五）。
    """
    for r in rows:
        if len(r) != len(header):
            raise ValueError(
                f"⛔ {where}：有一列 {len(r)} 格、表頭 {len(header)} 欄"
                f"（⚠ 欄位會整片錯位，而且不會報錯）：{list(r)[:12]}")
    return len(rows)


def write_universe_day(day, lines):
    """寫一天的日檔。⛔ **只覆蓋這一趟真的抓了的那些市場。**

    ⛔⛔ 2026-09-10：這一支原本是「**整份覆蓋**」，而 `backfill.write_day`
      早就改成「保留沒抓的市場」了——**同一族的第五份拷貝，而且這一份在每日那條路上。**

      ⚠ 回補那邊的代價已經量過：`--markets twse,tpex --force` 重抓 2026-09-08，
        那一天的 **363 列興櫃整批消失**，而且看起來完全正常
        （檔案在、列數還有兩千多、二市的數字都對）。
      ⇒ 每日這一支會在**同一天跑第二次而某個市場失敗**時複製同一個災情：
        第一趟寫好三個市場，第二趟興櫃失敗 ⇒ 興櫃那些列被無聲刪掉。
        ⚠ 而 daily.yml 本來就會在同一天多次執行。

    ⛔ 另外一件原本只有回補那份有的：**濾掉權證**。
      上櫃的 openapi 一天回 5,709 列、其中 **4,844 是權證**；
      候選端點只要退到那一條，權證就會整批寫進日檔。
      ⚠ `merge_stocks_meta` 會把權證清出 `stocks.csv`，
        **但清不掉已經寫進日檔的那幾千列**——兩邊看起來都正常。

    ⇒ 現在只有這一份實作，`backfill.write_day` 是它的別名。
      `selftest_parse_daily.py` ⑥ 逐項驗它的行為。
    """
    kept = [r for r in lines if _kind(r[2]) != "warrant"]
    if not kept:
        return 0
    ddir = os.path.join(UNI_DIR, "daily")
    os.makedirs(ddir, exist_ok=True)
    path = os.path.join(ddir, f"{day}.csv")
    mine = {str(r[4]) for r in kept}      # 這一趟寫的市場（HEADER 第 5 欄是 market）
    keep_old = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("market") or "") not in mine:
                    keep_old.append([r.get(h, "") for h in UNIVERSE_HEADER])
    if keep_old:
        print(f"[fetch] {day}：保留其他市場的 {len(keep_old)} 列"
              f"（這一趟只寫 {sorted(mine)}）")
    rows = kept + keep_old
    assert_row_width(UNIVERSE_HEADER, rows, f"universe/daily/{day}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(",".join(UNIVERSE_HEADER) + "\n")
        for r in sorted(rows, key=lambda r: str(r[2])):
            f.write(",".join(str(x).replace(",", "") for x in r) + "\n")
    return len(kept)


def change_blank(day, market):
    """→ (該市場有收盤的列數, 其中漲跌欄空白的列數)。讀已寫出的日檔；檔不在回 (0, 0)。"""
    p = os.path.join(UNI_DIR, "daily", f"{day}.csv")
    if not day or not os.path.exists(p):
        return 0, 0
    n = b = 0
    with open(p, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("market") == market and (r.get("close") or "").strip():
                n += 1
                b += not (r.get("change") or "").strip()
    return n, b


def purge_phantom_days(lookback=20):
    """刪掉「休市日被寫成只有興櫃在交易」的假日檔（2026-09-25 中秋那一份就是）。→ 刪掉的日期清單

    ⛔ 條件三道都要成立才刪（寧可漏刪，不可誤刪真的交易日）：
      ① 那一天的日檔【只有】興櫃列（上市、上櫃 0 列）
      ② 覆蓋率帳上那天上市、上櫃都是 0
      ③ 那一天的興櫃列，扣掉 key／date 之後，與前一個日檔的興櫃列【逐列逐欄相同】
         （真的交易日不可能 361 檔的高低均價量全部跟前一天一樣）
    刪掉後覆蓋率帳那一列改成興櫃 0、合計 0，並在 note 註明。
    """
    ddir = os.path.join(UNI_DIR, "daily")
    if not os.path.isdir(ddir):
        return []
    days = sorted(f[:-4] for f in os.listdir(ddir) if f.endswith(".csv") and f[:1].isdigit())
    cov = {}
    if os.path.exists(COVERAGE):
        with open(COVERAGE, encoding="utf-8") as f:
            for i, ln in enumerate(f):
                q = ln.rstrip("\n").split(",")
                if i and q and q[0][:1].isdigit():
                    cov[q[0]] = q

    def em_rows(day):
        with open(os.path.join(ddir, f"{day}.csv"), encoding="utf-8") as f:
            rs = list(csv.DictReader(f))
        mk = {r.get("market") for r in rs}
        body = sorted(tuple(r.get(h, "") for h in UNIVERSE_HEADER if h not in ("key", "date"))
                      for r in rs if r.get("market") == "emerging")
        return mk, body

    gone = []
    i0 = max(1, len(days) - lookback)
    prev = days[i0 - 1] if days else None       # ⚠ 前一個【還在的】日檔；刪掉的那天不能當下一天的比較對象
    for d in days[i0:]:
        c = cov.get(d)
        if not c or c[1] != "0" or c[2] != "0":
            prev = d
            continue
        mk, body = em_rows(d)
        if mk != {"emerging"} or not body or body != em_rows(prev)[1]:
            prev = d
            continue
        os.remove(os.path.join(ddir, f"{d}.csv"))
        c[3], c[4] = "0", "0"
        c[5] = (c[5] + ";" if c[5] and c[5] != "ok" else "") + f"emerging=休市日端點回{prev}的列（已刪）"
        gone.append(f"{d}（與 {prev} 相同 {len(body)} 列）")
    if gone:
        with open(COVERAGE, "w", encoding="utf-8") as f:
            f.write(",".join(COV_HEADER) + "\n")
            for k in sorted(cov):
                f.write(",".join(cov[k]) + "\n")
    return gone


def merge_stocks_meta(day, lines):
    """代號↔名稱↔市場別，並記 first_seen／last_seen。

    ★ first/last_seen 是回測的必需品：回測到 2018 年時，universe 必須是
      **當時真的存在的那些股票**，不是今天還活著的這批（生存者偏差的另一半）。
    """
    path = os.path.join(META_DIR, "stocks.csv")
    header, old = _read_csv(path)
    if header is not None and header != STOCKS_HEADER:
        raise ValueError(f"{path} 欄位不符：{header}")
    merged = dict(old)
    added = 0
    for r in lines:
        code, name, market = r[2], r[3], r[4]
        if code in merged:
            row = merged[code]
            row[1] = name or row[1]
            row[2] = market or row[2]
            row[3] = _kind(code, name)
            row[5] = day                      # last_seen
        else:
            merged[code] = [code, name, market, _kind(code, name), day, day]
            added += 1
    # ★ 自我修復：每次都重算 kind，並把權證清掉。
    #   「只進不出」是對的（避免生存者偏差），但它同時讓**錯誤也永久留下**——
    #   v7.0 那次把 4,844 檔權證寫進 stocks.csv，靠只進不出永遠清不掉（2026-09-02 實測）。
    #   所以規則要精確化：**股票只進不出，分類錯誤要能修正。**
    purged = 0
    for code in list(merged):
        row = merged[code]
        row[3] = _kind(code, row[1])          # 重算分類，修正舊資料
        if row[3] == "warrant":
            del merged[code]
            purged += 1

    os.makedirs(META_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(",".join(STOCKS_HEADER) + "\n")
        for k in sorted(merged):
            f.write(",".join(str(x) for x in merged[k]) + "\n")
    return len(merged), added, purged


def fetch_market(today):
    """大盤：指數、成交統計、全市場三大法人。

    T86 經 WebFetch 會被靜默截斷（實測），從這裡抓則是完整的原始回應。
    """
    ymd = today.replace("-", "")
    out = {"fetched_at": now_tpe().isoformat(timespec="seconds"), "errors": {}}

    targets = {
        # 發行量加權股價指數（收盤指數與漲跌）
        "index": f"{TWSE}/afterTrading/MI_INDEX?date={ymd}&type=IND&response=json",
        # 成交金額、漲跌家數等大盤統計
        "summary": f"{TWSE}/afterTrading/MI_INDEX?date={ymd}&type=MS&response=json",
        # 全市場三大法人買賣超
        "t86": f"{TWSE}/fund/T86?date={ymd}&selectType=ALL&response=json",
        # 三大法人買賣金額總表
        "bfi82u": f"{TWSE}/fund/BFI82U?dayDate={ymd}&type=day&response=json",
    }
    for key, url in targets.items():
        d, err = get_json(url)
        if err:
            out["errors"][key] = err
            continue
        stat = (d or {}).get("stat")
        if stat and str(stat).strip().lower() not in ("ok", "success"):
            # TWSE 對休市日／查無資料會回一段中文，照抄不改寫
            out["errors"][key] = f"stat={stat}"
            continue
        out[key] = {"source": url, "data": d}
    return out


def latest_trading_day_guess(now):
    """只用來決定要跟 TWSE 要哪一天，**不是**報告基準日的判定。

    真正的基準日以抓回來的資料為準（見 manifest 的 data_max）。
    """
    d = now
    if d.hour < 15:          # 當日收盤資料尚未齊全，往前一天
        d -= timedelta(days=1)
    while d.weekday() >= 5:  # 週六日往前推
        d -= timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    now = now_tpe()
    today = latest_trading_day_guess(now)
    print(f"[tw-stock-data] 台北時間 {now:%Y-%m-%d %H:%M}，目標交易日 {today}")

    manifest = {
        "generated_at": now.isoformat(timespec="seconds"),
        "target_trading_day": today,
        "stocks": {},
        "market": {},
        "note": ("date_max 才是真正的資料基準日；target_trading_day 只是查詢用的猜測值。"
                 "下游一律讀 data/latest 底下的 CSV，不要讀 JSON——"
                 "JSON 檔太大，經 WebFetch 會被截斷並被憑空補齊。"
                 "可讀的檔：<代號>_price／_inst／_per／_revenue／_margin／_capital，"
                 "以及 market_index／market_breadth／market_amount。"),
        "version": "v8.0 2026-09-04",   # ★ 改程式就要改這一行，否則從 manifest 看不出跑的是哪一版
    }

    all_dates = set()
    for code in STOCKS:
        data = fetch_stock(code, today)
        path = os.path.join(OUT_DIR, f"{code}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

        # ── 併進歷史（append-only），再切出 latest 的小視窗 ──
        st = {"price": None, "inst": None, "dividend_rows": None}
        unknown = []
        if data["price"]:
            hp = os.path.join(HIST_DIR, f"{code}_price.csv")
            total, added, changed = merge_history(
                hp, PRICE_HEADER, price_lines(data["price"]["data"]),
                f"{code}_price")
            write_window(hp, os.path.join(OUT_DIR, f"{code}_price.csv"))
            st["price"] = {"total": total, "added": added,
                           "changed": len(changed) or None}
            all_dates.update(r[0] for r in price_lines(data["price"]["data"]))
        if data["institutional"]:
            lines, unknown = inst_lines(data["institutional"]["data"])
            hi_ = os.path.join(HIST_DIR, f"{code}_inst.csv")
            total, added, changed = merge_history(
                hi_, INST_HEADER, lines, f"{code}_inst")
            write_window(hi_, os.path.join(OUT_DIR, f"{code}_inst.csv"))
            st["inst"] = {"total": total, "added": added,
                          "changed": len(changed) or None}
        if data.get("dividend"):
            dl = [[str(r.get("date", "")), json.dumps(r, ensure_ascii=False)]
                  for r in data["dividend"]["data"]]
            # 除權息一天可能有多筆，先原樣留著，欄位定案前不強行正規化
            os.makedirs(DIV_DIR, exist_ok=True)
            with open(os.path.join(DIV_DIR, f"{code}.json"), "w",
                      encoding="utf-8") as f:
                json.dump(data["dividend"]["data"], f, ensure_ascii=False)
            st["dividend_rows"] = len(dl)

        # ── v6：四個新 dataset 各自併進歷史 ──
        extra_stat, fs_types, cap_type = {}, None, None
        for kind, blk in (data.get("extra") or {}).items():
            try:
                if kind in ("fs", "bs"):
                    # fs（損益表）只留 type 清單供查；**股本在 bs（資產負債表）**
                    os.makedirs(META_DIR, exist_ok=True)
                    if kind == "fs":
                        _, fs_types, _ = fs_capital_lines(blk["data"])
                        with open(os.path.join(META_DIR, f"{code}_fs_types.txt"),
                                  "w", encoding="utf-8") as f:
                            f.write("\n".join(fs_types) + "\n")
                        # ★ 主鍵是 date+type（一天有多個科目），所以第一欄放合成鍵，
                        #   否則 merge_history 只看第一欄會把同一天的科目互相覆蓋。
                        lines = []
                        for r in sorted(blk["data"],
                                        key=lambda r: (str(r.get("date", "")),
                                                       str(r.get("type", "")))):
                            t, dt, v = (str(r.get("type", "")), str(r.get("date", "")),
                                        _num(r.get("value")))
                            if t in _FS_KEEP and dt and v:
                                lines.append([f"{dt}_{t}", dt, t, v])
                        if not lines:
                            continue
                        header, tag = FS_HEADER, f"{code}_fs"
                        hpath = os.path.join(HIST_DIR, f"{code}_fs.csv")
                        total, added, changed = merge_history(hpath, header, lines, tag)
                        write_window(hpath, os.path.join(OUT_DIR, f"{code}_fs.csv"))
                        extra_stat["fs"] = {"total": total, "added": added,
                                            "changed": len(changed) or None,
                                            "date_max": lines[-1][1]}
                        continue
                    lines, bs_types, cands = fs_capital_lines(blk["data"])
                    with open(os.path.join(META_DIR, f"{code}_bs_types.txt"),
                              "w", encoding="utf-8") as f:
                        f.write("\n".join(bs_types) + "\n")
                    if cands:
                        with open(os.path.join(
                                META_DIR, f"{code}_capital_candidates.txt"),
                                "w", encoding="utf-8") as f:
                            f.write("type\tdate\tvalue\n" + "\n".join(cands) + "\n")
                    header, tag = CAPITAL_HEADER, f"{code}_capital"
                    hpath = os.path.join(HIST_DIR, f"{code}_capital.csv")
                    if not lines:
                        manifest.setdefault("capital_not_found", []).append(code)
                        continue
                    cap_type = lines[0][1]
                else:
                    lines = extra_lines(kind, blk["data"])
                    header = {"per": PER_HEADER, "revenue": REVENUE_HEADER,
                              "margin": MARGIN_HEADER}[kind]
                    tag = f"{code}_{kind}"
                    hpath = os.path.join(HIST_DIR, f"{code}_{kind}.csv")
                if not lines:
                    continue
                total, added, changed = merge_history(hpath, header, lines, tag)
                write_window(hpath, os.path.join(
                    OUT_DIR, os.path.basename(hpath)))
                extra_stat[kind] = {"total": total, "added": added,
                                    "changed": len(changed) or None,
                                    "date_max": lines[-1][0]}
            except Exception as ex:  # noqa: BLE001 — 新項目不可以拖垮既有的
                data["errors"][kind] = f"寫檔失敗 {type(ex).__name__}: {ex}"

        manifest["stocks"][code] = {
            "extra": extra_stat or None,
            "fs_types_seen": (len(fs_types) if fs_types else None),
            "capital_source": cap_type,
            "price_date_max": (data["price"] or {}).get("date_max"),
            "inst_date_max": (data["institutional"] or {}).get("date_max"),
            "history": st,
            "inst_unknown_names": unknown or None,
            "errors": data["errors"] or None,
        }
        print(f"  {code}: price={manifest['stocks'][code]['price_date_max']} "
              f"inst={manifest['stocks'][code]['inst_date_max']} "
              f"hist={st} err={data['errors'] or '-'}")

    manifest["calendar_days"] = write_calendar(all_dates)

    # ── v7：全市場層（一天一檔）。失敗不影響核心檔 ──
    try:
        uni, uni_lines = fetch_universe(today)
        uni["rows_written"] = write_universe_day(today, uni_lines)
        uni["coverage_days"] = append_coverage(today, uni["counts"], uni.get("errors"))
        uni["phantom_days_removed"] = purge_phantom_days() or None
        total, added, purged = merge_stocks_meta(today, uni_lines)
        uni["stocks_meta"] = {"total": total, "added_today": added,
                              "purged_warrants": purged or None}
        manifest["universe"] = uni
        c = uni["counts"]
        print(f"  universe: 上市 {c.get('twse', 0)}｜上櫃 {c.get('tpex', 0)}｜"
              f"興櫃 {c.get('emerging', 0)}｜合計 {c.get('total', 0)}｜"
              f"stocks.csv 累計 {total}（今日新增 {added}）")
        if uni.get("errors"):
            print(f"  universe 失敗的市場：{uni['errors']}")
    except Exception as ex:  # noqa: BLE001 — 新層不可以拖垮既有的
        manifest["universe"] = {"fatal": f"{type(ex).__name__}: {ex}"}
        print(f"  universe FATAL: {type(ex).__name__}: {ex}")

    market = fetch_market(today)
    with open(os.path.join(OUT_DIR, "market.json"), "w", encoding="utf-8") as f:
        json.dump(market, f, ensure_ascii=False, separators=(",", ":"))
    manifest["market"] = {
        "ok": [k for k in ("index", "summary", "t86", "bfi82u") if k in market],
        "errors": market["errors"] or None,
    }
    # ── v6：大盤也抽成一天一列的小 CSV（market.json 含全市場 T86，太大） ──
    _dump_tables(market, os.path.join(OUT_DIR, "market_tables_raw.txt"))
    try:
        mlines, merrs = market_lines(market, today)
        hdrs = {"index": MKT_INDEX_HEADER, "breadth": MKT_BREADTH_HEADER,
                "amount": MKT_AMOUNT_HEADER, "inst": MKT_INST_HEADER}
        mstat = {}
        for kind, line in mlines.items():
            hpath = os.path.join(HIST_DIR, f"market_{kind}.csv")
            total, added, changed = merge_history(
                hpath, hdrs[kind], [line], f"market_{kind}")
            if kind == "index":
                # ⛔ 不可放進 mstat：main() 會把 mstat 每一格當 dict 讀（11-15 放 int ⇒ AttributeError）
                fixed = _fix_index_sign(hpath)
                if fixed:
                    manifest["market"]["index_sign_fixed"] = fixed
            write_window(hpath, os.path.join(OUT_DIR, f"market_{kind}.csv"))
            mstat[kind] = {"total": total, "added": added,
                           "changed": len(changed) or None}
        manifest["market"]["csv"] = mstat or None
        manifest["market"]["parse_errors"] = merrs or None
    except Exception as ex:  # noqa: BLE001
        manifest["market"]["parse_errors"] = {
            "fatal": f"{type(ex).__name__}: {ex}"}
    print(f"  market csv: {manifest['market'].get('csv')} "
          f"parse_err={manifest['market'].get('parse_errors') or '-'}")
    print(f"  market: ok={manifest['market']['ok']} err={market['errors'] or '-'}")

    # ★ 統計歷史被改寫的列數。**價格與籌碼都要算**——原本只算 price，
    #   籌碼被改寫時警示不會亮（2026-08-31 實測：7879 有 13 列籌碼被改寫，
    #   history_rows_changed 卻是 null）。
    # ★★ 而且這一段**必須在寫出 _manifest.json 之前**跑完。
    #   先寫檔再算，log 裡的 ⚠ 會亮，但下游讀到的檔案裡沒有這個欄位——
    #   **警示看得到卻傳不下去，等於沒有警示。**
    # ★ v6：新增的四項也要算進來。**統計要涵蓋所有會變動的資料種類**——
    #   漏算哪一種，那一種被改寫時就不會亮燈（8/31 就是漏算籌碼才被抓到）。
    changed_total = 0
    for c in STOCKS:
        h = manifest["stocks"][c].get("history") or {}
        for kind in ("price", "inst"):
            changed_total += ((h.get(kind) or {}).get("changed") or 0)
        x = manifest["stocks"][c].get("extra") or {}
        for kind in x:
            changed_total += ((x.get(kind) or {}).get("changed") or 0)
    for kind in (manifest.get("market", {}).get("csv") or {}):
        changed_total += ((manifest["market"]["csv"][kind] or {}).get("changed") or 0)
    manifest["history_rows_changed"] = changed_total or None
    if changed_total:
        print(f"[tw-stock-data] ⚠ 有 {changed_total} 列歷史資料被改寫（價格＋籌碼合計），"
              f"詳見 data/_changes.log")

    with open(os.path.join(OUT_DIR, "_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # 全軍覆沒才視為執行失敗；個別失敗照實記錄在 manifest 裡，不讓整批停擺
    got = [c for c in STOCKS if manifest["stocks"][c]["price_date_max"]]
    if not got:
        # 全軍覆沒時把第一檔的完整錯誤再印一次，log 最下面就看得到，不必往上捲
        first_err = manifest["stocks"][STOCKS[0]]["errors"]
        print("[tw-stock-data] 所有個股都沒抓到，視為失敗", file=sys.stderr)
        print(f"[tw-stock-data] 第一檔的錯誤：{first_err}", file=sys.stderr)
        return 1
    print(f"[tw-stock-data] 完成：{len(got)}/{len(STOCKS)} 檔有日K")

    # ★ 寫進 data/meta/_last_run.md 的「fetch」區塊。
    #   ⚠ 這裡只放**不會在休市日誤殺**的檢查：台股有連假，而排程是週一到週五跑。
    #     休市日 universe 本來就 0 列，所以每一條都先問「今天有沒有收到東西」，
    #     有才驗內容。**寧可少驗一天，也不要天天紅**——
    #     天天紅的紅字沒有人會看（防護誤殺跟防護失效一樣糟）。
    uni = manifest.get("universe") or {}
    cnt = uni.get("counts") or {}
    rl = runlog.Run("fetch")
    rl.info("目標交易日", str(manifest.get("target_trading_day") or "—"))
    rl.info("核心個股", f"{len(got)}/{len(STOCKS)} 檔有日K")
    rl.info("全市場家數", f"上市 {cnt.get('twse', 0)}｜上櫃 {cnt.get('tpex', 0)}｜"
                          f"興櫃 {cnt.get('emerging', 0)}｜合計 {cnt.get('total', 0)}")
    rl.info("大盤表", "、".join(manifest.get("market", {}).get("ok") or []) or "—")
    if changed_total:
        rl.note(f"⚠ 有 {changed_total} 列歷史資料被改寫，見 data/_changes.log")
    rl.check("universe 這一層沒有 fatal", "fatal" not in uni,
             uni.get("fatal") or "沒有")
    if uni.get("phantom_days_removed"):
        rl.note("⭐ 刪掉休市日被寫成『只有興櫃』的假日檔：" + "、".join(uni["phantom_days_removed"]))
    # ⚠ 2026-09-26：原本看 total（含興櫃）——而興櫃端點休市日照樣回前一天的列
    #   ⇒ 中秋休市那天 total=361 ⇒ 這道檢查誤判「上市上櫃整個沒收到」而亮紅。
    #   ⇒ 「那天有沒有開市」只看上市＋上櫃（兩市同曆，seq120）。
    _tot = cnt.get("twse", 0) + cnt.get("tpex", 0)
    if _tot:
        # 有收到東西才驗「兩個市場都在」。少收一整個市場跟休市長得一模一樣，
        # 差別只在「另一個市場有沒有資料」——這才是能分辨兩者的直接證據。
        _miss = [m for m in ("twse", "tpex") if not cnt.get(m)]
        rl.check("有資料的日子上市與上櫃都收到了", not _miss,
                 ("整個市場沒收到：" + "、".join(_miss)) if _miss
                 else f"上市 {cnt['twse']}／上櫃 {cnt['tpex']}")
        rl.check("universe 當天有寫出列", bool(uni.get("rows_written")),
                 f"{uni.get('rows_written')} 列")
        # ⛔ 2026-09-26 的洞沒有任何一道檢查抓到：TPEx 舊格式「- 0.35」被 _num 清空 ⇒ 下跌日漲跌整片空白
        #   （2015-01～2017-04 約 47%，做 G1 才意外發現）。正常水準 0.2～0.6% ⇒ 門檻 5%
        _n, _b = change_blank(str(manifest.get("target_trading_day") or ""), "tpex")
        if _n >= 100:
            rl.check("上櫃有收盤的列漲跌欄空白 < 5%（⛔ 超過＝解析吃掉了負號之類的整片缺值）",
                     _b / _n < 0.05, f"{_b}／{_n}（{_b / _n:.2%}）")
    else:
        rl.note("這一天 universe 0 列（休市，或整層失敗——看上面的 fatal 那條）")
        # ⭐ 2026-12-25：兩市都是「連不上」不是休市（休市時端點有回應，會寫「休市或無成交」）
        _ue = uni.get("errors") or {}
        rl.check("上市與上櫃不是兩邊都連不上", not both_markets_down(_ue), str(_ue)[:200])
    rl.check("核心個股不是全軍覆沒", bool(got), f"{len(got)}/{len(STOCKS)}")
    return rl.finish()


if __name__ == "__main__":
    sys.exit(main())
