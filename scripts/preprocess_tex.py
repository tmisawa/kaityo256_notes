#!/usr/bin/env python3
"""
preprocess_tex.py - Pandoc前処理スクリプト

複数画像を含むfigure環境をプレースホルダーに置換する。
対応するHTMLはJSONファイルに保存し、postprocess.pyで復元する。
単一画像figureはPandocに任せるためそのまま残す。
元のtexファイルは変更せず、前処理結果を出力ファイルに書く。

Usage: python3 preprocess_tex.py input.tex output.tex
  output.tex と同じディレクトリに output_figures.json が出力される
"""

import json
import os
import re
import sys


def extract_figures(tex):
    """figure環境を抽出し、(start, end, full_match, inner) のリストを返す"""
    figures = []
    pattern = re.compile(
        r'\\begin\{figure\*?\}.*?\n(.*?)\\end\{figure\*?\}',
        re.DOTALL
    )
    for m in pattern.finditer(tex):
        figures.append((m.start(), m.end(), m.group(0), m.group(1)))
    return figures


def count_includegraphics(content):
    return len(re.findall(r'\\includegraphics', content))


def parse_includegraphics(content):
    """\\includegraphics からファイル名とwidthを抽出"""
    images = []
    pattern = re.compile(
        r'\\includegraphics\s*'
        r'(?:\[([^\]]*)\])?\s*'
        r'\{([^}]+)\}'
    )
    for m in pattern.finditer(content):
        opts = m.group(1) or ""
        filename = m.group(2)
        width_match = re.search(r'width\s*=\s*([^\s,\]]+)', opts)
        width = width_match.group(1) if width_match else None
        images.append((filename, width))
    return images


def parse_caption(content):
    """\\caption{...} のテキストを抽出（ネストした括弧に対応）"""
    match = re.search(r'\\caption\s*\{', content)
    if not match:
        return ""
    start = match.end()
    depth = 1
    i = start
    while i < len(content) and depth > 0:
        if content[i] == '{':
            depth += 1
        elif content[i] == '}':
            depth -= 1
        i += 1
    caption_text = content[start:i - 1].strip()
    caption_text = re.sub(r'\s+', ' ', caption_text)
    return caption_text


def parse_label(content):
    match = re.search(r'\\label\{([^}]+)\}', content)
    return match.group(1) if match else ""


def convert_width(width_str):
    """LaTeXのwidth指定をCSS percentに変換"""
    if not width_str:
        return ""
    m = re.match(r'([0-9.]+)\s*\\linewidth', width_str)
    if m:
        pct = int(float(m.group(1)) * 100)
        return f"{pct}%"
    m = re.match(r'([0-9.]+)\s*cm', width_str)
    if m:
        cm = float(m.group(1))
        pct = min(100, int(cm / 15.0 * 100))
        return f"{pct}%"
    return ""


def convert_image_extension(filename):
    filename = re.sub(r'\.eps$', '.png', filename)
    filename = re.sub(r'\.pdf$', '.png', filename)
    return filename


def caption_tex_to_html(caption):
    """キャプション内のLaTeXをHTML/MathJax形式に変換"""
    # $...$ -> \(...\)
    caption = re.sub(r'\$([^$]+)\$', r'\\(\1\\)', caption)
    # \textbf{...} -> <strong>...</strong>
    caption = re.sub(r'\\textbf\{([^}]+)\}', r'<strong>\1</strong>', caption)
    # \textit{...} -> <em>...</em>
    caption = re.sub(r'\\textit\{([^}]+)\}', r'<em>\1</em>', caption)
    return caption


