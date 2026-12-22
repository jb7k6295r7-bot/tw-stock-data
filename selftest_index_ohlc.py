# -*- coding: utf-8 -*-
"""index_ohlc.py 的自測。不連網、不碰真的 data/。"""
import os, sys, tempfile
import index_ohlc as X

BAD = []


def ck(name, ok):
    print(("✅ " if ok else "❌ ") + name)
    if not ok:
        BAD.append(name)


def raises(f, *a):
    try:
        f(*a)
    except Exception:  # noqa: BLE001
        return True
    return False


TW = {"stat": "OK", "date": "20261201", "fields": ["日期", "開盤指數", "最高指數", "最低指數", "收盤指數"],
      "data": [["115/12/18", "39,030.44", "39,409.04", "38,131.29", "38,437.38"], ["115/12/21", "38,879.71", "39,621.20", "38,759.42", "39,520.69"]]}
TP = {"stat": "ok", "date": "20261201", "tables": [{"fields": ["日期", "開市", "最高", "最低", "收市", "漲/跌"],
      "data": [["2026/12/01", "305.59", "321.41", "305.59", "317.46", "14.37"]]}]}
R = X.parse("twse", TW, "2026-12")
ck("證交所：民國年、去千分位", R[1] == ("2026-12-21", "38879.71", "39621.20", "38759.42", "39520.69"))
ck("櫃買：西元年、不收漲跌欄", X.parse("tpex", TP, "2026-12") == [("2026-12-01", "305.59", "321.41", "305.59", "317.46")])
ck("回應月份不是要的 ⇒ 丟", raises(X.parse, "twse", TW, "2026-11"))
ck("欄名順序變了 ⇒ 丟", raises(X.parse, "twse", dict(TW, fields=["日期", "最高指數", "開盤指數", "最低指數", "收盤指數"]), "2026-12"))
ck("查無資料 ⇒ 空", X.parse("twse", {"stat": "很抱歉，沒有符合條件的資料!"}, "2026-12") == [])
ck("其他 stat ⇒ 丟", raises(X.parse, "twse", {"stat": "系統忙碌"}, "2026-12"))
ck("跨年月份", list(X.months("2025-12", "2026-01")) == ["2025-12", "2026-01"])
PX = {"2026-12-18": "38437.38", "2026-12-21": "39520.69"}
ck("完全相符 ⇒ 三項都空", X.check(R, PX, "2026-12") == ([], [], []))
ck("少一天抓得到", X.check(R[:1], PX, "2026-12")[0] == ["2026-12-21"])
ck("收盤檔還沒到最新日 ⇒ 不算差", X.check(R, {"2026-12-18": "38437.38"}, "2026-12")[0] == [])
ck("收盤不同抓得到", len(X.check(R, dict(PX, **{"2026-12-21": "39520.00"}), "2026-12")[1]) == 1)
ck("最高低於收盤抓得到", len(X.check([("2026-12-18", "10", "11", "9", "12")], {}, "2026-12")[2]) == 1)
with tempfile.TemporaryDirectory() as d:
    X.H = d
    open(os.path.join(d, "market_index.csv"), "w").write("date,close,change,change_pct\n2026-12-18,38437.38,,\n2026-12-21,39520.69,,\n")
    p = os.path.join(d, "market_index_ohlc.csv")
    open(p, "w").write("date,open,high,low,close\n1999-01-05,1,2,1,2\n")
    X.fetch_month = lambda s, ym, sl: R
    ck("合併寫入、舊列保留", X.run("twse", "2026-12", "2026-12", 0, False) == 0 and len(X.read(p)) == 3)
    X.fetch_month = lambda s, ym, sl: R[:1]
    b = open(p).read()
    ck("交易日不符 ⇒ 結束碼 1、檔案不動", X.run("twse", "2026-12", "2026-12", 0, False) == 1 and open(p).read() == b)
    # 續跑：已齊的舊月不問、失敗的月跳過而其他月照寫、結束碼 1
    open(os.path.join(d, "market_index.csv"), "w").write("date,close\n2020-01-02,2\n2020-02-03,2\n2020-03-02,2\n")
    open(p, "w").write("date,open,high,low,close\n2020-01-02,1,2,1,2\n")
    asked = []

    def fake(s, ym, sl):
        asked.append(ym)
        if ym == "2020-02":
            raise RuntimeError("525")
        return [(ym + "-02", "1", "2", "1", "2")]
    X.fetch_month = fake
    ck("某月失敗 ⇒ 其他月照寫、結束碼 1", X.run("twse", "2020-01", "2020-03", 0, False) == 1 and [r["date"] for r in X.read(p)] == ["2020-01-02", "2020-03-02"])
    ck("已齊的舊月不再問", asked == ["2020-02", "2020-03"])
    ck("--force 全部重問", X.run("twse", "2020-01", "2020-03", 0, False, True) == 1 and asked[2:] == ["2020-01", "2020-02", "2020-03"])
print("❌ %d 項沒過：%s" % (len(BAD), BAD) if BAD else "全部通過")
sys.exit(1 if BAD else 0)
