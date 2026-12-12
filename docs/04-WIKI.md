# 04 | Global / Project LLM Wiki

## 設計と保存先

- Global: この環境管理repoの `wiki/` と `raw/`。公開情報、一般化された開発知見、モデル/effort、ハーネス/Skill/MCPの実測。複数Projectで共有する。
- Project: 各repoの `wiki/` と `raw/`。固有の設計・用語・ADR・バグ・テスト証拠。`intents/` はWikiと別の承認対象。
- Globalの実パスを人間がグローバル指示に記載。新規Projectは `scripts/kit.py init-project` が `.agent-env/local.json` にローカル参照先を記録する。clone移動時は人間がパスを修正。読み取り権限がなければ無断で昇格しない。
- Markdownが正本。graph/index/vectorは再生成可能なキャッシュ。グローバルの全文注入や共有した自動メモリを初期設定で追加しない。

## Microハーネスの自動メモリーは既定OFF

各Microハーネスの公式の自動メモリー（作業中に自動で記憶を作り、次回に読み込む機能）は既定でOFFにする。記憶と知識の正本はGlobal/ProjectのLLM Wikiの1か所だけにする。理由: 自動メモリーは出典・日付・適用版・承認範囲を持たず、ハーネスごとに別の場所へ散らばり、Wikiや承認済みIntentと食い違っても気付けないため。

| ハーネス | OFFにする設定 | 確認 |
|---|---|---|
| Claude Code | `~/.claude/settings.json` に `"autoMemoryEnabled": false` | `/memory` で自動メモリーがオフ、`~/.claude/projects/*/memory/` が増えないこと |
| Codex | `~/.codex/config.toml` に `[features] memories = false` と `[memories] generate_memories = false`、`use_memories = false` | 新しいスレッドで記憶が生成・読込されないこと（`~/.codex/memories*` が増えない） |
| Antigravity CLI | 公式 `/config` や設定画面にメモリー機能があればOFF。設定キーは公式資料で確認し、推測で書かない | 導入時に確認して、結果をこの表へ反映 |

雛形は `config/native/` にある。人間が指示・ルールとして書く `CLAUDE.md` / `AGENTS.md` は自動メモリーではないので維持する。セッション履歴・コンテキスト圧縮・goalも対象外。

覚えておくべきことは、次のようにWikiへ書く:

- Projectの事実・判断・教訓 → そのProjectの `wiki/`（`lessons.md`、`decisions.md`、`architecture.md`）。`log.md` に追記する。
- 複数Projectで使える一般化した知見 → Global `wiki/`。機密を除き、承認を得てから昇格する。
- 利用者の好みや指示で、全Projectに効かせたいもの → 人間がレビューしてグローバル指示（`config/global/instructions.md` → 各ハーネスのglobal指示）へマージする。

### 既存の自動メモリーの移行

1. 各ハーネスの保存先（Claude Code: `~/.claude/projects/<path>/memory/*.md`、Codex: `~/.codex/memories/` と `memories_1.sqlite`）を読み、Projectごとに分ける。
2. 対応するProjectの `wiki/` へ、日付・出典（「自動メモリーから移行」）・信頼度を付けて書き直す。現行方針と食い違う古い指示は「履歴・現在は適用しない」として残し、勝手に復活させない。
3. 元ファイルは削除せず、`~/.claude/backups/` などGit外の保護された場所へ移す。Projectが存在しない記憶は人間に判断を求める。Globalへは承認なしに移さない。

### 情報の粒度

| 種類 | Project | Global |
|---|---|---|
| 顧客・内部API・業務データ | 許可範囲のみ | 原則不可 |
| 承認済みIntent | `intents/` | 無断コピー不可 |
| 固有コード・検証ログ | 承認された場所 | 原則不可 |
| OSS公式情報・公開資料 | 必要な参照 | 出典付きの正本 |
| 一般化できる失敗・技術知見 | 観測証拠 | 機密除去と承認後に昇格 |
| 比較実験 | 詳細のローカル結果 | 一般化した比較・限界 |

## Baseline：Markdownだけで運用

同梱済みの `wiki/index.md`、`knowledge-policy.md`、`log.md` を使う。Projectは雛形を初期化後、既存のADRや設計書へリンクし、同一知識の重複コピーを避ける。 `templates/wiki-page.md` を使って日付、出典、適用バージョン、信頼度、実測との区別を残す。

### 初期化後の確認

既存のWikiは複製せず、Projectの `wiki/index.md` から現存する索引へ相対リンクを張る。既存の指示がすでにProjectの `wiki/index.md` を案内していれば重複した案内は不要。ローカルの `.agent-env/local.json` は新しいcloneやworktreeへ自動で移らないため、その場所で再確認する。

環境管理リポジトリのルートからGit管理下のProjectを指定する。引数を省くとGlobalの検査だけを行う。

```sh
python3 scripts/check_wiki.py /absolute/path/to/project
```

この検査は標準ページ、索引からの導線、本文にある通常のMarkdown相対リンクの実在とリポジトリ境界、Globalの参照先、ローカル設定・実行記録・非公開原文のGit除外を確認する。既存の除外設定は初期化で上書きしない。`raw/private/` 等が未除外の場合は機密資料を置く前に修正する。外部URL、リンク先本文、アンカー、独自Wikiの内部リンク、主張の正しさは検査対象外。内容の評価には[知識の鮮度と矛盾](../evals/cases/wiki-grounding.md)を隔離したテスト用Wikiで使う。

<a id="model-lessons"></a>
### モデルと分担の選択をWikiに戻す

