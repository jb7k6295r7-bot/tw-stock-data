# -*- coding: utf-8 -*-
"""feeds.py 的 daytrade／otcdaytrade 自測。不連網、不碰真的 data/。"""
import copy, sys
import feeds as F

BAD = []


def ck(name, ok):
    print(("✅ " if ok else "❌ ") + name)
    if not ok:
        BAD.append(name)


SUM = {"title": "統計", "date": "104/01/05", "fields": ["當日沖銷交易總成交股數", "占比", "當日沖銷交易總買進成交金額", "占比", "當日沖銷交易總賣出成交金額", "占比"],
       "data": [["3,000", "1%", "300,500", "1%", "301,000", "1%"]]}
DET = {"title": "", "date": "104/01/05", "totalCount": 3,
       "fields": ["證券代號", "證券名稱", "暫停現股賣出後現款買進當沖註記", "當日沖銷交易成交股數", "當日沖銷交易買進成交金額", "當日沖銷交易賣出成交金額"],
       "data": [["1565", "精華", " ", "1,000", "100,500", "101,000"], ["1785", "光洋科", "＊", "2,000", "200,000", "200,000"], ["9962", "有益", " ", "0", "0", "0"]]}
OK = {"stat": "ok", "date": "20150105", "tables": [SUM, DET]}
P = lambda d: F.parse_daytrade(d, "2015-01-05")
R, N = P(OK)
ck("三列、去千分位、空白旗標變空字串", R[0] == ["2015-01-05", "1565", "", "1000", "100500", "101000"] and len(R) == 3)
ck("全形＊照存", R[1][2] == "＊")
ck("0 股照存 0（⛔ 不是空白）", R[2][3] == "0")
ck("欄寬與 header 相同", all(len(r) == len(F.FEEDS[k]["header"]) for r in R for k in ("daytrade", "otcdaytrade")))
d = copy.deepcopy(OK)
d["tables"][1]["data"].pop(0); d["tables"][1].pop("totalCount")
ck("少一列 ⇒ 合計對不上、整天不收", P(d)[0] == [] and "合計" in P(d)[1])
d = copy.deepcopy(OK)
d["tables"][1]["totalCount"] = 4
ck("官方列數不符 ⇒ 不收", P(d)[0] == [])
d = copy.deepcopy(OK)                                     # 2014 年的順序：金額在股數前
t = d["tables"][1]
t["fields"][3], t["fields"][4] = t["fields"][4], t["fields"][3]
for r in t["data"]:
    r[3], r[4] = r[4], r[3]
ck("欄位換順序照樣用欄名取對", P(d)[0] == R)
d = copy.deepcopy(OK)
d["tables"][1]["date"] = "104/01/06"
ck("表內日期不是那天 ⇒ 不收", P(d)[0] == [])
d = copy.deepcopy(OK)
d["tables"].pop(0)
ck("沒有合計那張 ⇒ 不收", P(d)[0] == [])
ck("空回應 ⇒ 不收", P({"stat": "ok", "tables": []})[0] == [])
ck("0 列算沒問到，不進台帳", all(F.FEEDS[k].get("empty_is_fail") for k in ("daytrade", "otcdaytrade")))
print(f"失敗 {len(BAD)}")
sys.exit(1 if BAD else 0)
