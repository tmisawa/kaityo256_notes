#!/usr/bin/env python3
"""
postprocess.py - Pandoc後処理スクリプト

Pandocが生成したHTMLを修正する:
0. プレースホルダー復元: preprocess_tex.pyが埋め込んだプレースホルダーをHTMLに置換
1. citation修正: 空の<span class="citation">を[n]リンクに置換
2. bibliography修正: 各bibitemにid付与、双方向リンク
3. 相互参照(\ref)修正: 未解決アンカーの補完
4. 図番号の整合性確認

Usage: python3 postprocess.py output.html original.tex [figures.json]
"""

import json
import os
import re
import sys


def restore_figure_placeholders(html, figure_htmls):
    """プレースホルダーをHTMLに置換"""
    for placeholder_id, figure_html in figure_htmls.items():
        # Pandocがプレースホルダーを<p>で囲んでいる可能性がある
        patterns = [
            f'<p>{placeholder_id}</p>',
            placeholder_id,
        ]
        for pat in patterns:
            if pat in html:
                html = html.replace(pat, figure_html, 1)
                break
    return html


def parse_bibkeys_from_tex(tex_content):
    """texファイルから \\bibitem{key} を解析して (key, 番号) の対応表を作る"""
    keys = []
    for m in re.finditer(r'\\bibitem\{([^}]+)\}', tex_content):
        keys.append(m.group(1))
    return {key: i + 1 for i, key in enumerate(keys)}


def fix_citations(html, bibkey_map):
    """空の<span class="citation" data-cites="key"></span>を[n]リンクに置換"""
    def replace_citation(m):
        keys_str = m.group(1)
        if not keys_str:
            return m.group(0)
        keys = keys_str.split()
        links = []
        for key in keys:
            num = bibkey_map.get(key)
            if num is not None:
                links.append(f'<a href="#ref-{key}">[{num}]</a>')
            else:
                links.append(f'[{key}]')
        return ''.join(links)

    pattern = re.compile(
        r'<span\s+class="citation"\s+data-cites="([^"]*)"[^>]*>\s*</span>'
    )
    return pattern.sub(replace_citation, html)


def extract_bib_entries(tex_content):
    """texから各bibitemのキーとテキストを抽出"""
    bib_match = re.search(
        r'\\begin\{thebibliography\}\{[^}]*\}(.*?)\\end\{thebibliography\}',
        tex_content, re.DOTALL
    )
    if not bib_match:
        return []

    bib_body = bib_match.group(1)
    entries = []
    parts = re.split(r'\\bibitem\{([^}]+)\}', bib_body)
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        text = parts[i + 1].strip() if i + 1 < len(parts) else ""
        entries.append((key, text))
    return entries


def bib_text_to_html(text):
    """参考文献テキスト中のLaTeXコマンドをHTMLに変換"""
    text = re.sub(r'\\textbf\{([^}]+)\}', r'<strong>\1</strong>', text)
    text = re.sub(r'\\textit\{([^}]+)\}', r'<em>\1</em>', text)
    text = re.sub(r'\\url\{([^}]+)\}', r'<a href="\1">\1</a>', text)
    text = re.sub(r'\$([^$]+)\$', r'\\(\1\\)', text)
    text = text.replace('\\~', '~')
    text = text.replace('\\_', '_')
    text = text.replace('\\%', '%')
    text = text.replace('\\&', '&amp;')
    text = text.replace('\\\\', '<br>')
    text = re.sub(r'\s+', ' ', text)
    # 裸のURLをリンク化（既存タグ内は除外）
    parts = re.split(r'(<[^>]+>)', text)
    for i, part in enumerate(parts):
        if part.startswith('<') and part.endswith('>'):
            continue
        parts[i] = re.sub(
            r'(https?://[^\s<]+)',
            r'<a href="\1">\1</a>',
            part
        )
    text = ''.join(parts)
    return text.strip()


