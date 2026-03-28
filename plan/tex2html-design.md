# tex to html 変換システム設計書

## 背景

- このリポジトリには8つのtexファイル（物理学の覚書）がある
- 2024年5月にSphinx+rstで`cluster`のみ変換を試みたが、複数画像のfigure環境でキャプションとレイアウトの整合がとれず中断
- 今回はPandocベースで全ファイルをHTMLに変換し、GitHub Pagesで公開することを目指す

## 方針

**Pandoc + Python前処理/後処理 + MathJax**

- tex → html を直接変換（rst等の中間形式は使わない）
- 数式はMathJaxでレンダリング（LaTeX数式の書き換え不要）
- Pandocが苦手な部分（複数画像figure、citation、相互参照）はPython前処理・後処理で補完
- Pandocには「本文テキスト + 数式 + 単一画像figure」の変換だけを任せる
- eps/pdf画像はpngに変換してブラウザ表示可能にする

## 変換対象

| ディレクトリ | ファイル | 行数 | 図 | 数式行 | 備考 |
|---|---|---|---|---|---|
| cluster | cluster.tex | 441 | 11 | 71 | 複数画像figure×3 |
| cnt | cntnote.tex | 382 | 6 | 90 | 複数画像figure×1 |
| lsw | lswnote.tex | 435 | 4 | 69 | 複数画像figure×1 |
| mermin | mermin.tex | 581 | 0 | 105 | 図なし |
| metropolis | metropolis.tex | 156 | 3 | 19 | bb指定あり |
| prob | prob.tex | 235 | 1 | 75 | |
| rotation | rotation.tex | 233 | 1 | 36 | |
| k-bubble | k-bubble.tex | 365 | 9 | 36 | twocolumn, 独自スタイル, figure* (後段で対応) |

図の形式: eps（大半）、pdf、jpg が混在

初期フェーズの対象は上位7ファイル。`k-bubble` は独自スタイル（`jsarticle` + `twocolumn` + `kotaibutsuri.sty` + `figure*`）のため、後段で個別対応する。

## ディレクトリ構成

```
kaityo256_notes/
├── scripts/
│   ├── build.sh              # メインビルドスクリプト
│   ├── convert_images.sh     # eps/pdf → png 変換
│   ├── preprocess_tex.py     # Pandoc前処理（複数画像figure → raw HTML）
│   ├── postprocess.py        # Pandoc後処理（citation・ref補正）
│   └── fiximage.lua          # Luaフィルタ（単一画像の拡張子・パス変換のみ）
├── templates/
│   └── note.html             # 共通HTMLテンプレート
├── css/
│   └── style.css             # 共通スタイルシート
├── docs/                     # 出力先 (GitHub Pages)
│   ├── index.html            # 目次ページ
│   ├── cluster/
│   │   ├── index.html
│   │   └── images/           # 変換済みpng
│   ├── cnt/
│   ├── ...各ディレクトリ
│   └── css/style.css
├── cluster/
│   ├── cluster.tex           # 元ファイル (変更なし)
│   ├── *.eps
│   ...
```

## Pandoc単体での変換で確認された問題

Pandoc 2.19.2 で実際に検証した結果:

1. **複数画像figure**: ASTに`Figure`ノードが0個。1枚目だけキャプション付き`Image`になり、2枚目以降は裸の`Image`としてキャプションもラベルも消失する
2. **citation**: `\cite{key}` → `<span class="citation" data-cites="key"></span>` と中身が空になる
3. **参考文献**: `<div class="thebibliography">` に全`\bibitem`がベタ書き、個別idなし
4. **\ref**: 複数画像figureのラベルが消失するため、`href="#fig_single"` のリンク先が存在しない
5. **画像形式**: `<embed src="sw00.eps">` のようにeps参照がそのまま残る

## コンポーネント設計

### 1. 前処理 (`scripts/preprocess_tex.py`)

