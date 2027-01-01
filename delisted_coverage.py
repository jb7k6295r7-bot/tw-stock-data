# -*- coding: utf-8 -*-
"""每張表有沒有漏掉「後來下市的公司」（存活者偏差檢查；2027-01-01，回測 20261227-0028）。

    python3 delisted_coverage.py [--ref origin/main] [--csv 輸出路徑]

做法：2015-01-01 起最後一次有價、且已超過 60 天沒價的普通股＝「後來消失的公司」。
  每張表數兩個比例：消失的公司有幾成出現、現在還在的公司有幾成出現。兩者差很多（消失 < 現存的一半）⇒ ⚠ 疑似整批漏掉。
⛔ 出現過一次就算，不代表期別齊全；事件表本來就不是每家都有事件 ⇒ 看【兩個比例的差】，不看絕對值。
"""
import argparse, csv, io, re, subprocess, sys
import listed_period as LP

KEYS = ("stock_id", "code", "co_id", "symbol")
SKIP = re.compile(r"^data/(crypto|us|universe/(daily|inst|per|margin|sbl|daytrade|pricelimit|otc[a-z]+|esb|tib|capital|breadth|chtm)/|early/(daily|inst|otc|per)|stocks/|history/|meta/_|meta/sources/|mops/_)")


def group(p):
    """同一張表的分年／分期檔合成一組：目錄裡檔名以年份起頭或含年份 ⇒ 用「目錄＋去掉年份期別的檔名」。"""
    d, f = p.rsplit("/", 1)
    f = re.sub(r"(19|20)\d\d([-_]?(Q\d|\d\d))?([-_]?\d\d)?", "*", f)
    return d + "/" + f


def verdict(g, a):
    return "⚠ 疑似漏掉下市公司" if a >= 0.2 and g < a / 2 else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="origin/main"); ap.add_argument("--csv", default=""); ap.add_argument("--repo", default=".")
    a = ap.parse_args()
    seg = LP.load(a.repo, a.ref); g = LP.gone(seg)
    end = max(e for v in seg.values() for _, e, _ in v)
    alive = {k for k, v in seg.items() if re.fullmatch(r"[1-9]\d{3}", k) and not k.startswith("91") and max(e for _, e, _ in v) == end}
    fs = [x for x in subprocess.run(["git", "-C", a.repo, "ls-tree", "-r", "--name-only", a.ref, "data/meta/", "data/mops/", "data/early/"],
                                    capture_output=True, text=True).stdout.split("\n") if x.endswith(".csv") and not SKIP.match(x)]
    ids = {}
    for x, t in LP._blobs(a.repo, a.ref, fs):
        h = next(csv.reader([t.split("\n", 1)[0]]), [])
        k = next((c for c in KEYS if c in h), None)
        if not k:
            continue
        i, s = h.index(k), ids.setdefault(group(x), set())
        if i == 0:                                       # 代號在第一欄 ⇒ 不必完整解析，快很多
            s.update(l.split(",", 1)[0].strip('"') for l in t.split("\n")[1:])
        else:
            s.update(r[i] for r in csv.reader(io.StringIO(t)) if len(r) > i)
    out = []
    for k, s in sorted(ids.items()):
        x, y = len(s & g) / len(g), len(s & alive) / len(alive)
        if len(s & alive) + len(s & g) >= 30:
            out.append((k, len(s & g), f"{x:.0%}", len(s & alive), f"{y:.0%}", verdict(x, y)))
    print(f"後來消失的普通股 {len(g)} 家｜現存 {len(alive)} 家（資料到 {end}）")
    for r in out:
        print("｜".join(map(str, r)))
    if a.csv:
        with io.open(a.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(["table", "gone_n", "gone_pct", "alive_n", "alive_pct", "flag"]); w.writerows(out)
    return 0


assert verdict(.03, .99) and not verdict(.9, .99) and not verdict(0, .05)
assert group("data/mops/fs_hist/2018Q2_ci.csv") == group("data/mops/fs_hist/2019Q4_ci.csv") == "data/mops/fs_hist/*_ci.csv"
assert group("data/mops/revenue_hist/2018-06_twse.csv") == "data/mops/revenue_hist/*_twse.csv"

if __name__ == "__main__":
    sys.exit(main())
