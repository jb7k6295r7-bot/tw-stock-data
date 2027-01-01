# -*- coding: utf-8 -*-
"""某代號在某一天是不是上市／上櫃（看當時有沒有價格），以及一張表涵蓋多少「後來消失的公司」。

為什麼（2027-01-01，回測 20261227-0028）：`data/mops/news` 的 market 是【現在】的市場別，公司下市後變成 pub
  ⇒ 只收 sii／otc 的事件表會把後來下市的公司整家漏掉（存活者偏差）；⛔ 但也不能直接收 pub（混進興櫃、未上市）。
判準：公告日落在該代號【上市或上櫃有日 K】的期間內。同一代號中間斷超過 400 天 ⇒ 當成兩段（代號重用、重新上市）。
來源：main 的 data/early/daily（上市 2004-02-11 起、上櫃 2007-07-02 起）＋ data/universe/daily（2015 起）。
⚠ 早於這兩個日期的公告沒有價格可對 ⇒ market_then 空白，由呼叫端決定怎麼處理並寫明。
"""
import bisect, datetime, re, subprocess, threading

COVER = {"twse": "2004-02-11", "tpex": "2007-07-02"}
GAP = 400


def _blobs(repo, ref, paths):
    p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    threading.Thread(target=lambda: (p.stdin.write("".join(f"{ref}:{x}\n" for x in paths).encode()), p.stdin.close()),
                     daemon=True).start()
    for x in paths:
        h = p.stdout.readline().split()
        if len(h) != 3:
            raise RuntimeError(f"讀不到 {x}")
        b = p.stdout.read(int(h[2])); p.stdout.read(1)
        yield x, b.decode("utf-8-sig")


def segments(days):
    """{(代號, 市場): [日期…]} ⇒ {代號: [(起, 迄, 市場), …]}，依起日排序。"""
    out = {}
    for (sid, mkt), ds in days.items():
        ds = sorted(ds); s = e = ds[0]
        for d in ds[1:]:
            if (datetime.date.fromisoformat(d) - datetime.date.fromisoformat(e)).days > GAP:
                out.setdefault(sid, []).append((s, e, mkt)); s = d
            e = d
        out.setdefault(sid, []).append((s, e, mkt))
    return {k: sorted(v) for k, v in out.items()}


def load(repo, ref="origin/main"):
    days = {}
    for d in ("data/early/daily/", "data/universe/daily/"):
        fs = [x for x in subprocess.run(["git", "-C", repo, "ls-tree", "--name-only", ref, d], capture_output=True,
                                        text=True).stdout.split() if re.search(r"/\d{4}-\d\d-\d\d\.csv$", x)]
        if len(fs) < 1000:
            raise RuntimeError(f"{d} 只有 {len(fs)} 個日檔 ⇒ 不可以拿來判有沒有上市")
        for x, t in _blobs(repo, ref, fs):
            day, L = x[-14:-4], t.split("\n")
            h = L[0].strip().split(","); i, m = h.index("stock_id"), h.index("market")
            for l in L[1:]:
                r = l.split(",")
                if len(r) > m and r[m] in COVER:
                    days.setdefault((r[i], r[m]), []).append(day)
    return segments(days)


def market_at(seg, sid, date):
    """那一天的市場（twse／tpex）；不在任何有價期間 ⇒ None。轉市場當天兩段都對得上時取後面那段。"""
    hit = [m for s, e, m in seg.get(sid, ()) if s <= date <= e]
    return hit[-1] if hit else None


def gone(seg, since="2015-01-01", alive_days=60):
    """since 以後最後一次有價、而且到資料尾端已超過 alive_days 天沒價的【普通股】代號（＝後來消失的公司）。"""
    last = {k: max(e for _, e, _ in v) for k, v in seg.items() if re.fullmatch(r"[1-9]\d{3}", k) and not k.startswith("91")}
    end = datetime.date.fromisoformat(max(last.values()))
    return {k for k, e in last.items() if e >= since and (end - datetime.date.fromisoformat(e)).days > alive_days}


def selftest():
    s = segments({("1111", "tpex"): ["2010-01-04", "2010-01-05", "2012-06-01"], ("1111", "twse"): ["2012-06-01", "2012-06-04"],
                  ("2222", "twse"): ["2015-01-05", "2016-01-05"]})
    assert s["1111"] == [("2010-01-04", "2010-01-05", "tpex"), ("2012-06-01", "2012-06-01", "tpex"), ("2012-06-01", "2012-06-04", "twse")], s
    assert market_at(s, "1111", "2010-01-05") == "tpex" and market_at(s, "1111", "2011-01-05") is None
    assert market_at(s, "1111", "2012-06-01") == "twse" and market_at(s, "9999", "2012-06-01") is None
    assert gone({"2222": [("2015-01-05", "2016-01-05", "twse")], "3333": [("2015-01-05", "2026-12-31", "twse")],
                 "0050": [("2015-01-05", "2016-01-05", "twse")]}) == {"2222"}


selftest()
