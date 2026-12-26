# -*- coding: utf-8 -*-
"""庫藏股更正重跑（裁定 seq563 准：同登錄 8eae2968c12438fc、同程式，只換事件表與 sha 閘；N＋0；舊結果 resultsEvt 保留）——回測線，2026-12-26。

    python -m backtest.researchEvt_v2 run|check

事件表 ＝ tw-stock-data main 119cf5e8ad data/meta/treasury_buyback.csv（6,581 列；舊表 5,758 列全在，多的 823 列多半是已下市公司）。
新表市場別空白 698 列：E5「2015 以前非上市」看的是股價檔每一列的市場，⛔ 不看事件表 ⇒ 空白不會被剔除；只有「上市／上櫃件數」那兩個描述數字受影響。
臺灣50 那半的輸入沒有變，跟著一起重跑、應與舊結果相同（當作閘）。
"""
import sys, os
T = os.path.expanduser("~/evtdata/treasury_buyback_119cf5e8ad.csv"); SHA = "4d39e85200210e3c1f7ac4d5076bfc6a41e9436e2ee57fb60a28e02098952eb2"; OUT = "backtest/resultsEvt_v2"
if __name__ == "__main__":
    mode = sys.argv.pop(1)
    if mode == "run":
        from backtest import researchEvt as E
        E.TREAS, E.TREAS_SHA, E.OUT = T, SHA, OUT; E.main()
    else:
        p = "backtest/researchEvt_check.py"; s = open(p, encoding="utf-8").read(); a, b = '"~/evtdata/treasury_buyback.csv"', 'OUT = "backtest/resultsEvt"'
        assert s.count(a) == 1 and s.count(b) == 1; exec(compile(s.replace(a, repr(T)).replace(b, f'OUT = "{OUT}"'), p, "exec"))
