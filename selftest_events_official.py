# -*- coding: utf-8 -*-
"""events_official.py 的自測。不連網、不碰真的 data/。"""
import argparse, datetime, json, os, sys, tempfile
import events_official as E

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


ck("日期：三種寫法", (E.iso("115/12/21"), E.iso("1151221"), E.iso("2026/12/21"), E.iso("115年12月21日"), E.iso(" ")) == ("2026-12-21",) * 4 + ("",))
ck("日期認不出來 ⇒ 丟", raises(E.iso, "除息"))

# 停券
for m in E.SH:
    d = {"stat": "OK", "tables": [{"fields": E.SH[m]["want"], "data": [["9962", "有益", "115/04/10", "115/04/15", "股東常會"]], "totalCount": 1}]}
    ck(f"停券 {m}", E.parse_shorthalt(m, d) == [("9962", "有益", "2026-04-10", "2026-04-15", "股東常會")])
    ck(f"停券 {m}：列數與官方說的不同 ⇒ 丟", raises(E.parse_shorthalt, m, {"stat": "OK", "tables": [dict(d["tables"][0], totalCount=2)]}))
    ck(f"停券 {m}：欄名變了 ⇒ 丟", raises(E.parse_shorthalt, m, {"stat": "OK", "tables": [{"fields": ["x"] * 5, "data": [["1"] * 5]}]}))
ck("其他 stat ⇒ 丟", raises(E.table, {"stat": "查詢日期小於99年11月8日，請重新查詢!"}, ["原因"]))
ck("查無 ⇒ 空", E.table({"stat": "很抱歉，沒有符合條件的資料!"}, ["原因"])[1] == [])

# 營收申報
ROW = dict(CDATE="115/12/15", CTIME="17:24:26", COMPANY_ID="2884", COMPANY_NAME="玉山金", AN_CODE="F22", SUBJECT="115年11月營業收入")
Q = lambda *r: {"status": "success", "data": list(r)}
ck("營收申報", E.parse_revfiled("sii", Q(ROW), "2026-12-10", "2026-12-31") == [("2026-12-15", "17:24:26", "2884", "玉山金", "twse", "2026-11")])
ck("申報日在窗外 ⇒ 丟", raises(E.parse_revfiled, "sii", Q(ROW), "2026-11-01", "2026-11-30"))
ck("混進別種公告 ⇒ 丟", raises(E.parse_revfiled, "sii", Q(dict(ROW, AN_CODE="M31")), "2026-12-10", "2026-12-31"))
ck("查無 ⇒ 空；其他失敗 ⇒ 丟", E.parse_revfiled("sii", {"status": "fail", "message": ["查無公告資料"]}, "", "") == []
   and raises(E.parse_revfiled, "sii", {"status": "fail", "message": ["單次查詢資料期間最長為兩年"]}, "", ""))
ASK, REAL = [], E.get


def fake(url, form=None, sleep=0):                       # 每天 400 列 ⇒ 三天以上就撞頂
    ASK.append((form["SDATE"], form["EDATE"]))
    a, b = (datetime.datetime.strptime(form[k], "%Y%m%d").date() for k in ("SDATE", "EDATE"))
    out = [dict(ROW, CDATE="%d/%02d/%02d" % (x.year - 1911, x.month, x.day), COMPANY_ID=str(1000 + i))
           for x in (a + datetime.timedelta(days=n) for n in range((b - a).days + 1)) for i in range(400)]
    return json.dumps(Q(*out[:E.CAP]))


E.get = fake
ck("撞 1,000 列 ⇒ 切半，一列不漏", len(set(E.ez("sii", "2026-12-01", "2026-12-09", 0))) == 9 * 400 and len(ASK) > 4)
E.get = REAL

# 股利
for n, (sub, extra, ix) in E.DV_LAY.items():
    c = [f"v{i}" for i in range(n)]
    for k, i in zip(E.DV_HEAD[4:], ix):
        if k in E.DATES:
            c[i] = "114/07/02"
    want = E._X + ([extra] if extra else []) + ["公告日期", "公告時間", "普通股每股面額"]
    H = "<tr>" + "".join(f"<th>{x}</th>" for x in ["公司代號", "公司名稱"] + want) + "</tr><tr>" + "".join(f"<th>{x}</th>" for x in sub) + "</tr>"
    s = H + "<tr>" + "".join(f"<td>{x}&nbsp;</td>" for x in c) + "</tr>"
    r = E.parse_mops_div("otc", s, 2025)
    ck(f"MOPS {n} 欄版：寬度、位置", len(r) == 1 and len(r[0]) == len(E.DV_HEAD) and r[0][0] == "v0" and r[0][2] == "tpex"
       and all(v == ("" if i is None else E.iso(c[i]) if k in E.DATES else c[i]) for k, i, v in zip(E.DV_HEAD[4:], ix, r[0][4:])))
    ck(f"MOPS {n} 欄版：公告年不同、欄名變了 ⇒ 丟", raises(E.parse_mops_div, "otc", s, 2024) and raises(E.parse_mops_div, "otc", s.replace(sub[0], "別的"), 2025))
ck("MOPS 查無 ⇒ 空；沒列也沒說查無 ⇒ 丟", E.parse_mops_div("sii", "查無符合條件之資料", 2004) == [] and raises(E.parse_mops_div, "sii", "<html>忙碌", 2004))
TD = {"stat": "ok", "tables": [{"fields": ["多的欄"] + E.TX_WANT, "totalCount": 1,
      "data": [["x", "114/07/15", "1264", "德麥  ", "除息", "14.50000000", "0.00000000", "0.000000", "14.500000", "0", "0.00"]]}]}