def sanitize_math_spans(html):
    """数式span内の \label/\nonumber を正規化し、HTMLタグ混入を除去する"""
    def normalize_display(html_text):
        pattern = re.compile(
            r'(?P<tag><span\b[^>]*class="math display"[^>]*>)'
            r'\\\[(?P<body>.*?)\\\]</span>',
            re.DOTALL
        )

        def repl(m):
            tag = m.group('tag')
            body = m.group('body')
            labels = []

            for lid in re.findall(r'<span id="([^"]+)"></span>', body):
                if lid not in labels:
                    labels.append(lid)
            body = re.sub(r'<span id="[^"]+"></span>', '', body)

            for lid in re.findall(r'\\label\s*\{([^}]+)\}', body):
                if lid not in labels:
                    labels.append(lid)
            body = re.sub(r'\\label\s*\{[^}]+\}', '', body)
            body = re.sub(r'\\(?:nonumber|notag)\b', '', body)

            prefixes = []
            if labels and ' id="' not in tag:
                tag = tag[:-1] + f' id="{labels[0]}">'
                for lid in labels[1:]:
                    prefixes.append(f'<span id="{lid}"></span>')
            elif labels:
                for lid in labels:
                    prefixes.append(f'<span id="{lid}"></span>')

            return ''.join(prefixes) + f'{tag}\\[{body}\\]</span>'

        return pattern.sub(repl, html_text)

    def normalize_inline(html_text):
        pattern = re.compile(
            r'(?P<tag><span\b[^>]*class="math inline"[^>]*>)'
            r'\\\((?P<body>.*?)\\\)</span>',
            re.DOTALL
        )

        def repl(m):
            tag = m.group('tag')
            body = m.group('body')
            labels = []

            for lid in re.findall(r'<span id="([^"]+)"></span>', body):
                if lid not in labels:
                    labels.append(lid)
            body = re.sub(r'<span id="[^"]+"></span>', '', body)

            for lid in re.findall(r'\\label\s*\{([^}]+)\}', body):
                if lid not in labels:
                    labels.append(lid)
            body = re.sub(r'\\label\s*\{[^}]+\}', '', body)
            body = re.sub(r'\\(?:nonumber|notag)\b', '', body)

            prefixes = []
            if labels and ' id="' not in tag:
                tag = tag[:-1] + f' id="{labels[0]}">'
                for lid in labels[1:]:
                    prefixes.append(f'<span id="{lid}"></span>')
            elif labels:
                for lid in labels:
                    prefixes.append(f'<span id="{lid}"></span>')

            return ''.join(prefixes) + f'{tag}\\({body}\\)</span>'

        return pattern.sub(repl, html_text)

    html = normalize_display(html)
    html = normalize_inline(html)
    return html


def inject_label_anchors(html):
    """HTML内に残った \\label{...} を id アンカーへ変換する"""
    html = sanitize_math_spans(html)
    return re.sub(
        r'\\label\{([^}]+)\}',
        lambda m: f'<span id="{m.group(1)}"></span>',
        html
    )


def fix_bibliography(html, tex_content, bibkey_map):
    """thebibliographyブロックを元texのbibitem情報を使って再構成"""
    bib_match = re.search(
        r'<div class="thebibliography">.*?</div>',
        html, re.DOTALL
    )
    if not bib_match:
        return html

    bib_entries = extract_bib_entries(tex_content)
    if not bib_entries:
        return html

    new_bib_lines = ['<div class="thebibliography">', '<h2>参考文献</h2>', '<ol>']
    for key, text in bib_entries:
        num = bibkey_map.get(key, '?')
        text_html = bib_text_to_html(text)
        new_bib_lines.append(f'  <li id="ref-{key}" value="{num}">{text_html}</li>')
    new_bib_lines.append('</ol>')
    new_bib_lines.append('</div>')
    new_bib = '\n'.join(new_bib_lines)

    return html[:bib_match.start()] + new_bib + html[bib_match.end():]


def fix_refs(html):
    """未解決の内部リンクを検出し、可能な範囲で補完する"""
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    hrefs = re.findall(r'href="#([^"]+)"', html)

    for ref_id in set(hrefs):
        if ref_id in ids:
            continue
        if ref_id.startswith('fn'):
            continue
        # 数式ブロックの近くにアンカーを挿入
        if ref_id.startswith('eq_'):
            label_escaped = re.escape(ref_id)
            math_pattern = re.compile(
                r'(<span class="math display">[^<]*?)'
                + r'\\\\label\\\{' + label_escaped + r'\\\}'
            )
            match = math_pattern.search(html)
            if match:
                anchor = f'<span id="{ref_id}"></span>'
                html = html[:match.start()] + anchor + html[match.start():]

    return html


