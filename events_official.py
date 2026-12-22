# -*- coding: utf-8 -*-
"""公司事件的官方明細（回測線 1129-2017：S69 營收申報時點、S71 現金／股票股利分項、S86 融券最後回補日）

    python3 events_official.py --what shorthalt,revfiled,dividend          # 每日：只更新最近的部分
    python3 events_official.py --what revfiled --start 2013-01             # 回補
    python3 events_official.py --what probe                                # 只印證交所三支的原始形狀，不寫檔

  shorthalt ⇒ data/meta/short_halt/{twse,tpex}.csv   停券起日（＝最後回補日）、迄日、原因
      TWSE rwd/zh/marginTrading/BFI84U2｜TPEx www/zh-tw/margin/term
"""
import argparse, json, sys, time, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
TW = "https://www.twse.com.tw/rwd/zh/"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        return r.read().decode("utf-8-sig", "replace")


def probe(sleep):
    for u in (TW + "dayTrading/TWTB4U?date=20261221&selectType=All&response=json",
              TW + "dayTrading/TWTB4U?date=20150105&selectType=All&response=json",
              TW + "dayTrading/TWTB4U?date=20140102&selectType=All&response=json",
              TW + "afterTrading/TWTB4U?date=20261221&selectType=All&response=json",
              "https://www.twse.com.tw/exchangeReport/TWTB4U?response=json&date=20261221&selectType=All",
              TW + "marginTrading/BFI84U2?startDate=20250101&endDate=20250630&response=json",
              TW + "marginTrading/BFI84U2?startDate=20101108&endDate=20261231&response=json",
              TW + "exRight/TWT49UDetail?STK_NO=1229&T1=20250724&response=json",
              TW + "exRight/TWT49UDetail?STK_NO=2311&T1=20160801&response=json",
              TW + "exRight/TWT49U?startDate=20250724&endDate=20250724&response=json"):
        try:
            s = get(u)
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
    ap.add_argument("--what", default="probe")
    ap.add_argument("--sleep", type=float, default=4)
    a = ap.parse_args()
    if a.what == "probe":
        return probe(a.sleep)
    print("還沒做：", a.what, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
