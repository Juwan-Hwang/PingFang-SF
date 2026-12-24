#!/usr/bin/env bash
# v1.2.2：修复 v1.2.1 的排版表错位（SC 版）、复合字形错指（TC 版 15 个高棉/缅甸字形、Apple 版 286 个蒙古文字形），四个版本一起重新生成。
#   1. step12：在已签名的 v1.2.0 字体上修 15 个复合字形，版本号改为 1.202
#   2. 用修好的 TC 版按 v1.2.1 的流程生成 SC、Apple、Apple SC 三个版本（step10/11/4 已修正）
# 环境变量同 build_v121.sh。输出未签名；DSIG 占位表 flags=1，用 font-dsig-signer 的 sign-font.ps1 签名。
set -euo pipefail
cd "$(dirname "$0")"
WORK="${PFSF_WORK:-../build_work}/v122"; mkdir -p "$WORK"
PFSF_PF_TTC="${PFSF_PF_TTC:-../sources/v21/PingFangUI.tahoe.26.4.1.wght.wdth.ttc}"; export PFSF_PF_TTC
(cd "$PFSF_APPLE_SRC" && sha256sum -c --quiet "$OLDPWD/data/apple_sources.sha256")
TC="$WORK/PingFang-SF-Medium.ttf"
python3 step12_fix_composites.py "../PingFang-SF Medium.ttf" "$TC"
python3 step11_sc.py "$TC" "$WORK/PingFang-SF-SC-Medium.ttf" "PingFang SF SC" "苹方SF-简" "蘋方SF-簡" PingFangSFSC
python3 step10_apple.py "$TC" "$WORK/PingFang-SF-Apple-Medium.ttf" "$WORK/apple"
python3 step11_sc.py "$WORK/PingFang-SF-Apple-Medium.ttf" "$WORK/PingFang-SF-Apple-SC-Medium.ttf" \
  "PingFang SF Apple SC" "苹方SF Apple-简" "蘋方SF Apple-簡" PingFangSFAppleSC
for f in "$WORK"/PingFang-SF-*Medium.ttf; do python3 validate_font.py "$f" roundtrip; done
