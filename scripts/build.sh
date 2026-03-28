#!/bin/bash
# build.sh - tex → html 変換メインスクリプト
#
# Usage: bash scripts/build.sh [target_dir ...]
# 引数なしの場合は全対象ディレクトリをビルドする

set -euo pipefail

BASEDIR="$(cd "$(dirname "$0")/.." && pwd)"
ALL_TARGETS="cluster cnt lsw mermin metropolis prob rotation"

# 引数があればそれを対象に、なければ全対象
if [ $# -gt 0 ]; then
    TARGETS="$*"
else
    TARGETS="$ALL_TARGETS"
fi

# CSSをdocsにコピー
mkdir -p "$BASEDIR/docs/css"
cp "$BASEDIR/css/style.css" "$BASEDIR/docs/css/style.css"

for dir in $TARGETS; do
    echo "=== Building $dir ==="

    # texファイル名を特定
    texfile=$(ls "$BASEDIR/$dir"/*.tex 2>/dev/null | head -1)
    if [ -z "$texfile" ]; then
        echo "  WARNING: no tex file in $dir, skipping" >&2
        continue
    fi
    name=$(basename "$texfile" .tex)

    # 出力ディレクトリ準備
    mkdir -p "$BASEDIR/docs/$dir/images"

    # 1. 画像変換
    echo "  [1/4] Converting images..."
    bash "$BASEDIR/scripts/convert_images.sh" "$BASEDIR/$dir" "$BASEDIR/docs/$dir/images"

    # 2. 前処理
    echo "  [2/4] Preprocessing tex..."
    python3 "$BASEDIR/scripts/preprocess_tex.py" "$texfile" "/tmp/${name}_preprocessed.tex"

    # 3. Pandocで変換
    echo "  [3/4] Running pandoc..."
    pandoc "/tmp/${name}_preprocessed.tex" \
        --from latex \
        --to html5 \
        --standalone \
        --template "$BASEDIR/templates/note.html" \
        --lua-filter "$BASEDIR/scripts/fiximage.lua" \
        --mathjax \
        --number-sections \
        -o "$BASEDIR/docs/$dir/index.html"

    # 4. 後処理（figures.jsonがあれば渡す）
    echo "  [4/4] Postprocessing..."
    FIGURES_JSON="/tmp/${name}_preprocessed_figures.json"
    if [ -f "$FIGURES_JSON" ]; then
        python3 "$BASEDIR/scripts/postprocess.py" \
            "$BASEDIR/docs/$dir/index.html" \
            "$texfile" \
            "$FIGURES_JSON"
    else
        python3 "$BASEDIR/scripts/postprocess.py" \
            "$BASEDIR/docs/$dir/index.html" \
            "$texfile"
    fi

    echo "  -> docs/$dir/index.html"
    echo ""
done

# 目次ページ生成
echo "=== Generating index ==="
python3 "$BASEDIR/scripts/generate_index.py" "$BASEDIR/docs"

echo "=== Build complete ==="