def compute_flex_basis(images):
    """画像のwidth指定からflex-basisを計算する。
    LaTeXでのlinewidth比率をそのまま使い、gap分を考慮して割り当てる。"""
    widths = []
    for _, width_str in images:
        if not width_str:
            widths.append(None)
            continue
        m = re.match(r'([0-9.]+)\s*\\linewidth', width_str)
        if m:
            widths.append(float(m.group(1)))
        else:
            m2 = re.match(r'([0-9.]+)\s*cm', width_str)
            if m2:
                widths.append(float(m2.group(1)) / 15.0)
            else:
                widths.append(None)

    total = sum(w for w in widths if w is not None)
    if total <= 0:
        # 均等分割
        n = len(images)
        return [f"{int(100 / n)}%" for _ in images]

    # 合計に対する比率で配分（コンテナ全体を使い切る）
    result = []
    for w in widths:
        if w is not None:
            pct = int(w / total * 100)
            result.append(f"{pct}%")
        else:
            result.append(f"{int(100 / len(images))}%")
    return result


def make_multi_figure_html(images, caption, label, fig_num):
    """複数画像figureのHTMLを生成"""
    lines = []
    id_attr = f' id="{label}"' if label else ''
    lines.append(f'<figure class="multi-image"{id_attr}>')
    lines.append('  <div class="image-row">')
    # 幅指定は画像間の相対比を保ったまま正規化する（合計100%）
    width_list = compute_flex_basis(images)
    for (filename, _), width_css in zip(images, width_list):
        png_name = convert_image_extension(filename)
        style_attr = f' style="width:{width_css}"' if width_css else ""
        lines.append(f'    <img src="images/{png_name}"{style_attr}>')
    lines.append('  </div>')
    if caption:
        caption_html = caption_tex_to_html(caption)
        lines.append(f'  <figcaption>図{fig_num}: {caption_html}</figcaption>')
    lines.append('</figure>')
    return '\n'.join(lines)


def fix_eqnarray(tex_content):
    """eqnarray環境の &=& を aligned互換の &= に変換する。
    Pandocは eqnarray を aligned に変換するが、&=& の3列形式が残ると
    = の左右に余分なスペースが入る問題を修正する。"""
    def fix_eqnarray_body(m):
        body = m.group(1)
        # &=& -> &= (右側の & を除去)
        # &\sim& 等の他の関係演算子も対応
        body = re.sub(r'&\s*(=|\\sim|\\approx|\\equiv|\\le|\\ge|\\neq)\s*&', r'&\1 ', body)
        return f'\\begin{{eqnarray}}{body}\\end{{eqnarray}}'
    return re.sub(
        r'\\begin\{eqnarray\}(.*?)\\end\{eqnarray\}',
        fix_eqnarray_body,
        tex_content,
        flags=re.DOTALL
    )


def preprocess(tex_content):
    """メイン前処理。複数画像figureをプレースホルダーに置換し、HTMLをJSONで保存"""
    # eqnarray の &=& 修正
    tex_content = fix_eqnarray(tex_content)

    figures = extract_figures(tex_content)

    fig_num = 0
    replacements = []
    figure_htmls = {}  # placeholder_id -> html

    for start, end, full_match, inner in figures:
        n_images = count_includegraphics(inner)
        fig_num += 1

        if n_images >= 2:
            images = parse_includegraphics(inner)
            caption = parse_caption(inner)
            label = parse_label(inner)
            html = make_multi_figure_html(images, caption, label, fig_num)

            placeholder_id = f"MULTIFIG_PLACEHOLDER_{fig_num:03d}"
            figure_htmls[placeholder_id] = html

            # Pandocが無視するコメント行としてプレースホルダーを埋め込む
            # Pandocは % コメントを無視するので、代わりにテキストとして埋め込む
            replacement = f'\n\n{placeholder_id}\n\n'
            replacements.append((start, end, replacement))

    # 後ろから置換
    result = tex_content
    for start, end, replacement in reversed(replacements):
        result = result[:start] + replacement + result[end:]

    return result, figure_htmls


def main():
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} input.tex output.tex", file=sys.stderr)
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2]

    with open(input_path, 'r', encoding='utf-8') as f:
        tex = f.read()

    result, figure_htmls = preprocess(tex)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(result)

    # figure HTMLをJSONで保存
    json_path = os.path.splitext(output_path)[0] + '_figures.json'
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(figure_htmls, f, ensure_ascii=False, indent=2)

    if figure_htmls:
        print(f"  preprocess: {len(figure_htmls)} multi-image figures extracted")


if __name__ == '__main__':
    main()
