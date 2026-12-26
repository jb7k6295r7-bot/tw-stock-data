#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fill_missing_days.missing 的自測（純函式，不連網）。"""
import sys

import fill_missing_days as F

cal = ["2026-10-01", "2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28"]
have = {"2026-12-22", "2026-12-24"}
bad = [n for n, ok in (
    ("中間缺的那天要列出", F.missing(cal, have, "2026-12-24") == ["2026-12-23"]),
    ("比最新日檔新的不算缺", "2026-12-28" not in F.missing(cal, have, "2026-12-24")),
    ("超過 45 天的不管", "2026-10-01" not in F.missing(cal, have, "2026-12-24")),
    ("都在 ⇒ 空", F.missing(cal, set(cal), "2026-12-28") == []),
) if not ok]
print("fill_missing_days 自測", "✗ " + "；".join(bad) if bad else "4/4 過")
sys.exit(1 if bad else 0)
