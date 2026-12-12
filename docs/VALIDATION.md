# 検証記録 — 初期版 0.1.0

2026-12-09。配布前のローカル検査。外部CLIの実行・認証・API呼び出しは行っていない。

| 検査 | 結果 |
|---|---|
| Python 3.13.5 / 標準ライブラリ | ローカル実行確認 |
| JSON・TOML構文、構成の整合性 | PASS（候補20、モデルプロファイル13、ジョブ8） |
| Python unittest | 12件 PASS |
| Project初期化のpreview、apply、再実行、既存ファイル保護、symlink拒否 | PASS（テスト用一時ディレクトリ） |
| doctorの秘密値非表示 | PASS（テスト用環境変数） |
| release監視の通信なしpreview、差分と部分失敗時の状態保持 | PASS（mock） |
| A/Bのペア検証、重複・不一致除外、課金不明/未検証のqualification拒否 | PASS（合成レコード） |
| コード評価用oracle | 元のstarterは意図どおり不合格、既知の一時修正で6件PASS。実際のAI性能評価ではない |
| mise install/lock、Skills CLI restore | 未検証（miseなし）。lockfileは実環境で生成する |
| 外部GitHub APIでのrelease検知 | 未検証（通信せずmock確認のみ） |
| 3社のサブスク利用・追加料金なし・モデル/effort | 未検証 |
| Orca/Paseo/AionUi/Omnigent・Plannotator・Wiki plugin統合 | 未検証 |
| 実OSの認証・権限継承、セッション復元、ジョブ自動実行 | 未検証 |

ローカル検査コマンド:

```sh
python3 scripts/kit.py check
python3 -m unittest discover -s tests -v
python3 scripts/releases.py
python3 scripts/kit.py doctor
```

この配布物はサブスク課金や権限を強制するハーネスではない。設定例はマージ用、台帳とジョブは宣言・手動登録用。実際の採用可否は [08-ACCEPTANCE](08-ACCEPTANCE.md) で判定する。配布時点では全候補・ジョブをOFFにした。2026-12-12にOrcaを採用した。[Codexの初期試験](qualification/codex-baseline.md)は別記。既存V5、PC、クラウドアカウント、GitHubリポジトリは変更していない。