ck("櫃買股利：用欄名取", E.parse_tpex_div(TD, 2025) == [("2025-07-15", "1264", "德麥", "除息", "14.50000000", "0.00000000", "0.000000", "14.500000", "0", "0.00")])
ck("櫃買股利：年份不對 ⇒ 丟", raises(E.parse_tpex_div, TD, 2024))
ck("合併：這次沒回的公司照留、有回的換新", sorted(E.merge_by_stock([("A", 1), ("B", 1), ("B", 2)], [("B", 3)], lambda r: r[0])) == [("A", 1), ("B", 3)])

# 停券改期：同家同年換新，別家與別年照留
with tempfile.TemporaryDirectory() as T:
    E.META = T
    p = os.path.join(T, "short_halt", "tpex.csv")
    E.write(p, E.SH_HEAD, [("1", "甲", "2026-04-10", "2026-04-15", "股東常會"), ("1", "甲", "2025-04-10", "2025-04-15", "股東常會"), ("2", "乙", "2026-05-01", "2026-05-06", "除息")])
    E.SH = {"tpex": E.SH["tpex"]}
    E.get = lambda u, form=None, sleep=0: json.dumps({"stat": "ok", "tables": [{"fields": E.SH["tpex"]["want"], "data": [["1", "甲", "115/04/12", "115/04/17", "股東常會"]] if "2026/01" in u else []}]})
    rc = E.shorthalt(argparse.Namespace(start="2026-01", sleep=0), datetime.date(2026, 12, 22))
    ck("停券改期", rc == 0 and E.read(p) == [("1", "甲", "2025-04-10", "2025-04-15", "股東常會"), ("1", "甲", "2026-04-12", "2026-04-17", "股東常會"), ("2", "乙", "2026-05-01", "2026-05-06", "除息")])
# 上市除權明細
ck("單位：元／股、股、空白", (E.unit("1.3 元／股"), E.unit("50 股"), E.unit("1,200 股"), E.unit(" "), E.unit("0.00000000 股")) == ("1.3", "50", "1200", "", "0.00000000") and raises(E.unit, "見公告"))
DF = ["股票代號", "股票名稱", "(每股配發現金股利)除息", "(增資配股) 除權", "A. 按普通股股東持股比例每千股無償配股", "B. 員工紅利轉增資", "C. (有償) 現金增資", "每股認購金額",
      "a. 公開承銷", "b. 員工認購", " c. 原股東認購", "按股東持股比例每千股認購"]
DD = {"stat": "ok", "fields": DF, "data": [["1229  ", "聯華   ", "1.3 元／股", "", "50 股", "0 股", "0 股", "0 元／股", "0 股", "0 股", "0 股", "0.00000000 股"]]}
ck("明細", E.parse_detail(DD, "1229") == ("聯華", "1.3", "50", "0", "0", "0.00000000"))
ck("明細：別檔的 ⇒ 丟；無資料 ⇒ None", raises(E.parse_detail, DD, "1230") and E.parse_detail({"stat": "無相關資料"}, "2311") is None)
DP = {"stat": "ok", "fields": ["股票代號", "股票名稱", "(每股配發現金股利)除息", "(增資配股) 除權", "F. 按特別股股東持股比例每千股無償配股", "G. 按特別股股東持股比例每千股有償認股", "每股認購金額"],
      "data": [["2002A ", "中鋼特", "1.4 元／股", "", "43 股", "0 股", "0 元／股"]]}
ck("明細：特別股版面（現增總股數官方沒有 ⇒ 空白，⛔ 不是 0）", E.parse_detail(DP, "2002A") == ("中鋼特", "1.4", "43", "", "0", "0"))
ck("明細：換股權利證書（2352Y 的真實欄位）⇒ None，不算失敗", E.parse_detail({"stat": "OK", "fields": ["股票代號", "股票名稱", "債券換股權利證書增資除權", "H. 持有人每千股補發", "I. 持有人現金持股"], "data": [["2352Y", "x", "", "", ""]]}, "2352Y") is None)
with tempfile.TemporaryDirectory() as T:
    E.META, E.ROOT = os.path.join(T, "data", "meta"), T
    os.makedirs(os.path.join(T, "data", "universe", "exright"))
    with open(os.path.join(T, "data", "universe", "exright", "2025-07-24.csv"), "w", encoding="utf-8") as f:
        f.write("date,stock_id,pre_close,ref_price,value,kind\n2025-07-24,1229,1,1,2.9,權息\n2025-07-24,9925,1,1,2.000000,息\n2025-07-24,1231,1,1,1,權\n")
    E.get = lambda u, form=None, sleep=0: json.dumps(DD if "1229" in u else {"stat": "無相關資料"})
    A = argparse.Namespace(start="2025-01", sleep=0)
    ck("明細：權息問、息直接帶、無明細不寫", E.divdetail(A, datetime.date(2025, 8, 1)) == 0 and E.read(os.path.join(E.META, "dividend_split", "twse.csv")) == [
        ("2025-07-24", "1229", "聯華", "權息", "1.3", "50", "0", "0", "0.00000000", "2.9", "TWT49UDetail"),
        ("2025-07-24", "9925", "", "息", "2.000000", "", "", "", "", "2.000000", "TWT49U")])
print(f"失敗 {len(BAD)}")
sys.exit(1 if BAD else 0)
