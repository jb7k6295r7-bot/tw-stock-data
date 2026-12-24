# USREG-B19 美股題材買法三選一（登錄 sha 0ca8f35f1d99c535，裁定 seq554）——件數表與報酬（seq555 核）
- 資料：us-stock-data 4cece126b1（季營收）、0518d98a34（8-K Item 2.02，sha fb4ca4bed3737b53）；世界檔 0b381d96e8 截到 2026-11-30
- 程式 researchUSREG_b19_freq.py（讀法寫在檔頭）；只放彙總，個股資料不進公開庫
- 獨立核對 _chk、_chk3：①②抽 60 檔、③全部重算，全同，見 check.txt
- 銀行保險照登錄用 SIC（資料庫 sic.csv，sha c45c7586410eae10，現在值）；B19_freq_GICS版.json 是換之前的件數，只供看差額
- 報酬：researchUSREG_b19.py（讀法寫在檔頭）→ B19_jia.csv、B19_yi.csv、B19_b.csv、B19_rep.json；獨立核對 _retchk：18,398 筆超額、分群區間、組合 9 條路徑全同
- 判定：甲1 反而較差、甲2 看不出、甲3 有；組合三個都不合格 ⇒「訊號有、但照這樣買沒有贏大盤」（暫定）
