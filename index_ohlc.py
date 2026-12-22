# -*- coding: utf-8 -*-
"""大盤【開高低收】日線（情報 1222-0302：看板的加權指數圖改 K 棒）

    python3 index_ohlc.py                          # 每日：兩個指數各重抓上個月與本月（4 發）
    python3 index_ohlc.py --only twse --start 1999-01   # 回補
    python3 index_ohlc.py --only tpex --start 2007-04 --dry

  twse ⇒ data/history/market_index_ohlc.csv｜TWSE `rwd/zh/TAIEX/MI_5MINS_HIST?date=YYYYMM01`（一發一個月）
  tpex ⇒ data/history/otc_index_ohlc.csv  ｜TPEx `www/zh-tw/indexInfo/inx?date=YYYY/MM/01`（一發一個月）
欄：date, open, high, low, close（指數點數，去千分位）。⛔ 另開檔，不改 market_index.csv／otc_index.csv 的欄（讀者多）。
⭐ 回補可續跑：較早的月份（上個月之前）已經齊的就不再問（要重抓加 --force）；某個月三次都失敗 ⇒ 跳過、其他月照寫、結束碼 1，再派一次補洞。
  （2026-12-22 第一次回補：櫃買 2018-12 連三次 HTTP 525 ⇒ 前面 140 個月全白抓）
⛔ 合併寫入：既有列只會被同日新值取代，⛔ 不刪列。
⛔ 驗收：抓到的月份，交易日要與同一市場的收盤檔（market_index／otc_index）相同 ⇒ 不同就結束碼 1、不寫檔。
  收盤不同、或高低不包住開收 ⇒ 只印出來（官方原值照存，⛔ 不自己改）。
"""
import argparse, csv, datetime, io, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
H = os.path.join(ROOT, "data", "history")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
HEADER = ["date", "open", "high", "low", "close"]
SRC = {
    "twse": dict(out="market_index_ohlc.csv", px="market_index.csv", first="1999-01",
                 url="https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?date={y}{m}01&response=json",
                 fields=["日期", "開盤指數", "最高指數", "最低指數", "收盤指數"]),
    "tpex": dict(out="otc_index_ohlc.csv", px="otc_index.csv", first="2007-04",
                 url="https://www.tpex.org.tw/www/zh-tw/indexInfo/inx?date={y}/{m}/01&response=json",
                 fields=["日期", "開市", "最高", "最低", "收市"]),
}


def months(s, e):
    y, m = map(int, s.split("-"))
    ey, em = map(int, e.split("-"))
    while (y, m) <= (ey, em):
        yield "%04d-%02d" % (y, m)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def parse(src, d, ym):
    """官方回應 ⇒ [(date, o, h, l, c)]；查無資料 ⇒ []；欄名、月份不對 ⇒ 丟例外（⛔ 不猜欄位順序）。"""
    stat = str(d.get("stat"))
    if stat.lower() != "ok":
        if "沒有符合" in stat or "查無" in stat:
            return []
        raise RuntimeError(stat)
    if str(d.get("date", ""))[:6] != ym.replace("-", ""):        # 參數回音防線
        raise RuntimeError(f"回應月份 {d.get('date')} ≠ 要的 {ym}")
    t = d["tables"][0] if src == "tpex" else d
    if not t.get("data"):
        return []
    f = [str(x).strip() for x in t["fields"]]
    if f[:5] != SRC[src]["fields"]:
        raise RuntimeError(f"欄名變了：{f}")
    out = []
    for r in t["data"]:
        y, m, dd = r[0].strip().split("/")
        y = int(y) + (1911 if int(y) < 1911 else 0)              # 證交所民國、櫃買西元
        v = [x.replace(",", "").strip() for x in r[1:5]]
        [float(x) for x in v]                                    # 不是數字就丟出來
        day = "%04d-%02d-%02d" % (y, int(m), int(dd))
        if day[:7] != ym:
            raise RuntimeError(f"{day} 不在 {ym}")
        out.append((day, *v))
    return out


