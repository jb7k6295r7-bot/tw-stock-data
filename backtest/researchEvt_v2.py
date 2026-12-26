# -*- coding: utf-8 -*-
"""庫藏股更正重跑（裁定 seq563 准：同登錄 8eae2968c12438fc、同程式，只換事件表與 sha 閘；N＋0；舊結果 resultsEvt 保留）——回測線，2026-12-26。

    python -m backtest.researchEvt_v2 run|check

事件表 ＝ tw-stock-data main 119cf5e8ad data/meta/treasury_buyback.csv（6,581 列；舊表 5,758 列全在，多的 823 列多半是已下市公司）。
新表市場別空白 698 列：E5「2015 以前非上市」看的是股價檔每一列的市場，⛔ 不看事件表 ⇒ 空白不會被剔除；只有「上市／上櫃件數」那兩個描述數字受影響。
⚠ 第一次跑到組合層挑格時當掉：這次沒有任何格被判退化，原程式把空清單轉文字那一行出錯（只影響輸出說明）。下面只改寫那一行（同樣的字串），計算一字未動；原檔不改。
臺灣50 那半的輸入沒有變，跟著一起重跑、應與舊結果相同（當作閘）。
"""
import sys, os
T = os.path.expanduser("~/evtdata/treasury_buyback_119cf5e8ad.csv"); SHA = "4d39e85200210e3c1f7ac4d5076bfc6a41e9436e2ee57fb60a28e02098952eb2"; OUT = "backtest/resultsEvt_v2"
if __name__ == "__main__":
    mode = sys.argv.pop(1)
    if mode == "run":
        from backtest import researchEvt as E
        src = open(E.__file__, encoding="utf-8").read(); x = 'ex.loc[ex["退化"], ["類型", "H"]].astype(str).agg("_H".join, axis=1).tolist()'; assert src.count(x) == 1
        exec(compile(src.replace(x, '[f"{t_}_H{h_}" for t_, h_ in zip(ex.loc[ex["退化"], "類型"], ex.loc[ex["退化"], "H"])]'), E.__file__, "exec"), E.__dict__)
        E.TREAS, E.TREAS_SHA, E.OUT = T, SHA, OUT; E.main()
    else:
        p = "backtest/researchEvt_check.py"; s = open(p, encoding="utf-8").read(); a, b = '"~/evtdata/treasury_buyback.csv"', 'OUT = "backtest/resultsEvt"'
        c = 'pd.read_csv(os.path.join(OUT, "single.csv"))'      # 原核對程式讀這檔少了 round_trip ⇒ 末位差 1，n＝1 那格平手少算一次（0.560 對 0.561）
        assert s.count(a) == 1 and s.count(b) == 1 and s.count(c) == 1
        exec(compile(s.replace(a, repr(T)).replace(b, f'OUT = "{OUT}"').replace(c, c[:-1] + ', float_precision="round_trip")'), p, "exec"))
