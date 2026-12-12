# Self-Evolving Agent Environment

**4 Layers + 2 Capability Axes — 個人向け、サブスク優先、Git管理**  
設計・資料確認日: 2026-12-09 / 初期版 0.1.0

Claude Code、Codex、Google Antigravity の公式ハーネスを生かす。人間が目的を決め、AIが手順を選び、知識と実験結果で環境を改善する。従来の Intent Workflow v5 の置き換え候補であり、既存v5を変更しない。固定的な開発フローや10種類の固定役割を要求しない。

## まず使う

1. `docs/01-SETUP.md` に沿って、既存の3社CLI・mise・Plannotatorを確認する。各公式CLIで自分のサブスクへログインし、追加課金を無効にする。Fableなど別クレジット対象のモデルは自動実行しない。
2. このリポジトリを任意の場所へ配置（例: `~/src/agent-environment`）。設定を読んだ後に `mise trust`、`mise lock`、`mise install --locked`。既存のCLI認証や設定を自動変更しない。
3. `mise run check` と `mise run doctor`。Python 3.11+があれば mise 未導入でも `python3 scripts/kit.py check` を実行できる。
4. 採用済みの[Orca](docs/02-MACRO.md)でセッションを管理する。Plannotatorは必要時に `annotate` と `review` を使う。[Codexの既定モデルと比較結果](docs/qualification/codex-astra.md)を参照。
5. `config/global/instructions.md` を各公式CLIのユーザー指示ファイルへ**手動マージ**し、このリポジトリの実パスを記録する。Global Wikiはこのrepoの `wiki/`、Project Wikiは各repoの `wiki/`。
6. 新しいプロジェクトに、必要なら以下の非上書きテンプレートを配布する。

```sh
python3 scripts/kit.py init-project --project /absolute/path/to/project
python3 scripts/kit.py init-project --project /absolute/path/to/project --apply
```

最初のコマンドは変更しない。既存ファイルは保持する。既存AGENTS.md/CLAUDE.mdには `AGENT-ENVIRONMENT.md` への参照を人間が追記。実プロジェクトのmise設定は独立管理。

## すぐ始められる運用

- 小さな仕事: いずれかのCLIから直接依頼し、結果を確認する。
- ふわっとした構想: 調査、複数案、試作を先に提案させる。重要な質問はOrcaで行い、文書や試作にはPlannotatorの注釈を使う。
- 重要な仕様: `intents/` に要求原文・制約・受入条件を残し、人間が承認する。承認した版のGitコミットをタスクに記録する。
- [担当とEffortの選択](wiki/models/current.md)は親が判断する。単独、並列、Codexの子、Claude CodeやGeminiへの委譲を状況に合わせて選び、実際に役立った条件をProject Wikiへ残す。
- 完了: 実テスト・証拠を確認し、必要時だけ独立レビュー。知見をProject Wikiへ反映。
- 改善: 定期ジョブで新情報を収集。候補を一つずつ実験し、効果が確認できた変更のみ人間の承認後に反映する。

## ハーネスとプロジェクトの管理

リポジトリ直下で実行する。通常の導入診断と技術管理のCLIは、同じコードで各ハーネスの版を確認する。

| 目的 | コマンド |
|---|---|
| 公式3社のCLIと関連ツールを確認 | `python3 scripts/kit.py doctor` |
| OpenCodeとHermesを含むローカルのハーネスと要求ランタイムを一覧表示 | `python3 -m controlplane inventory` |
| miseが解決したプロジェクトの版を確認 | `python3 -m controlplane runtimes` |
| 過去の技術製品の採否と評価条件を確認 | `python3 -m controlplane products` |

新しい候補の採否は `config/candidates.json` に記録する。既存世代・実行記録を扱う場合は、`python3 -m controlplane --state /path/to/catalog catalog status PROJECT` で対象を明示する。既定の保存先は `.state/catalog`。旧世代の操作と本人承認付きジョブは [Control Planeの運用](docs/harness-observation.md) を参照。

## ドキュメント

| 文書 | 内容 |
|---|---|
| [自律的なマルチエージェント運用](docs/autonomous-multi-agent-practices-v1.4.md) | 役割分担、委譲、運用の実践例 |
| [コンテキスト管理](docs/phase2-context-optimization-oss-guide.md) | トークン使用量とOSSの評価 |
| [公式CLIの初期コンテキストとキャッシュ](docs/context-cache-and-lazy-loading.md) | 必要時の読み込み、圧縮、品質と利用枠の比較 |
| [00-ARCHITECTURE](docs/00-ARCHITECTURE.md) | 4層+2、境界、設計判断、v5からの移行 |
| [01-SETUP](docs/01-SETUP.md) | OS別導入、サブスク認証、mise、設定適用 |
| [02-MACRO](docs/02-MACRO.md) | 採用済みOrcaの運用と代替候補 |
| [03-HUMAN-AND-MICRO](docs/03-HUMAN-AND-MICRO.md) | Plannotator、要件探索、Claude/Codex/agy連携 |
| [04-WIKI](docs/04-WIKI.md) | Global/Project、LLM Wiki OSS、知識の成長 |
| [05-TOOLS-AND-MODELS](docs/05-TOOLS-AND-MODELS.md) | Skill・MCP・CLI・モデル・Effort管理 |
| [06-EVOLUTION](docs/06-EVOLUTION.md) | 定期ジョブ、A/B評価、採否、復元 |
| [07-OPERATIONS](docs/07-OPERATIONS.md) | 安全・認証・運用・障害復旧 |
| [08-ACCEPTANCE](docs/08-ACCEPTANCE.md) | 3社サブスク、統合動作、実機確認表 |
| [SOURCES](docs/SOURCES.md) | 公式資料・確認した仕様・未検証事項 |

## 管理ファイルと責任

- `config/`: 初期方針、モデル候補、実験台帳、ジョブ案。**各OSSのネイティブ設定ではなく、管理用の宣言**。`config/native/` のみネイティブ設定のマージ用例。
- `wiki/`, `raw/`: Globalの知識・根拠。承認済み仕様や秘密を持ち込まない。
- `templates/project/`: 新規Project Wiki、意図文書、共通指示の雛形。
- `jobs/`: Macro Harnessへ登録する実際のジョブ用プロンプト。登録/起動は手動、初期状態は全てOFF。
- `evals/`: 比較実験のタスク、記録フォーマット、サンプルの独立テスト。
- `scripts/`: Python標準ライブラリのみ。非上書き初期化、診断、構成検査、公開リリース差分、ペア実験集計。エージェント起動・認証・セッション管理・推論は実装しない。

## 確認状況

この配布物は設定・手順と小さな管理ツールを提供する。`mise.lock` と `skills-lock.json` は導入先で公式ツールから実際に解決・レビューして生成する（架空のlockfileは同梱しない）。ネイティブCLI、Macro Harness、Wikiプラグイン、Plannotatorのインストールやログインはこの配布物では行っていない。実機チェックが済むまで定期実行・代理起動・自動適用は有効にしない。テスト結果は `docs/VALIDATION.md`。