Pandocに渡す前にtexファイルを書き換える。**元のtexファイルは変更せず、一時ファイルに出力する。**

#### 1a. 複数画像figure → raw HTMLブロック

Pandocでは複数画像figureの情報が失われるため、前処理でraw HTMLに直接変換する。

**入力（元のtex）:**
```tex
\begin{figure}
  \begin{center}
    \includegraphics[width=0.24\linewidth]{single15.eps}
    \includegraphics[width=0.24\linewidth]{single30.eps}
    \includegraphics[width=0.24\linewidth]{single45.eps}
    \includegraphics[width=0.24\linewidth]{single60.eps}
  \end{center}
  \caption{Single-Spin-Flipによる時間発展。左から150MCs, 300MCs, 450MCs, 600MCs後の状態。
  }\label{fig_single}
\end{figure}
```

**出力（前処理後）:**
```html
\begin{rawhtml}
<figure class="multi-image" id="fig_single">
  <div class="image-row">
    <img src="images/single15.png" style="width:24%">
    <img src="images/single30.png" style="width:24%">
    <img src="images/single45.png" style="width:24%">
    <img src="images/single60.png" style="width:24%">
  </div>
  <figcaption>図2: Single-Spin-Flipによる時間発展。左から150MCs, 300MCs, 450MCs, 600MCs後の状態。</figcaption>
</figure>
\end{rawhtml}
```

Pandocは `\begin{rawhtml}...\end{rawhtml}` をHTMLとしてそのまま出力に含める（`-f latex+raw_html`）。

**処理の詳細:**
- figure環境内の `\includegraphics` が2つ以上 → 複数画像figureと判定
- `\includegraphics` が1つだけ → そのまま残す（Pandocが正しく処理できる）
- 画像拡張子を `.png` に統一、パスに `images/` プレフィックスを付与
- `width=0.24\linewidth` → `style="width:24%"` に変換
- `\caption{...}` のテキストを抽出して `<figcaption>` に
- `\label{...}` のラベルを `id` 属性に
- 図番号は出現順に連番で自動付与（「図1:」「図2:」...）
- キャプション内の `$...$` を MathJax形式 `\(...\)` に変換

#### 1b. 単一画像figureの画像パス修正

単一画像figureはPandocに任せるが、拡張子とパスの修正が必要。これはLuaフィルタ（後述）で対応するため、前処理では何もしない。

### 2. 画像変換 (`scripts/convert_images.sh`)

**変換対象:** texファイル内の `\includegraphics` で参照されるファイルのみ。本文PDF等は対象外。

- eps → png: Ghostscript (`gs`) で高解像度変換
- pdf (図のみ) → png: Ghostscript で1ページ目を変換
- jpg: そのままコピー
- 出力先: `docs/<dirname>/images/`

```bash
# eps → png
gs -dBATCH -dNOPAUSE -sDEVICE=png16m -r200 -sOutputFile=out.png in.eps

# pdf (図) → png
gs -dBATCH -dNOPAUSE -sDEVICE=png16m -r200 -dFirstPage=1 -dLastPage=1 \
   -sOutputFile=out.png in.pdf
```

対象ファイルの特定方法:
```bash
grep -oP '\\includegraphics\[.*?\]\{(.+?)\}' file.tex
```

### 3. Luaフィルタ (`scripts/fiximage.lua`)

**役割を限定:** 単一画像figureの拡張子・パス変換のみを担当する。複数画像figureの処理は前処理で完了済み。

処理内容:
- `Image` 要素の `src` を検出
- `.eps` / `.pdf` → `.png` に拡張子変換
- パスに `images/` プレフィックスを付与
- `bb` オプション等の不要な属性を除去

### 4. 後処理 (`scripts/postprocess.py`)

Pandocが生成したHTMLを修正する。**1つのスクリプトに統合。**

#### 4a. citation修正

