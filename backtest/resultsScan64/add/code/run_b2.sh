#!/bin/bash
# 單因子第二批 S31／S51／S89（登錄 1129-2017，裁定 seq535）：同 run.sh，只用環境變數改快照與輸出根目錄。
#   價量面板、母體：沿用 ~/scanadd/cache（tw-stock-data dcefaa4ef3，panel.py 原樣產出），以 symlink 掛到 ~/scanadd/b2/cache。
#   借券（sbl、otcsbl）、fs_xbrl、filing_dates、mops 簡明表、營收、stocks_inst／margin：~/scanb2_data（tw-stock-data 94cb7f985a，git archive，唯讀）。
cd ~/tw-p17
mkdir -p ~/scanadd/b2
[ -e ~/scanadd/b2/cache ] || ln -s ~/scanadd/cache ~/scanadd/b2/cache
export SCAN_BASE=~/scanadd/b2 SCAN_SNAP=~/scanb2_data/data SCAN_SHA=~/scanb2_data/SHA.txt SCAN_PANEL_SHA=~/scanadd_data/SHA.txt
export PYTHONPATH=~/tw-p17:~/tw-p17/backtest/resultsScan64/code:~/tw-p17/backtest/resultsScan64/add/code
exec ~/tw-p16/.venv/bin/python "$@"
