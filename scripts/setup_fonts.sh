#!/usr/bin/env bash
# CI runner setup: build extras (Pillow, fontTools, brotli) + Korean fonts for OG images and webfont subsets.
# Local machines that already have /workspace/.fonts do not need this script.
set -euo pipefail

python3 -m pip install --quiet pillow fonttools brotli

sudo apt-get update -qq
sudo apt-get install -y -qq fonts-noto-cjk fonts-nanum || true

mkdir -p .fonts/kr
SERIF=$(find /usr/share/fonts -iname 'NotoSerifCJK*Bold*' | head -1 || true)
if [ -n "$SERIF" ]; then cp "$SERIF" .fonts/kr/NotoSerifKR-Bold.ttf; fi
if [ ! -s .fonts/kr/NotoSerifKR-Bold.ttf ]; then
  curl -fsSL --retry 3 -o .fonts/kr/NotoSerifKR-Bold.ttf \
    'https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifkr/NotoSerifKR%5Bwght%5D.ttf' || true
fi
BOLD=$(find /usr/share/fonts -iname 'NanumGothic*Bold*' | head -1 || true)
if [ -n "$BOLD" ]; then cp "$BOLD" .fonts/NanumGothic-Bold.ttf; fi
REG=$(find /usr/share/fonts -iname 'NanumGothic.ttf' | head -1 || true)
if [ -n "$REG" ]; then cp "$REG" .fonts/NanumGothic-Regular.ttf; fi
curl -fsSL --retry 3 -o .fonts/Pretendard-Regular.otf \
  'https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/packages/pretendard/dist/public/static/Pretendard-Regular.otf' || true
ls -la .fonts .fonts/kr
