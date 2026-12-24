# USREG-B19 美股題材買法三選一（登錄 sha 0ca8f35f1d99c535，裁定 seq554）——件數表，⛔ 不含報酬
- 資料：us-stock-data 4cece126b1（季營收）、0518d98a34（8-K Item 2.02，sha fb4ca4bed3737b53）；世界檔 0b381d96e8 截到 2026-11-30
- 程式 researchUSREG_b19_freq.py（讀法寫在檔頭）；只放彙總，個股資料不進公開庫
- 獨立核對：_chk（事件抽 60 檔，58 檔全同，另 2 檔 CIT、FNF 是核對程式沒做金融股排除；②標籤 1,021 筆全同）、_chk3（③標籤 18,654 筆全同），見 check.txt
- 庫裡沒有 SIC，銀行保險暫用 GICS 細產業代替
