# 台股短期題材股「先買半份、營收再補」對原買法（登錄 sha 498d08992b88b72d，裁定 seq554）——件數表與報酬（seq555 核）
- 資料：tw-stock-data fabf98b5f422；程式 researchTWShortTheme_freq.py（讀法寫在檔頭）
- 和產業線 11/10 的 4,930 筆對帳：4,930 筆全在；多 175 筆＝已下市公司的營收後來補進來 68 筆＋當時「同群不到 4 檔就不用」濾掉的 107 筆
- 獨立核對：_chk（事件，150 檔全同）、_simchk（持有過程，80 檔 629 段全同），見 check.txt
- freq.json 彙總、yearly.csv 逐年、events_*.csv.gz 訊號日與代號（沒有價格、沒有報酬）
- 報酬：researchTWShortTheme.py（讀法寫在檔頭）→ jia.csv（單筆）、yi.csv（組合）、f_add.csv、rep.json；獨立核對 _retchk：單筆抽 1,940 筆、組合 4 條路徑全同
- **定版（裁定 seq556）：乙「變差」、甲「還沒測（依構造）」**；結案不重跑。原交件判定：甲「較差」、乙「變差」。⚠ 沒有把「原因是硬話」這一關算進去；120 日不重疊窗只有 19.2 個、月平均一階自相關 0.39，甲的區間偏窄

## 外部審查後補充（2026-12-25）
- ⚠ 甲「較差」只在不修正重疊時成立：抱 120 日、相鄰月共用持有窗；Newey-West 落後 3～8 個月的 95% CI 約 −1.9～+0.3 點，含 0（researchTWShortTheme_overlap.py）。判語已由 seq556 改定
- 補第二份的讀法影響「約九成等不到」：主讀法（每月營收可用日亮）補到 10.5%；每天判轉成立 15.8%；純狀態（持有中任一天四條全成立）16.5%
- yi.csv「補不到」＝隔天沒成交、一價漲停、沒現金、額度滿四種合計，不只額度滿
- 持有 120 日的窗內有硬斷點的 419 筆沒有排除（0.86%，審查者估對事件平均約 −0.05 點）
- jia.csv 的描述列（b、c、g、h、參考）也有「判」欄，⛔ 只是描述，不可引用成結論
- 重跑：`python backtest/researchTWShortTheme_freq.py <快照夾> <signals_no_returns.csv> <輸出夾>` → `researchTWShortTheme.py`（同參數，另一輸出夾）→ `_retdump`（同參數）→ `_retchk <快照夾> <件數輸出夾> <報酬輸出夾>/_chk.npz`
- 輸入 sha16：signals_no_returns.csv 83353d17095c1f40、clusters_by_year.csv ea91ef1f3ad129e3（產業線 2026-11-11 0024 交付夾）