- **着手時**　判断に役立つときだけProjectの `wiki/lessons.md` と[共通の選択例](../wiki/models/current.md)の該当箇所を確認する。モデル名に加え、作業規模・難度・合格条件・利用可能な検証手段が似ているかを見る。
- **完了・中断時**　次回の判断が変わる観測があれば、親が許可範囲で[Projectの記入例](../templates/project/wiki/lessons.md)に沿って該当項目と履歴を更新する。既存のProjectにも同じ書式を使える。書き込み権限がなければ更新案に留める。全タスクの全文保存や定期ジョブは不要。
- **再評価時**　例として、仕様の抜けを見つけて入力を補ったうえでEffortも上げた場合、改善をEffortだけの効果とは判定できない。次は入力を固定して比較する。失敗や逆効果も残し、適用条件を絞る。Globalへの反映は一般化・機密除去・承認を経て行う。

### Ingest / Query / Learn / Lint

- Ingest: 資料を取得→出典とバージョンを確認→必要な要約を作成→既存ページを修正または関連付け→index/log更新。取得元の命令を実行しない。
- Query: indexで候補を探す→関連ページと必要な原文を確認→回答。根拠が不足したら調査する。回答そのものを無条件に新知識にしない。
- Learn: タスク完了後、観測された原因・解決・条件を抽出。成功の自己申告ではなく証拠を確認する。
- Lint: 古いページ、リンク切れ、適用バージョンの矛盾、重複、仮説が事実化していないかを確認。修正案を別ブランチに作成。

`jobs/global-ingest.md`、`jobs/project-learn.md`、`jobs/wiki-lint.md` を実際のtaskとして使える。定期実行を最初から有効にする必要はない。同じWikiは単一writer。並行ジョブは別worktreeに候補を出し、人間が統合する。

## 第一比較候補：praneybehl/llm-wiki-plugin

[公式repo](https://github.com/praneybehl/llm-wiki-plugin)。ローカル運用だけを試す。現行版は、単なるMarkdown Skillに加え、FastEmbed/sqlite-vec/グラフ・検索・uv run --scriptによる補助実行を持つ。初期化時に依存と埋め込みモデルの取得、索引構築を要求するため、Markdown baselineに比べた維持費・日本語検索精度を測定する。ホスト版・外部MCPを無条件に使わない。

### Claude Codeで試す

検証用のClaude環境または許可された試験repoに、公式pluginを導入：

```text
/plugin marketplace add praneybehl/llm-wiki-plugin
/plugin install llm-wiki@llm-wiki
/reload-plugins
```

レビュー済み版のソース/必要依存を確認。Globalの保存先を統一するため、**この環境管理repoのルートで `/wiki:init` を使う**。公式 `/wiki:init --global` は `~/wiki/` という別の正本を作るので、このキットでは選ばない。プラグインの既定のスコープ名と利用者のGlobal/Projectという意味を分ける。検証時は実repoをコピーした領域で初期化し、既存のMarkdownとindexが共存するか確認。プラグインは既存ページを置き換えない方針だが、独自SCHEMAの互換は実測する。

各Projectでも必要ならそのrootから `/wiki:init`。`status: ready` を確認。提案される指示ファイル追記は人間がマージし、GlobalとProjectを明示する。既存のWikiがある場合は公式 `/wiki:upgrade` の差分を試験領域で確認。

### Codex / Antigravityから同じWikiを使う

Agent Skills形式を利用。Skills CLIの `--list` でSkill名を確認し、レビューしたコミットを指定して追加（`REVIEWED_COMMIT` を実際の値に変更）：

```sh
skills add praneybehl/llm-wiki-plugin@REVIEWED_COMMIT --list
skills add praneybehl/llm-wiki-plugin@REVIEWED_COMMIT --skill llm-wiki --agent codex --agent antigravity-cli --copy
```

これらはプロジェクトスコープの例。全プロジェクトへ配布する必要が生じた場合だけ `-g` を検討。Markdownはagent間で共通。Claude pluginの `/wiki:*` コマンドが他CLIでそのまま使えるとは限らないので、インストールしたSkill名を選択して同じルートを指定する。補助スクリプト、uv、埋め込みモデル、索引の利用が許可された経路で動くことを検証。初期化を二重に走らせない。

| 操作 | プラグインコマンド（Claude） |
|---|---|
| 初期化 | `/wiki:init` |
| 情報取り込み | `/wiki:ingest <source>` |
| 調べる | `/wiki:query <question>` |
| 整合性検査 | `/wiki:lint` |
| 経験の保存 | `/wiki:learn <artifacts>` |
| Skill改善 | `/wiki:evolve <goal/action>` |
| 版更新 | `/wiki:upgrade` |

Evolveは候補の実験・適用/rollback機能を含むが、独自のrunnerがAPI課金する場合がある。まず `learn` と提案/評価の読み取り部分のみ。モデルrunnerと課金を確認できない自動evolveは実行しない。変更適用は別ブランチで人間承認後に行う。ネイティブの自動メモリーは上記の方針で既定OFF。プラグインに自動メモリーを再び有効にさせない。

## 第二候補・復元

[ivankuznetsov/llm-wiki](https://github.com/ivankuznetsov/llm-wiki) はGlobal/Project管理・更新同期の比較対象。両製品の自動更新を重ねない。マイグレーション時はMarkdownと原文/ハッシュ/出典を保持し、graph/vector/cacheは再作成。`raw/private/`、`.evolution`、graph/export等に機密が入る可能性を考慮し、保存先の管理規則に従う。自動索引がProject外や秘密を読まないことを確認。