def fix_figure_numbers(html):
    """全figcaptionに図番号を付与（出現順に連番）"""
    all_figcaptions = list(re.finditer(
        r'(<figcaption[^>]*>)(.*?)(</figcaption>)',
        html, re.DOTALL
    ))

    fig_num = 0
    result = html
    offset = 0
    for m in all_figcaptions:
        fig_num += 1
        start = m.start(2) + offset
        end = m.end(2) + offset
        caption_text = result[start:end]
        if re.match(r'図\d+:', caption_text.strip()):
            continue
        new_caption = f'図{fig_num}: {caption_text}'
        result = result[:start] + new_caption + result[end:]
        offset += len(new_caption) - len(caption_text)

    return result


def validate(html):
    """受け入れ基準をチェック"""
    errors = []

    empty_citations = re.findall(
        r'<span\s+class="citation"[^>]*>\s*</span>', html
    )
    if empty_citations:
        errors.append(f"空のcitationが{len(empty_citations)}件残っています")

    eps_refs = re.findall(r'(?:src|href)="[^"]*\.eps"', html)
    pdf_img_refs = re.findall(r'<img[^>]*src="[^"]*\.pdf"', html)
    if eps_refs:
        errors.append(f".eps参照が{len(eps_refs)}件残っています: {eps_refs[:3]}")
    if pdf_img_refs:
        errors.append(f".pdf画像参照が{len(pdf_img_refs)}件残っています")

    # プレースホルダー残留チェック
    placeholders = re.findall(r'MULTIFIG_PLACEHOLDER_\d+', html)
    if placeholders:
        errors.append(f"プレースホルダーが{len(placeholders)}件残っています: {placeholders}")

    # 数式span内の残留TeX命令・HTML混入チェック
    math_spans = []
    math_spans += re.findall(
        r'<span\b[^>]*class="math display"[^>]*>\\+\[(.*?)\\+\]</span>',
        html, re.DOTALL
    )
    math_spans += re.findall(
        r'<span\b[^>]*class="math inline"[^>]*>\\+\((.*?)\\+\)</span>',
        html, re.DOTALL
    )
    math_label_left = sum(len(re.findall(r'\\label\s*\{[^}]+\}', s)) for s in math_spans)
    math_nonumber_left = sum(len(re.findall(r'\\(?:nonumber|notag)\b', s)) for s in math_spans)
    math_html_tag_left = sum(len(re.findall(r'<(?!br\b)[^>]+>', s)) for s in math_spans)
    if math_label_left:
        errors.append(f"数式内の\\\\labelが{math_label_left}件残っています")
    if math_nonumber_left:
        errors.append(f"数式内の\\\\nonumber/\\\\notagが{math_nonumber_left}件残っています")
    if math_html_tag_left:
        errors.append(f"数式span内にHTMLタグが{math_html_tag_left}件残っています")

    return errors


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} output.html original.tex [figures.json]",
              file=sys.stderr)
        sys.exit(1)

    html_path = sys.argv[1]
    tex_path = sys.argv[2]
    json_path = sys.argv[3] if len(sys.argv) > 3 else None

    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()
    with open(tex_path, 'r', encoding='utf-8') as f:
        tex = f.read()

    # 0. プレースホルダー復元
    figure_htmls = {}
    if json_path and os.path.exists(json_path):
        with open(json_path, 'r', encoding='utf-8') as f:
            figure_htmls = json.load(f)
    html = restore_figure_placeholders(html, figure_htmls)

    # 1. bibkey対応表を構築
    bibkey_map = parse_bibkeys_from_tex(tex)

    # 2. citation修正
    html = fix_citations(html, bibkey_map)

    # 3. bibliography修正
    if bibkey_map:
        html = fix_bibliography(html, tex, bibkey_map)

    # 4. 数式ラベル等のアンカー補完
    html = inject_label_anchors(html)

    # 5. 相互参照修正
    html = fix_refs(html)

    # 6. 図番号の整合性
    html = fix_figure_numbers(html)

    # 7. 検証
    errors = validate(html)
    if errors:
        for e in errors:
            print(f"  WARNING: {e}", file=sys.stderr)

    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)

    multi_fig_count = html.count('class="multi-image"')
    print(f"  postprocess: done ({len(bibkey_map)} bibkeys, {multi_fig_count} multi-figs)")


if __name__ == '__main__':
    main()
