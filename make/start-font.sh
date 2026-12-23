#!/bin/sh
# Rebuilds make/fonts/start.woff2, which shows the first three words before the builder has loaded.
set -e
cd "$(dirname "$0")/.."
python3 build/build.py make/fonts/Inter-Regular.ttf /tmp/start.ttf --name Start --words "never, prod, password"
pyftsubset /tmp/start.ttf --unicodes=U+20-7E,U+A0-FF,U+2018-201D,U+2026 --layout-features='*' --flavor=woff2 --output-file=make/fonts/start.woff2
