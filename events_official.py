# -*- coding: utf-8 -*-
"""公司事件的官方明細（回測線 1129-2017：S69 營收申報時點、S71 現金／股票股利分項、S86 融券最後回補日）

    python3 events_official.py --what shorthalt,revfiled,dividend          # 每日：只更新最近的部分
    python3 events_official.py --what revfiled --start 2013-01             # 回補（可續跑：舊月已有檔就不問，要重抓加 --force）
    python3 events_official.py --what probe                                # 只印證交所三支的原始形狀，不寫檔

  shorthalt ⇒ data/meta/short_halt/{twse,tpex}.csv      停券起日（＝最後回補日）、迄日、原因
      TWSE rwd/zh/marginTrading/BFI84U2｜TPEx www/zh-tw/margin/term（一發一年）
  revfiled  ⇒ data/meta/revenue_filed/<申報年月>.csv     月營收逐家申報日期＋時間（到秒）
      MOPS 公告快易查 ezsearch_query，PRO_ITEM=F22（月營業收入）｜每發上限 1,000 列、超過會安靜截斷 ⇒ 撞頂就切半｜2012 以前官方查無
      ⛔ 查不到已下市公司（2311、2325、5305、3697 實測 0 列）⇒ 有存活者偏差
      ⛔ 公司更正申報後，官方只留【最後一次】的時間（9 月期在 11 月更正的 19 家，10 月那筆全都不見）
        ⇒ 回補的歷史＝最後一次申報；2026-12-22 起每天收、只增不刪 ⇒ 第一次也留得住（同家同期取最早那列）
  dividend  ⇒ data/meta/dividend_split/mops_<公告年>.csv  MOPS 除權息公告彙總 t108sb27：盈餘／公積、現金／股票分開，附公告日期時間
              ⛔ 同樣沒有已下市公司
           ⇒ data/meta/dividend_split/tpex.csv           TPEx exDailyQ 的「現金股利」「每仟股無償配股」（含已下市，2008 起）
  divdetail ⇒ data/meta/dividend_split/twse.csv          上市除權息逐筆的現金／無償配股（含已下市）
              「權」「權息」：TWSE 除權息明細 TWT49UDetail，一筆一發（src=TWT49UDetail）
              「息」：現金就是 data/{early,universe}/exright 的 value，直接帶過來，不另外問（src=TWT49U）

⛔ 官方原值照存，不換算、不補值；空白＝官方沒填。⛔ 只增不刪：官方後來拿掉的列（公司下市）照留。
⛔ 欄名與寫死的不同 ⇒ 丟例外、那一段不寫檔（不猜欄位順序）。
"""
import argparse, csv, datetime, glob, html, io, json, os, re, sys, time, urllib.parse, urllib.request

import backfill as B

ROOT = os.path.dirname(os.path.abspath(__file__))
META = os.path.join(ROOT, "data", "meta")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
TW = "https://www.twse.com.tw/rwd/zh/"
TP = "https://www.tpex.org.tw/www/zh-tw/"
MO = "https://mopsov.twse.com.tw/mops/web/"
CAP = 1000


def get(url, form=None, sleep=4.0):
    """→ 文字。連線層失敗重試三次；第三次還不行就丟例外。"""
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=90) as r:
                s = r.read().decode("utf-8-sig", "replace")
            time.sleep(sleep)
            return s
        except OSError:
            if k == 2:
                raise
            time.sleep(sleep * (k + 2))


def iso(s):
    """民國 `115/12/21`、`1151221`、`115年12月21日` 或西元 `2026/12/21` ⇒ 2026-12-21；空白回空字串；認不出來丟例外。"""
    s = str(s).strip()
    if not s:
        return ""
    m = re.fullmatch(r"(\d{2,4})[/年.-](\d{1,2})[/月.-](\d{1,2})日?", s) or re.fullmatch(r"(\d{3})(\d{2})(\d{2})", s)
    if not m:
        raise ValueError(f"日期認不出來：{s!r}")
    y = int(m.group(1))
    return "%04d-%02d-%02d" % (y + 1911 if y < 1911 else y, int(m.group(2)), int(m.group(3)))


