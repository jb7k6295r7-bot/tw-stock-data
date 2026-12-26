# 獨立查核：逐檔讀原始營收 csv、純迴圈重數次數（不 import 主程式）
import csv, glob, gzip, random, os, sys
R = {}
for f in sorted(glob.glob(os.path.expanduser("~/h2data/edc6f8002fed8803795e3486ad57db513f7e9f65/data/mops/revenue_hist/*.csv"))):
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        try: R[(r["stock_id"], r["period"])] = float(r["當月營收"].replace(",", ""))
        except ValueError: R[(r["stock_id"], r["period"])] = None
def back(p, i):
    t = int(p[:4]) * 12 + int(p[5:]) - 1 - i; return f"{t // 12}-{t % 12 + 1:02d}"
G = list(csv.DictReader(gzip.open("backtest/resultsYLnth/groups.csv.gz", "rt"))); bad = 0
for g in G:
    n = 0
    for i in range(6):
        p = back(g["period"], i); v = [R.get((g["sid"], back(p, j))) for j in range(25)]
        if None not in v and v[0] >= max(v[1:]): n += 1
    bad += n != int(g["n"])
print("查核", len(G), "筆，不符", bad)