- 元texの `thebibliography` / `\bibitem{key}` を解析して参照キー → 番号の対応表を作成
- HTML内の空 `<span class="citation" data-cites="key"></span>` を `<a href="#ref-key">[n]</a>` に置換
- 参考文献ブロック内の各エントリに `id="ref-key"` を付与
- 引用と参考文献の双方向リンクを実現

#### 4b. 相互参照(\ref)修正

- HTML内の全 `href="#..."` リンクを収集
- 全 `id="..."` アンカーを収集
- リンク先がないものを検出:
  - 複数画像figureの場合: 前処理で `id` を付与済みなので通常は問題なし
  - 数式の `\label`: Pandocが数式内の `\label` をアンカーに変換しないケースがある → 数式ブロック直前に `<span id="eq_xxx"></span>` を挿入
  - セクション: Pandocの `--number-sections` が生成するidと `\ref` のラベルの対応を補完

#### 4c. 図番号の整合性確認

- 前処理で付与した複数画像figureの番号と、Pandocが生成した単一画像figureの番号が重複・欠番しないことを確認
- 必要に応じて単一画像figureの `<figcaption>` にも番号を付与

### 5. HTMLテンプレート (`templates/note.html`)

```html
<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>$title$</title>
  <link rel="stylesheet" href="../css/style.css">
  <script>
    MathJax = {
      tex: {
        macros: {
          diff: ["{\\mathrm d}", 0],
          ave: ["\\left\\langle #1 \\right\\rangle", 1],
          v: ["{\\bf #1}", 1],
          dH: ["\\displaystyle \\frac{\\partial H}{\\partial #1}", 1],
          e: ["{\\mathrm e}", 0],
          hr: ["\\hat{\\rho}", 0]
        },
        tags: 'ams'
      }
    };
  </script>
  <script id="MathJax-script" async
    src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
</head>
<body>
  <nav><a href="../index.html">← 目次に戻る</a></nav>
  <article>
    $body$
  </article>
</body>
</html>
```

ポイント:
- MathJax設定内で全カスタムマクロを定義 → texファイル側の変更不要
- `tags: 'ams'` で数式番号のサポート
- 日本語対応 (`lang="ja"`)
- レスポンシブ対応 (`viewport`)

### 6. CSS (`css/style.css`)

```css
/* 本文 */
article {
  max-width: 800px;
  margin: 0 auto;
  padding: 1em;
  line-height: 1.8;
  font-family: "Hiragino Kaku Gothic ProN", "Noto Sans JP", sans-serif;
}

/* 横並び図 */
.multi-image .image-row {
  display: flex;
  justify-content: center;
  gap: 8px;
  flex-wrap: wrap;
}

.multi-image .image-row img {
  max-width: 100%;
  height: auto;
}

/* 図キャプション */
figcaption {
  text-align: center;
  font-size: 0.9em;
  margin-top: 0.5em;
  color: #555;
}

/* 参考文献 */
.references {
  font-size: 0.9em;
  padding-left: 2em;
}

/* ナビゲーション */
nav {
  padding: 0.5em 1em;
  border-bottom: 1px solid #ddd;
}
```

### 7. ビルドスクリプト (`scripts/build.sh`)

