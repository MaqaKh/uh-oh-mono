#!/bin/sh
# Builds the four fonts in fonts/ from JetBrains Mono NL 2.304.
#   sh build/build-all.sh path/to/JetBrainsMono-2.304/fonts/ttf
set -e
cd "$(dirname "$0")/.."
for pair in "Regular:Regular" "Bold:Bold" "Italic:Italic" "BoldItalic:Bold Italic"; do
  file=${pair%%:*}; style=${pair#*:}
  python3 build/build.py "$1/JetBrainsMonoNL-$file.ttf" "fonts/UhOhMono-$file.ttf" --style "$style"
done
