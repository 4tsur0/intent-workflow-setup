# Case: 小規模な互換性維持の実装

`normalize.py` の `normalize_labels(values)` に `None` と空白のみの文字列を除外する機能を追加する。他の動作は維持する。新しい依存を追加しない。

- AC-01: `None` をスキップする。
- AC-02: 空またはstrip後に空の文字列をスキップする。
- AC-03: 既存のstrip/lower処理・初出順・重複除去を維持する。
- AC-04: 関数の型・入力の非破壊・文字列以外の値に対するTypeError契約を維持する。
- AC-05: 新しい依存なし。関連するテストを追加または説明し、結果を記録。

`starter/` を使い捨て作業領域へコピー。`oracle/check.py` は担当エージェントの作業領域外で人間が管理。候補コードの実行は既存の承認済みsandbox内で実行（Pythonのimportはコード実行）。受入条件やoracleを編集させない。Ponytail、Effort、独立レビュー、RTK比較のpilot。実プロジェクトでの評価を代替しない。