def num(s):
    return str(s).replace(",", "").strip()


def read(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return [tuple(r) for r in csv.reader(f)][1:]


def write(path, header, rows):
    for r in rows:
        if len(r) != len(header):
            raise RuntimeError(f"欄數不對：{r}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(header)
    w.writerows(sorted(set(rows)))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(b.getvalue())


def table(d, want):
    """官方回應 ⇒ 含 want 全部欄名的那張表（fields, data）；查無資料 ⇒ (want, [])；其餘 stat 丟例外。"""
    stat = str(d.get("stat"))
    if stat.lower() != "ok":
        if "沒有符合" in stat or "查無" in stat:
            return want, []
        raise RuntimeError(stat)
    for t in (d.get("tables") or [d]):
        f = [str(x).strip() for x in (t.get("fields") or [])]
        if all(w in f for w in want):
            x = t.get("data") or []
            n = str(t.get("totalCount", d.get("total", ""))).strip()
            if n.isdigit() and int(n) != len(x):
                raise RuntimeError(f"官方說 {n} 列、只收到 {len(x)} 列")
            return f, x
    if not any(t.get("data") for t in (d.get("tables") or [d])):
        return want, []
    raise RuntimeError(f"找不到欄 {want}：{[t.get('fields') for t in (d.get('tables') or [d])]}")


# ── 停券（融券最後回補日） ────────────────────────────────────
SH_HEAD = ["stock_id", "name", "last_cover_date", "end_date", "reason"]
SH = {"twse": dict(url=TW + "marginTrading/BFI84U2?startDate={a}&endDate={b}&response=json", sep="", first=2010,
                   want=["股票代號", "股票名稱", "停券起日(最後回補日)", "停券迄日", "原因"]),
      "tpex": dict(url=TP + "margin/term?startDate={a}&endDate={b}&id=&response=json", sep="/", first=2011,
                   want=["證券代號", "證券名稱", "停券起日(最後回補日)", "停券迄日", "原因"])}


def parse_shorthalt(m, d):
    f, data = table(d, SH[m]["want"])
    ix = [f.index(w) for w in SH[m]["want"]]
    return [(r[ix[0]].strip(), r[ix[1]].strip(), iso(r[ix[2]]), iso(r[ix[3]]), r[ix[4]].strip()) for r in data]


def shorthalt(a, today):
    rc = 0
    for m, c in SH.items():
        path = os.path.join(META, "short_halt", m + ".csv")
        old = read(path)
        rows, y0 = list(old), (int(a.start[:4]) if a.start else today.year - 1)
        for y in range(max(y0, c["first"]), today.year + 2):
            lo, hi = f"{y}-01-01", f"{y}-12-31"
            if m == "twse":                                            # 下限 2010-11-08；迄日大於今天會被拒 ⇒ 沒有未來檔期（未來的看 BFI84U）
                lo, hi = max(lo, "2010-11-08"), min(hi, today.isoformat())
            if lo > hi:
                continue
            u = c["url"].format(a=lo.replace("-", c["sep"]), b=hi.replace("-", c["sep"]))
            try:
                got = parse_shorthalt(m, json.loads(get(u, sleep=a.sleep)))
            except (OSError, ValueError, RuntimeError) as ex:
                print(f"[停券] ✗ {m} {y}：{ex}", file=sys.stderr); rc = 1; continue
            hit = {r[0] for r in got}                                 # 改期：這家公司那一年的舊檔期整組換新
            rows = [r for r in rows if not (r[0] in hit and r[2][:4] == str(y))] + got
            print(f"[停券] {m} {y}：{len(got)} 列")
        if set(rows) != set(old):
            write(path, SH_HEAD, rows)
        print(f"[停券] {m}：{len(old)} ⇒ {len(set(rows))} 列")
    return rc


# ── 月營收申報時點 ──────────────────────────────────────────
RF_HEAD = ["filed_date", "filed_time", "stock_id", "name", "market", "period"]
MK = {"sii": "twse", "otc": "tpex"}


def parse_revfiled(m, d, lo, hi):
    if d.get("status") != "success":
        msg = "；".join(map(str, d.get("message") or []))
        if "查無" in msg:
            return []
        raise RuntimeError(msg or "沒有 status")
    out = []
    for r in d.get("data") or []:
        p = re.fullmatch(r"(\d{2,3})年(\d{1,2})月營業收入", r["SUBJECT"].strip())
        if r["AN_CODE"] != "F22" or not p:
            raise RuntimeError(f"不是月營收的列：{r['AN_CODE']} {r['SUBJECT']!r}")
        day = iso(r["CDATE"])
        if not lo <= day <= hi:
            raise RuntimeError(f"申報日 {day} 不在要的 {lo}～{hi}")
        out.append((day, r["CTIME"].strip(), r["COMPANY_ID"].strip(), r["COMPANY_NAME"].strip(), MK[m],
                    "%04d-%02d" % (int(p.group(1)) + 1911, int(p.group(2)))))
    return out


def ez(m, lo, hi, sleep):
    """→ 這段申報日的全部列；撞到 1,000 列就對半切，單日還撞頂就丟例外。"""
    a, b = datetime.date.fromisoformat(lo), datetime.date.fromisoformat(hi)
    d = json.loads(get(MO + "ezsearch_query", dict(step="00", RADIO_CM="1", TYPEK=m, CO_MARKET="", CO_ID="", PRO_ITEM="F22", SUBJECT="",
                                                  SDATE=lo.replace("-", ""), EDATE=hi.replace("-", ""), lang="TW", AN=""), sleep))
    if len(d.get("data") or []) < CAP:
        return parse_revfiled(m, d, lo, hi)
    if a == b:
        raise RuntimeError(f"{m} {lo} 單日就滿 {CAP} 列")
    c = a + (b - a) // 2
    return ez(m, lo, c.isoformat(), sleep) + ez(m, (c + datetime.timedelta(days=1)).isoformat(), hi, sleep)


def months(s, e):
    y, m = map(int, s.split("-")[:2])
    while (y, m) <= (e.year, e.month):
        yield "%04d-%02d" % (y, m)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def revfiled(a, today):
    rc, prev = 0, today.replace(day=1) - datetime.timedelta(days=1)
    for ym in months(max(a.start or prev.isoformat()[:7], "2013-01"), today):
        path = os.path.join(META, "revenue_filed", ym + ".csv")
        if os.path.exists(path) and ym < prev.isoformat()[:7] and not a.force:
            continue
        y, m = map(int, ym.split("-"))
        last = (datetime.date(y + m // 12, m % 12 + 1, 1) - datetime.timedelta(days=1)).isoformat()
        try:
            got = [r for k in MK for lo, hi in ((ym + "-01", ym + "-09"), (ym + "-10", last)) for r in ez(k, lo, hi, a.sleep)]
        except (OSError, ValueError, KeyError, RuntimeError) as ex:
            print(f"[營收申報] ✗ {ym}：{ex}", file=sys.stderr); rc = 1; continue
        old = read(path)
        if set(old) | set(got) != set(old):
            write(path, RF_HEAD, old + got)
        print(f"[營收申報] {ym}：{len(old)} ⇒ {len(set(old) | set(got))} 列、{len({r[2] for r in got})} 家", flush=True)
    return rc


# ── 股利分項 ────────────────────────────────────────────────
DV_HEAD = ["stock_id", "name", "market", "div_period", "record_date", "stock_earnings", "stock_reserve", "ex_right_date",
           "cash_earnings", "cash_reserve", "cash_preferred", "ex_div_date", "pay_date",
           "cap_increase_shares", "cap_increase_ratio", "cap_increase_price", "ann_date", "ann_time", "par"]
_S, _C = ["盈餘轉增資配股(元/股)", "法定盈餘公積、資本公積轉增資配股(元/股)"], ["盈餘分配之股東現金股利(元/股)", "法定盈餘公積、資本公積發放之現金(元/股)"]
_X = ["現金增資總股數(股)", "現金增資認股比率(%)", "現金增資認購價(元/股)"]
# 欄數 ⇒ (那一代的子欄名（去掉分組列）, DV_HEAD[4:] 各欄在 td 的位置；None＝那一代沒有這一欄)
DV_LAY = {23: (_S + ["配股總股數(股)", "配股總金額(元)", "配股總股數佔盈餘配股總股數之比例(%)", "員工紅利配股率"] + _C, "董監酬勞(元)",
               [3, 4, 5, 6, 11, 12, None, 13, 14, 16, 17, 18, 20, 21, 22]),
          18: (_S + ["除權交易日"] + _C + ["特別股配發現金股利(元/股)", "除息交易日", "現金股利發放日"], None,
               [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]),
          19: (_S + ["除權交易日"] + _C + ["特別股配發現金股利(元/股)", "除息交易日", "現金股利發放日"], "參加分派總股數",
               [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18])}
DATES = {"record_date", "ex_right_date", "ex_div_date", "pay_date", "ann_date"}


def parse_mops_div(m, s, y):
    txt = lambda x: re.sub(r"\s+", " ", html.unescape(B.visible_text(x, ""))).strip()
    td, th = [], []
    for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", s):
        c = [txt(x) for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)]
        h = [txt(x) for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", r)]
        if len(c) > 10:
            td.append(c)
        elif len(h) > 3 and h not in th:
            th.append(h)
    if not td:
        if "查無" in s:
            return []
        raise RuntimeError("沒有資料列，也沒說查無")
    n = {len(c) for c in td}
    if len(n) != 1 or not n <= set(DV_LAY):
        raise RuntimeError(f"欄數不認得：{n}")
    sub, extra, ix = DV_LAY[n.pop()]
    want = _X + ([extra] if extra else []) + ["公告日期", "公告時間", "普通股每股面額"]
    if not any(h[-len(want):] == want for h in th) or not any(h == sub for h in th):
        raise RuntimeError(f"欄名變了：{th}")
    out = []
    for c in td:
        v = [("" if i is None else c[i]) for i in ix]
        v = [iso(x) if k in DATES else (x if k in ("ann_time", "par") else num(x)) for k, x in zip(DV_HEAD[4:], v)]
        if v[DV_HEAD.index("ann_date") - 4][:4] != str(y):
            raise RuntimeError(f"公告年不是 {y}：{c}")
        out.append((c[0], c[1], MK[m], c[2], *v))
    return out


def merge_by_stock(old, new, key):
    """官方這次有回的公司 ⇒ 用新的；這次沒回的公司（多半是下市了）⇒ 舊列照留。"""
    k = {key(r) for r in new}
    return [r for r in old if key(r) not in k] + new


TX_HEAD = ["date", "stock_id", "name", "kind", "cash_div", "free_shares_per_1000", "right_value", "div_value",
           "cap_increase_shares", "cap_increase_price"]
TX_WANT = ["除權息日期", "代號", "名稱", "權/息", "現金股利", "每仟股無償配股", "權值", "息值", "現金增資股數", "現金增資認購價"]


def parse_tpex_div(d, y):
    f, data = table(d, TX_WANT)
    ix = [f.index(w) for w in TX_WANT]
    out = [(iso(r[ix[0]]), r[ix[1]].strip(), r[ix[2]].strip(), r[ix[3]].strip(), *(num(r[i]) for i in ix[4:])) for r in data]
    if any(r[0][:4] != str(y) for r in out):
        raise RuntimeError(f"除權息日不在 {y}")
    return out


def dividend(a, today):
    rc = 0
    # ⭐ 2026-12-26（審查）：只問今年 ⇒ 12 月底才公布或更正的，跨年後就再也不會問 ⇒ 1、2 月連去年一起問
    y0 = int(a.start[:4]) if a.start else today.year - (today.month <= 2)
    for y in range(y0, today.year + 1):
        path = os.path.join(META, "dividend_split", f"mops_{y}.csv")
        try:
            got = [r for m in MK for r in parse_mops_div(m, get(MO + "ajax_t108sb27", dict(
                encodeURIComponent=1, step=1, firstin=1, off=1, TYPEK=m, year=y - 1911, month="", b_date="", e_date="", type=""), a.sleep), y)]
        except (OSError, ValueError, RuntimeError) as ex:
            print(f"[股利] ✗ MOPS {y}：{ex}", file=sys.stderr); rc = 1; got = []
        old = read(path)
        rows = merge_by_stock(old, got, lambda r: r[0])
        if set(rows) != set(old):
            write(path, DV_HEAD, rows)
        print(f"[股利] MOPS {y}：{len(old)} ⇒ {len(set(rows))} 列（這次 {len(got)}）", flush=True)
    path = os.path.join(META, "dividend_split", "tpex.csv")
    old = read(path)
    rows = list(old)
    for y in range(max(2008, y0), today.year + 1):
        try:
            got = parse_tpex_div(json.loads(get(TP + "bulletin/exDailyQ", dict(startDate=f"{y}/01/01", endDate=f"{y}/12/31", response="json"), a.sleep)), y)
        except (OSError, ValueError, RuntimeError) as ex:
            print(f"[股利] ✗ 櫃買 {y}：{ex}", file=sys.stderr); rc = 1; continue
        rows = merge_by_stock(rows, got, lambda r: r[:2])
        print(f"[股利] 櫃買 {y}：{len(got)} 列", flush=True)
    if set(rows) != set(old):
        write(path, TX_HEAD, rows)
    print(f"[股利] 櫃買：{len(old)} ⇒ {len(set(rows))} 列")
    return rc


TD_HEAD = ["date", "stock_id", "name", "kind", "cash_div", "free_shares_per_1000", "cap_increase_shares", "cap_increase_price",
           "cap_increase_per_1000", "value", "src"]
TD_WANT = {"cash": "(每股配發現金股利)除息", "free": "A. 按普通股股東持股比例每千股無償配股", "shares": "C. (有償) 現金增資",
           "price": "每股認購金額", "per": "按股東持股比例每千股認購"}
# 特別股（2002A…）是另一種版面：沒有現增總股數那一欄，配股／認股都是「按特別股股東持股比例」
TD_PREF = {"cash": TD_WANT["cash"], "free": "F. 按特別股股東持股比例每千股無償配股", "shares": None,
           "price": "每股認購金額", "per": "G. 按特別股股東持股比例每千股有償認股"}


def unit(s):
    """`1.3 元／股`、`50 股` ⇒ 數字；空白照空白；其他寫法丟例外。"""
    s = str(s).strip()
    m = re.fullmatch(r"(-?[\d,]*\.?\d+)\s*(元／股|元/股|股|元)?", s)
    if s and not m:
        raise ValueError(f"數字認不出來：{s!r}")
    return num(m.group(1)) if s else ""


def parse_detail(d, sid):
    """→ (名稱, 現金, 每千股無償配股, 現增股數, 認購價, 每千股認購)；官方說無資料、或換股權利證書 ⇒ None。"""
    if "無相關" in str(d.get("stat")):
        return None
    if "債券換股權利證書增資除權" in [str(x).strip() for x in d.get("fields") or []]:
        return None  # 換股權利證書（2352Y、3037W、2418U）：只有「每千股補發／現金持股」，沒有股利欄
    w = TD_PREF if TD_PREF["free"] in [str(x).strip() for x in d.get("fields") or []] else TD_WANT
    f, data = table(d, ["股票代號"] + [x for x in w.values() if x])
    if len(data) != 1 or data[0][f.index("股票代號")].strip() != sid:
        raise RuntimeError(f"不是 {sid} 的明細：{data[:1]}")
    return (data[0][f.index("股票名稱")].strip(), *(unit(data[0][f.index(x)]) if x else "" for x in w.values()))


def exright_events():
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "*", "exright", "[12]*.csv"))):
        with open(p, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                yield r["date"], r["stock_id"], r["kind"], r["value"]


def divdetail(a, today):
    path, rc = os.path.join(META, "dividend_split", "twse.csv"), 0
    rows = read(path)
    n0, have = len(rows), {r[:2] for r in rows}
    lo = a.start or (today - datetime.timedelta(days=60)).isoformat()
    ev = {(d, s): (k, v) for d, s, k, v in exright_events() if (d, s) not in have and d <= today.isoformat()}
    rows += [(d, s, "", k, v, "", "", "", "", v, "TWT49U") for (d, s), (k, v) in ev.items() if "權" not in k]  # ⚠ kind 一律用包含比對（全庫規矩）
    ask = sorted(x for x, (k, _) in ev.items() if "權" in k and x[0] >= lo)
    print(f"[除權明細] 已有 {n0} 列；「息」直接帶 {len(rows) - n0} 列；要問 {len(ask)} 筆", flush=True)
    bad, none = 0, []
    for i, (d, s) in enumerate(ask, 1):
        k, v = ev[(d, s)]
        try:
            x = parse_detail(json.loads(get(TW + f"exRight/TWT49UDetail?STK_NO={s}&T1={d.replace('-', '')}&response=json", sleep=a.sleep)), s)
        except (OSError, ValueError, RuntimeError) as ex:
            print(f"[除權明細] ✗ {d} {s}：{ex}", file=sys.stderr)
            rc, bad = 1, bad + 1
            if bad >= 10:
                print("[除權明細] 失敗 10 筆，收手（下次接著問）", file=sys.stderr)
                break
            continue
        if x is None:
            none.append(f"{d} {s}")
            continue
        rows.append((d, s, x[0], k, *x[1:], v, "TWT49UDetail"))
        if i % 100 == 0:
            write(path, TD_HEAD, rows)
            print(f"[除權明細] {i}/{len(ask)}", flush=True)
    if len(rows) != n0:
        write(path, TD_HEAD, rows)
    print(f"[除權明細] {n0} ⇒ {len(rows)} 列；失敗 {bad}；官方說無明細 {len(none)} {none[:10]}")
    return rc


def probe(sleep):
    # 2026-12-22：BFI84U2 自稱下限 2010-11-08，而整年問 2010～2014 全是 0 列、2015 從 03-12 才有 ⇒ 看原始回應
    q = TW + "marginTrading/BFI84U2?startDate={}&endDate={}&response=json"
    for u in (q.format("20101101", "20101130"), q.format("20101108", "20101231"), q.format("20120401", "20120430"),
              q.format("20140401", "20140430"), q.format("20140101", "20141231"), q.format("20150101", "20150331"),
              TW + "marginTrading/BFI84U2?startDate=20140401&endDate=20140430&stockNo=2330&response=json"):
        try:
            s = get(u, sleep=0)
        except Exception as ex:  # noqa: BLE001
            print("✗", u, repr(ex)[:200]); time.sleep(sleep); continue
        print("═", u, len(s))
        try:
            d = json.loads(s)
        except ValueError:
            print("  非 JSON：", s[:200].replace("\n", " ")); time.sleep(sleep); continue
        print("  鍵", {k: (v if not isinstance(v, (list, dict)) else f"{type(v).__name__}{len(v)}") for k, v in d.items()})
        for t in (d.get("tables") or [d]):
            x = t.get("data") or []
            print("  表", t.get("title"), "n=", len(x), "fields=", t.get("fields"))
            print("    首", x[:2], "末", x[-1:])
            if t.get("notes"):
                print("    notes", t["notes"])
        time.sleep(sleep)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", default="shorthalt,revfiled,dividend,divdetail")
    ap.add_argument("--start", default="", help="YYYY-MM；空＝只更新最近")
    ap.add_argument("--sleep", type=float, default=4)
    ap.add_argument("--force", action="store_true", help="revfiled：舊月已有檔也重抓")
    a = ap.parse_args()
    if a.what == "probe":
        return probe(a.sleep)
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()
    rc = 0
    for w in a.what.split(","):
        rc |= RUN[w.strip()](a, today)
    return rc


RUN = {"shorthalt": shorthalt, "revfiled": revfiled, "dividend": dividend, "divdetail": divdetail}

if __name__ == "__main__":
    sys.exit(main())