def fetch_month(src, ym, sleep):
    for i in range(3):
        try:
            time.sleep(sleep)
            u = SRC[src]["url"].format(y=ym[:4], m=ym[5:])
            raw = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
            return parse(src, json.loads(raw.decode("utf-8")), ym)
        except Exception as ex:  # noqa: BLE001
            print(f"  {src} {ym} 重試 {i}：{ex}", flush=True)
            time.sleep(20)
    raise RuntimeError(f"{src} {ym} 三次都失敗")


def check(rows, px, ym):
    """→ (交易日差, 收盤不同, 高低不包住開收)；收盤檔可能還沒到最近幾天 ⇒ 只比到它的最後一天。"""
    last = max(px, default="")
    want = {d for d in px if d[:7] == ym}
    got = {r[0] for r in rows if r[0] <= last}
    diff = sorted(want ^ got) if want else []
    cl = [(r[0], r[4], px[r[0]]) for r in rows if r[0] in px and abs(float(r[4]) - float(px[r[0]])) > 0.0051]
    odd = [r for r in rows if not float(r[3]) <= min(float(r[1]), float(r[4])) <= max(float(r[1]), float(r[4])) <= float(r[2])]
    return diff, cl, odd


def read(path):
    if not os.path.exists(path):
        return []
    with io.open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def prev_month(today):
    return (today.replace(day=1) - datetime.timedelta(days=1)).strftime("%Y-%m")


def tpe_today():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date()


def run(src, start, end, sleep, dry, force=False):
    s = SRC[src]
    out = os.path.join(H, s["out"])
    px = {r["date"]: r["close"] for r in read(os.path.join(H, s["px"])) if r["close"]}
    new = {r["date"]: tuple(r[k] for k in HEADER) for r in read(out)}
    n0, bad, cl, odd, chg, n = len(new), [], [], [], [], 0
    miss, skip, recent = [], 0, prev_month(tpe_today())
    for ym in months(max(start, s["first"]), end):
        want = {d for d in px if d[:7] == ym}
        if not force and ym < recent and want and want <= set(new):
            skip += 1
            continue
        try:
            rows = fetch_month(src, ym, sleep)
        except Exception as ex:  # noqa: BLE001
            print(f"  ⛔ {ex}", flush=True)
            miss.append(ym)
            continue
        n += 1
        a, b, c = check(rows, px, ym)
        if a:
            bad.append((ym, a[:5]))
        cl += b
        odd += c
        for r in rows:
            if r[0] in new and new[r[0]] != r:
                chg.append((new[r[0]], r))
            new[r[0]] = r
    print(f"[{src}] 抓 {n} 個月、已齊略過 {skip}、沒抓到 {len(miss)} {miss[:12]}；{n0} ⇒ {len(new)} 列；值有變 {len(chg)} {chg[:3]}｜"
          f"收盤與 {s['px']} 不同 {len(cl)} {cl[:5]}｜高低不包住開收 {len(odd)} {odd[:5]}", flush=True)
    if bad:
        print(f"⛔ [{src}] 交易日與 {s['px']} 不同，不寫檔：{len(bad)} 個月 {bad[:10]}")
        return 1
    if dry or not new:
        print(f"[{src}] 不寫檔（dry={dry}、{len(new)} 列）")
        return 0 if dry else 1
    os.makedirs(H, exist_ok=True)
    with io.open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(new[d] for d in sorted(new))
    print(f"⭐ 寫入 {s['out']}：{min(new)}～{max(new)}，{len(new)} 列")
    return 1 if miss else 0


def main():
    today = tpe_today()
    prev = prev_month(today)
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=sorted(SRC))
    ap.add_argument("--start", default=prev)
    ap.add_argument("--end", default=today.strftime("%Y-%m"))
    ap.add_argument("--sleep", type=float, default=4)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--force", action="store_true", help="較早的月份已齊也重抓")
    a = ap.parse_args()
    rc = 0
    for src in ([a.only] if a.only else ["twse", "tpex"]):
        try:
            rc |= run(src, a.start, a.end, a.sleep, a.dry, a.force)
        except Exception as ex:  # noqa: BLE001  ⛔ 一邊掛掉不賠掉另一邊
            print(f"⛔ [{src}] {ex}")
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
