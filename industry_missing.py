#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""industry_missing.py — 那一天日檔有成交、但 data/meta/industry.csv 沒有的上市櫃普通股有幾檔（印一個數字）。

    python3 industry_missing.py 2026-12-24
"""
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def missing(day, root=None):
    root = root or os.path.join(HERE, "data")
    with io.open(os.path.join(root, "meta", "industry.csv"), encoding="utf-8-sig") as f:
        have = {r["stock_id"] for r in csv.DictReader(f)}
    with io.open(os.path.join(root, "universe", "daily", day + ".csv"), encoding="utf-8") as f:
        return sorted({r["stock_id"] for r in csv.DictReader(f)
                       if r["market"] in ("twse", "tpex") and len(r["stock_id"]) == 4
                       and r["stock_id"].isdigit() and r["stock_id"][0] != "0"} - have)


if __name__ == "__main__":
    m = missing(sys.argv[1])
    print("[industry_missing]", " ".join(m) or "無", file=sys.stderr)
    print(len(m))
