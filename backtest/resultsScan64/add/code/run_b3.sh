#!/bin/bash
# 單因子第三批 S68／S69／S71a／S71b（登錄 回測 1223-1254 sha f28ced76d8d1ec27，裁定 seq544）：同 run_b2.sh，只用環境變數改快照與輸出根目錄。
#   價量面板、母體：沿用 ~/scanadd/cache（tw-stock-data dcefaa4ef3），symlink 到 ~/scanadd/b3/cache。
#   當沖、營收申報時間、股利分項、fin_hist、面額變更、stocks 成交股數：~/scanb3_data（tw-stock-data c53527b715，git archive，唯讀）。
cd ~/tw-p17
mkdir -p ~/scanadd/b3
[ -e ~/scanadd/b3/cache ] || ln -s ~/scanadd/cache ~/scanadd/b3/cache
export SCAN_BASE=~/scanadd/b3 SCAN_SNAP=~/scanb3_data/data SCAN_SHA=~/scanb3_data/SHA.txt SCAN_PANEL_SHA=~/scanadd_data/SHA.txt
export PYTHONPATH=~/tw-p17:~/tw-p17/backtest/resultsScan64/code:~/tw-p17/backtest/resultsScan64/add/code
exec ~/tw-p16/.venv/bin/python "$@"
