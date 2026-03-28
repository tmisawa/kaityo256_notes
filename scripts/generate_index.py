#!/usr/bin/env python3
"""
generate_index.py - 目次ページ (docs/index.html) を生成する

Usage: python3 generate_index.py <docs_dir>
"""

import os
import re
import sys


# 各ディレクトリのtexファイルからタイトルを抽出するための対応表
TARGETS = [
    ("cluster", "cluster.tex"),
    ("cnt", "cntnote.tex"),
    ("lsw", "lswnote.tex"),
    ("mermin", "mermin.tex"),
    ("metropolis", "metropolis.tex"),
    ("prob", "prob.tex"),
    ("rotation", "rotation.tex"),
]


def extract_title_from_html(html_path):
    """生成済みHTMLの<title>からタイトルを取得"""
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            content = f.read()
        m = re.search(r'<title>([^<]+)</title>', content)
        if m:
            return m.group(1).strip()
    except FileNotFoundError:
        pass
    return None


def extract_title_from_tex(tex_path):
    """texファイルの\\titleからタイトルを取得"""
    try:
        with open(tex_path, 'r', encoding='utf-8') as f:
            content = f.read()
        m = re.search(r'\\title\{([^}]+)\}', content)
        if m:
            return m.group(1).strip()
    except FileNotFoundError:
        pass
    return None


def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <docs_dir>", file=sys.stderr)
        sys.exit(1)

    docs_dir = sys.argv[1]
    basedir = os.path.dirname(docs_dir)

    entries = []
    for dirname, texfile in TARGETS:
        html_path = os.path.join(docs_dir, dirname, "index.html")
        tex_path = os.path.join(basedir, dirname, texfile)

        title = extract_title_from_html(html_path)
        if not title:
            title = extract_title_from_tex(tex_path)
        if not title:
            title = dirname

        if os.path.exists(html_path):
            entries.append((dirname, title))

    html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Notes</title>
  <link rel="stylesheet" href="css/style.css">
</head>
<body>
  <article>
    <h1>Notes</h1>
    <ul class="index-list">
"""
    for dirname, title in entries:
        html += f'      <li><a href="{dirname}/index.html">{title}</a></li>\n'

    html += """    </ul>
  </article>
</body>
</html>
"""

    index_path = os.path.join(docs_dir, "index.html")
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"  generated: {index_path}")


if __name__ == '__main__':
    main()
