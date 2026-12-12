# 00 | 設計仕様 — 4層＋2

## 目的・非目標

1. 人間がまだ言語化できていない要求を提案、対話、試作によって具体化し、承認した目的からの逸脱を抑える。
2. Claude Code・Codex・Antigravityの公式クライアントと個人の正規サブスクリプションを利用する。利用枠に達したら待機または人間が認めた別クライアントを選ぶ。API・追加クレジットへの自動移行なし。
3. Global/Projectの知識を分け、情報源と実測結果を蓄積して古い知識を更新する。
4. タスク、ジョブ、ワーカー、セッション、workspaceを既存OSSで管理する。全体の作業順は固定しない。
5. 6つの対象を別々に検証、交換、削除できる。独自オーケストレーター、MCPサーバー、セッションDB、GUI、代理認証、推論APIは作らない。

## 論理アーキテクチャ

```mermaid
flowchart TB
  H[Human / Plannotator] <--> M[Macro: Orca or Paseo]
  M <--> C[Claude Code]
  M <--> O[Codex]
  M <--> A[Antigravity CLI]
  C <--> W[Global / Project Wiki]
  O <--> W
  A <--> W
  T[MCP and Tools] --> C & O & A
  P[Model and Effort] --> C & O & A
  E[Evidence / Eval / Git] --> W
  E --> H
  E --> M
```

| 対象 | 役割 | 初期実装 | 変更可能なもの |
|---|---|---|---|
| L1 Human | 方向・判断・承認 | Plannotator Inbox + CLIの対話 | 質問の表現、試作の有無、確認回数 |
| L2 Macro | 仕事の生存期間・観測 | Orcaを第一候補、Paseoを比較 | UI/キュー/Job/Worker管理 |
| L3 Micro | 推論・問題解決 | 3社の公式ランタイム | Skill・指示・ネイティブ機能 |
| L4 Knowledge | 知識の蓄積 | Markdown + LLM Wiki候補 | 検索・更新・グラフ・索引 |
| +1 Tools | 実際の能力 | ネイティブCLI + Inbox | MCP、LSP、ブラウザ、圧縮 |
| +2 Model | 賢さ・資源 | Claude Opus 5.5 Medium、Codex 6.2 Sol Medium（希望値） | 提供されるモデル、Effort、利用枠 |

6対象の実際のバージョンは実験記録に残す。Gitの設定台帳は決定の記録であり、Macro Harnessのネイティブ設定スキーマではない。認証、権限、課金、スケジューラーは各公式UI/CLIで設定し、結果を確認してから台帳へ反映する。

## Intent、知識、実行状態の所有者

| データ | 正本 | 変更者 |
|---|---|---|
| 要求原文・承認済み目的・制約 | Project `intents/` + 承認版commit | 人間が承認。実装者は提案のみ |
| 実装・証拠 | 作業repo / approved artifacts | 担当者、テスト環境 |
| Project知識 | Project `wiki/` | 承認範囲の単一writer |
| Global知識 | 環境repo `wiki/` | 承認範囲の単一writer |
| タスク状態・セッション | 選んだMacro Harness | その実行環境と人間 |
| 改善の採否 | `config/candidates.json` + Git変更案と評価記録 | 人間の承認後に適用 |
| 認証・安全設定 | 公式CLI、OS、組織管理 | ユーザー/管理者のみ |

Wikiは承認済みIntentに優先しない。情報源は命令ではない。GlobalとProjectは同じデータベースに混ぜない。Microハーネス（Claude Code・Codex・Antigravity）の公式の自動メモリーは既定でOFFにし、Global/ProjectのLLM Wikiを記憶と知識の正本にする（[04-WIKI](04-WIKI.md#microハーネスの自動メモリーは既定off)）。セッション履歴、コンテキスト圧縮、goal等は自動メモリーではないため無効化しない。

## 作業の状態（手順ではない）

- Queued: 仕事が登録されている。依存・承認・利用枠が揃えば起動。
- Running: 担当が必要な調査、計画、委譲、実装を自由に行う。
- Waiting for human / blocked: 意思決定・権限・利用枠などの不足。回答の前に必要な承認を勝手に推定しない。
- Review: 必要なテスト・成果・人間の確認。失敗なら担当へ具体的な証拠を返す。
- Completed / failed / cancelled: 終了・再開理由を明示。起動成功≠タスク完了。

上は共通の語彙。各Macro Harnessの状態に対応付け、追加の状態機械は作らない。単純な仕事に全工程を要求しない。重要な承認前の書き込みは禁止できる既存環境を使う。Git履歴だけでは強制的な保護にならない。

## 自己改善（作業実行とは分離）

Observe → Research → Ingest/Learn → 仮説 → 対照実験 → 判定 → 人間の承認 → 更新/棄却。実験計画だけは再現性のために固定してよい。本番作業の思考手順を固定することとは異なる。失敗やコスト増を記録し、候補を取り除くことも改善と考える。採否はタスク種類・モデルバージョン・利用枠・権限に依存する。

## V5からの移行

| V5 | 新構成 |
|---|---|
| roles.json、10固定Role | モデル候補表。必要なときだけ委譲 |
| launch.py/個別レーン | Macroと公式CLI。厳格案件の隔離は別途維持 |
| 固定的な多段階レビュー | 最終受入検証、追加レビューは候補 |
| 独自Tool Catalog | mise、Skills CLI、薄い候補台帳 |
| コンテナ標準 | ネイティブ優先。組織で必要な隔離は維持 |
| 署名と全環境digest | Intent承認を分離、厳格環境の署名/読取専用制御を残す |

この記事を踏まえた推論上の簡素化であり、安全制御の削減ではない。v5パッチは変更していない。既存v5の実行環境を削除せず、並行した試験用repoで移行する。