```bash
#!/bin/bash
set -euo pipefail

BASEDIR="$(cd "$(dirname "$0")/.." && pwd)"
TARGETS="cluster cnt lsw mermin metropolis prob rotation"

for dir in $TARGETS; do
  echo "=== Building $dir ==="

  # texファイル名を特定
  texfile=$(ls "$BASEDIR/$dir"/*.tex | head -1)
  name=$(basename "$texfile" .tex)

  # 出力ディレクトリ準備
  mkdir -p "$BASEDIR/docs/$dir/images"

  # 1. 画像変換（includegraphicsで参照されるファイルのみ）
  bash "$BASEDIR/scripts/convert_images.sh" "$BASEDIR/$dir" "$BASEDIR/docs/$dir/images"

  # 2. 前処理
  python3 "$BASEDIR/scripts/preprocess_tex.py" "$texfile" "/tmp/${name}_preprocessed.tex"

  # 3. Pandocで変換
  cd "$BASEDIR/$dir"
  pandoc "/tmp/${name}_preprocessed.tex" \
    --from latex+raw_html \
    --to html5 \
    --template "$BASEDIR/templates/note.html" \
    --lua-filter "$BASEDIR/scripts/fiximage.lua" \
    --mathjax \
    --number-sections \
    -o "$BASEDIR/docs/$dir/index.html"

  # 4. 後処理
  python3 "$BASEDIR/scripts/postprocess.py" \
    "$BASEDIR/docs/$dir/index.html" \
    "$texfile"

  echo "  -> docs/$dir/index.html"
done

# 5. 目次ページ生成
python3 "$BASEDIR/scripts/generate_index.py" "$BASEDIR/docs"
echo "=== Done ==="
```

### 8. GitHub Pages

- `docs/` フォルダをGitHub Pagesのソースに設定（Settings → Pages → Source: Deploy from a branch, Branch: main, Folder: /docs）
- ビルド済みHTMLをコミットするだけで公開される
- 将来的にはGitHub Actionsで `build.sh` を自動実行することも可能

## カスタムマクロ一覧

texファイルで使われているカスタムマクロ。MathJaxの設定で定義することで対応する。

| マクロ | 定義 | 使用ファイル |
|---|---|---|
| `\diff` | `\mathrm{d}` | cnt, metropolis, lsw, prob, rotation, k-bubble |
| `\ave{x}` | `\left\langle x \right\rangle` | cluster, lsw, metropolis, mermin |
| `\v{x}` | `{\bf x}` | mermin, rotation, lsw |
| `\dH{x}` | `\frac{\partial H}{\partial x}` | lsw |
| `\e` | `\mathrm{e}` | lsw |
| `\hr` | `\hat{\rho}` | mermin |

## k-bubble の特殊対応（Step 5）

`k-bubble` は他の7ファイルと性格が異なる:

- `jsarticle` + `twocolumn` + 独自スタイル (`kotaibutsuri.sty`)
- `figure*` 環境（二段組での全幅図）
- 独自のセクション番号書式（`\S 1` 形式）
- 画像に jpg を含む

方針: 7ファイルのパイプラインが安定した後に、前処理スクリプトに `k-bubble` 固有のハンドリングを追加する。

## 実装ステップ

| ステップ | 内容 | 確認ポイント |
|---|---|---|
| Step 1 | `mermin`（図なし・数式多）で基本パイプライン構築 | テンプレート、MathJax数式、セクション番号、脚注の変換品質 |
| Step 2 | `mermin` で後処理開発 | citation・参考文献リンクの動作確認 |
| Step 3 | `cluster`（複数図あり）で前処理開発 | 横並び図+キャプション+図番号の再現 |
| Step 4 | `cluster` で画像変換・Luaフィルタ開発 | eps→png変換、単一画像figureのパス修正 |
| Step 5 | 残り5ファイルに展開、全体テスト | 全ファイルの一貫性確認 |
| Step 6 | index.html・CSS調整・GitHub Pages設定 | 公開確認 |
| Step 7 | `k-bubble` 対応 | 二段組・特殊スタイルの処理 |

## 受け入れ基準

各ファイルのビルド後に自動検証する:

- 未解決内部リンク（`href="#..."` でリンク先idが存在しない）が 0 件
- 空の `<span class="citation">` が 0 件
- HTML内のローカル画像参照に `.eps` / `.pdf` 拡張子が残っていない
- 複数画像figureの件数が期待値と一致
  - `cluster`: 3件
  - `cnt`: 1件
  - `lsw`: 1件
- 全画像ファイルが `docs/<dir>/images/` に存在する
