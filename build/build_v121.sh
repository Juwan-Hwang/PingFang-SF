#!/usr/bin/env bash
# v1.2.1：在 v1.2.0 字体（"PingFang-SF Medium.ttf"，繁体底本）基础上生成另外三个版本。
#   PingFang SF SC        简体（大陆）字形
#   PingFang SF Apple     苹果版：macOS 27.2.1 自带该文字字体的，改用苹果字形
#   PingFang SF Apple SC  苹果版的简体字形
# 环境变量: PFSF_APPLE_SRC 苹果字体目录（见 data/apple_sources.sha256）
#           PFSF_PF_TTC   PingFangUI.tahoe.26.4.1.wght.wdth.ttc（fetch_sources.sh 已下载到 sources/v21/）
# 输出未签名；DSIG 占位表 flags=1，用 font-dsig-signer 的 sign-font.ps1 签名。
set -euo pipefail
cd "$(dirname "$0")"
WORK="${PFSF_WORK:-../build_work}/v121"; mkdir -p "$WORK"
PFSF_PF_TTC="${PFSF_PF_TTC:-../sources/v21/PingFangUI.tahoe.26.4.1.wght.wdth.ttc}"; export PFSF_PF_TTC
(cd "$PFSF_APPLE_SRC" && sha256sum -c --quiet "$OLDPWD/data/apple_sources.sha256")
IN="../PingFang-SF Medium.ttf"
python3 step11_sc.py "$IN" "$WORK/PingFang-SF-SC-Medium.ttf" "PingFang SF SC" "苹方SF-简" "蘋方SF-簡" PingFangSFSC
python3 step10_apple.py "$IN" "$WORK/PingFang-SF-Apple-Medium.ttf" "$WORK/apple"
python3 step11_sc.py "$WORK/PingFang-SF-Apple-Medium.ttf" "$WORK/PingFang-SF-Apple-SC-Medium.ttf" \
  "PingFang SF Apple SC" "苹方SF Apple-简" "蘋方SF Apple-簡" PingFangSFAppleSC
for f in "$WORK"/PingFang-SF-*-Medium.ttf; do python3 validate_font.py "$f" roundtrip; done
