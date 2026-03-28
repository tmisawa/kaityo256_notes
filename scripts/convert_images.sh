#!/bin/bash
# convert_images.sh - texファイル中の画像をpngに変換する
#
# Usage: bash convert_images.sh <source_dir> <output_dir>
#
# source_dir 内のtexファイルから \includegraphics で参照される画像のみを変換する
# eps/pdf → png (Ghostscript), jpg/png → そのままコピー

set -euo pipefail

SOURCE_DIR="$1"
OUTPUT_DIR="$2"

mkdir -p "$OUTPUT_DIR"

trim_png() {
    local target="$1"
    # 余白を除去しつつ、切れすぎを防ぐために白枠を2px戻す
    if command -v magick >/dev/null 2>&1; then
        magick "$target" -trim +repage -bordercolor white -border 2 "$target"
    elif command -v convert >/dev/null 2>&1; then
        convert "$target" -trim +repage -bordercolor white -border 2 "$target"
    fi
}

# texファイルから画像ファイル名を抽出
TEXFILE=$(ls "$SOURCE_DIR"/*.tex 2>/dev/null | head -1)
if [ -z "$TEXFILE" ]; then
    echo "  convert_images: no tex file found in $SOURCE_DIR" >&2
    exit 0
fi

# \includegraphics[...]{filename} からファイル名を抽出
IMAGE_FILES=$(grep -o '\\includegraphics[^{]*{[^}]*}' "$TEXFILE" | sed 's/.*{\([^}]*\)}/\1/' | sort -u || true)

if [ -z "$IMAGE_FILES" ]; then
    echo "  convert_images: no images referenced in $TEXFILE"
    exit 0
fi

for img in $IMAGE_FILES; do
    ext="${img##*.}"
    base="${img%.*}"
    src_path="$SOURCE_DIR/$img"
    out_path="$OUTPUT_DIR/${base}.png"

    # 既にpng変換済みならスキップ（ソースより新しい場合）
    if [ -f "$out_path" ] && [ "$out_path" -nt "$src_path" ] 2>/dev/null; then
        echo "  skip (up-to-date): $img"
        continue
    fi

    case "$ext" in
        eps)
            if [ -f "$src_path" ]; then
                echo "  convert eps->png: $img"
                gs -dBATCH -dNOPAUSE -dQUIET -dEPSCrop -sDEVICE=png16m -r200 \
                   -sOutputFile="$out_path" "$src_path"
                trim_png "$out_path"
            else
                echo "  WARNING: $src_path not found" >&2
            fi
            ;;
        pdf)
            if [ -f "$src_path" ]; then
                echo "  convert pdf->png: $img"
                gs -dBATCH -dNOPAUSE -dQUIET -sDEVICE=png16m -r200 \
                   -dUseCropBox \
                   -dFirstPage=1 -dLastPage=1 \
                   -sOutputFile="$out_path" "$src_path"
                trim_png "$out_path"
            else
                echo "  WARNING: $src_path not found" >&2
            fi
            ;;
        jpg|jpeg)
            if [ -f "$src_path" ]; then
                echo "  copy jpg: $img"
                cp "$src_path" "$OUTPUT_DIR/$img"
            else
                echo "  WARNING: $src_path not found" >&2
            fi
            ;;
        png)
            if [ -f "$src_path" ]; then
                echo "  copy png: $img"
                cp "$src_path" "$out_path"
            else
                echo "  WARNING: $src_path not found" >&2
            fi
            ;;
        *)
            echo "  WARNING: unknown image format: $img" >&2
            ;;
    esac
done

echo "  convert_images: done ($OUTPUT_DIR)"
