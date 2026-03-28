# 本家向けPR準備 Plan（HTML化反映）

## 目的
- TeX→HTML変換基盤の修正と `docs` 生成物を、本家リポジトリへ安全にPRする。
- レビューで見たい情報（変更点・検証結果・既知制約）を最初から揃える。

## PRの基本方針
- 変更は「ロジック修正」と「生成物更新」を分けて見やすくする。
- 生成物 `docs` は必ず同一コミット内で再現可能な状態にする。
- レビューしにくいノイズ（`.DS_Store` など）は除外する。

## スコープ
### 含める
- 変換スクリプト:
  - `scripts/build.sh`
  - `scripts/convert_images.sh`
  - `scripts/preprocess_tex.py`
  - `scripts/postprocess.py`
- テンプレート/スタイル:
  - `templates/note.html`
  - `css/style.css`
- 生成物:
  - `docs/index.html`
  - `docs/css/style.css`
  - `docs/{cluster,cnt,lsw,mermin,metropolis,prob,rotation}/index.html`
  - `docs/*/images/*`（必要差分のみ）
- ドキュメント:
  - `plan/tex2html-design.md`
  - `plan/LOG.md`
  - `plan/pr-prep-plan.md`（本ファイル）

### 含めない
- OS依存の不要ファイル（例: `.DS_Store`）
- 本件と無関係な実験的変更

## 実施手順
1. 作業ブランチを作成する。
2. ノイズファイルを除外する（`.DS_Store` など）。
3. `bash scripts/build.sh` を実行し、生成物を最新化する。
4. 数式・図・リンクの監査コマンドを再実行し、結果を保存する。
5. 変更ファイルを「ロジック」「生成物」「ドキュメント」で確認する。
6. コミットを分ける:
   - Commit A: スクリプト/テンプレート/CSS/設計文書
   - Commit B: `docs` 生成物
7. PR本文を作成し、監査結果を貼る。

## 事前チェックリスト（PR作成前）
- [ ] `bash scripts/build.sh` が成功する
- [ ] 数式監査で以下がすべて0:
  - 数式内HTMLタグ混入
  - 数式内 `\label/\nonumber/\notag` 残留
  - `\left/\right`、`\begin/\end` 不整合
- [ ] 内部リンク切れが0
- [ ] `.eps/.pdf` のHTML参照残りが0（画像表示用）
- [ ] 代表ページを目視確認（`cluster`, `mermin`, `lsw`）
- [ ] `.DS_Store` などの不要ファイルが含まれていない

## PR本文テンプレ（下書き）
### Summary
- TeX→HTML変換の安定化（図、数式、参照、参考文献）を実施。
- `docs` を再生成し、公開用HTMLを更新。

### What Changed
- `scripts/preprocess_tex.py`: 複数画像幅の正規化。
- `scripts/postprocess.py`: 数式内ラベル/非番号命令の正規化、参照安定化。
- `scripts/convert_images.sh`: 画像Crop/trimの改善。
- `css/style.css`: 横並び図とモバイル表示の改善。
- `docs/*`: 再ビルド生成物更新。

### Validation
- 内部リンク切れ: 0
- 数式内 `\label/\nonumber/\notag` 残留: 0
- 数式内HTMLタグ混入: 0
- 画像参照切れ: 0

### Notes
- 数式レンダリングはMathJax前提。
- 既知の未対応項目（あれば）をここに記載。

## レビュー依頼ポイント
- `scripts/postprocess.py` の数式正規化ロジック妥当性
- `docs` 差分量の妥当性（再生成由来のノイズ有無）
- MathJax前提運用で問題ないか
