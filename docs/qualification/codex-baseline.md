# Codex初期設定とコンテキストの予備試験

このページはSolで行った旧試験の記録。[現在の既定モデルと選定根拠](codex-astra.md)とは評価を分ける。

2026-12-12 JST · macOS arm64 · codex-cli 0.177.1 · 管理リポジトリ基点 `95daf3d`

**判断**　Orcaは本人が採用した標準のMacro Harness。今回の測定は公式Codex単体で行った。最初の改善として、構造が分かる長いログでは対象行と終了状態から調べる。原本を残し、失敗の前後や別のIDが必要なら範囲を広げる。キャッシュのために不要な全文を付けない。

## 設定と検証範囲

| 項目 | 確認結果 |
|---|---|
| 認証 | ChatGPTログイン。公式CLIの利用枠表示は試験前後とも主枠使用率1%、追加クレジット保有なし。丸め・同時作業があり、試験単独の消費量、購入履歴、自動購入設定は未確認 |
| モデル | ユーザー設定を `gpt-6.3-astra` Mediumからv1.4の `gpt-6.2-sol` Mediumへ。利用可能一覧、設定読取、実際の回帰試験の起動表示で確認。提供元の既定表示とユーザー設定を区別 |
| 委譲 | `agents.enabled = true`、親を除く同時子スレッド上限4。子のモデル・Effortは固定しない。小作業は単独。今回は子の実行や上限到達を試していない |
| 常設指示 | Codexユーザー指示は641 → 1,166バイト。委譲の使い分け、原文保持、圧縮前の引き継ぎを追記。この管理repoのAGENTS.mdは1,121バイト。ファイル長は実際のプロンプト量と異なる |
| メモリ・検索 | メモリ生成と注入はOFF。Wikiは必要時だけ参照。管理repoで公式app-serverの有効Skillは0件。MCPはstagent 1件（stagentは2026-12-12に撤去。[検証記録](../../wiki/verification/2026-12-12-claude-codex-routes.md)）。プラグイン機構と既存Hookは維持。RTK登録済みのため、完全な無加工環境とは判定しない |
| 履歴 | Project指示の上限32 KiB。自動圧縮の閾値・ツール結果上限は明示変更なし。同件は継続し、別件は新規。圧迫時は目的・制約・根拠・未解決点を記録してから公式圧縮 |
| 安全 | 認証、権限、課金経路、既存Hookは変更なし。検証は新規の一時Gitリポジトリで `codex exec --ephemeral --sandbox read-only` を使用。通常セッションの権限とは別。定期ジョブは追加していない |

参照先は[設定例](../../config/native/codex.config.fragment.toml)、[公式設定](https://developers.openai.com/codex/config-reference/)、[非対話実行と使用量](https://developers.openai.com/codex/noninteractive/)、[プランと利用制限](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)。ユーザー設定のバックアップはGit外に保管。復元時は元のモデルと今回の追記だけを比較して戻す。

## ログ抽出の予備試験

Phase 2 CASE-03を縮小して検証した。対象は「最初のERROR行と終了行を原文のまま返す」課題。3種類の合成ログを用い、各ペアで同じログの全文と、すべてのERROR行および終了行を残した抜粋を比較した。新規セッション、モデル指定の上書きなし、ツール利用なし。順は全文先行、抜粋先行、全文先行。成功は2行の完全一致で判定した。

| ペア | 全文入力 | 抜粋入力 | キャッシュ読取 全文 / 抜粋 | 所要秒 全文 / 抜粋 | 正答 |
|---|---:|---:|---:|---:|---|
| 1 | 19,509 | 16,011 | 11,392 / 11,392 | 4.89 / 5.57 | 両方 |
| 2 | 19,509 | 16,011 | 11,392 / 11,392 | 5.55 / 3.70 | 両方 |
| 3 | 19,509 | 16,011 | 11,392 / 14,976 | 4.20 / 4.33 | 両方 |

[測定値と入力ハッシュ](codex-log-pilot.json)。全文8,759バイト、抜粋84バイト。各回答20出力トークン。CLIの総入力は毎回3,498トークン減少（17.9%）。読取合計÷入力合計は58.4% → 78.6%。読取量が増えたのは最後の1回だけ。率の上昇には分母の縮小が効いている。経過時間の中央値は4.89秒 → 4.33秒だが、3ペア中2ペアで抜粋が遅く、速度改善は確定できない。

抜粋でも約1.6万入力トークンあった。内訳は不明で、全量をシステムプロンプトとみなせない。読取は新規セッションでも発生した。ログの抽出処理を含む実作業の費用、長時間会話、要約品質、複雑な根本原因の特定はこの試験で評価していない。利用枠の削減率や正式な採用判定には使わない。

再現する場合はペア番号を1〜3とし、次の式でログを生成する。入力先は許可済みの公式CLIのみ。推論は自動実行しない。

```python
def fixture(pair):
    lines = [f'{i:04d} job={i%17} OK latency={i%100}ms' for i in range(320)]
    first = 45 + pair * 51
    lines[first] = f'{first:04d} job={pair} ERROR code=E{pair}41 retry=false'
    lines[298] = '0298 job=16 ERROR code=E999 retry=true'
    lines.append('exit=1')
    prompt = 'Read only this synthetic log. No tools, files or agents. Return the first ERROR line verbatim and the exit line, two lines only, no formatting.\n'
    excerpt = [s for s in lines if ' ERROR ' in s or s.startswith('exit=')]
    return prompt, '\n'.join(lines), '\n'.join(excerpt)
```

## 別課題と次の判定

- [コード修正](../../evals/cases/coding-regression/task.md)は未修正で失敗1件・エラー2件。課題と元コードだけを渡し、返された関数を確認後、隔離環境で外部の判定テスト6件に合格。モデルによるファイル編集や実プロジェクトの品質は未検証。
- [Project初期化](../01-SETUP.md)で作成した一時環境に固有の指示と架空の決定を配置。CodexがProjectの接頭辞、決定の値、Globalの方針ファイル名を完全一致で返した。コマンド4回、ターン累計入力49,562、読取43,904、出力193。累計は起動時サイズではない。
- [Orca](../02-MACRO.md)はヘッドレス接続まで検証済み。次は同じ課題をOrcaの通常セッションで試し、実効モデル、承認、再開、入力の重複を確認する。GUIのユーザーセッション、Worker、Plannotatorの本人応答、課金履歴は未検証。代替候補の並行稼働はしない。
- 継続会話では圧縮前後で最初の失敗、禁止事項、証拠パスを照合する。現段階で強制圧縮や追加MCPの根拠はない。

## 設計との対応

[00](../00-ARCHITECTURE.md)・[01](../01-SETUP.md)で所有者と認証、[02](../02-MACRO.md)・[03](../03-HUMAN-AND-MICRO.md)でOrcaとレビュー、[04](../04-WIKI.md)・[05](../05-TOOLS-AND-MODELS.md)でWikiとツール、[06](../06-EVOLUTION.md)・[07](../07-OPERATIONS.md)・[08](../08-ACCEPTANCE.md)で比較条件・復旧・合否を確認。[v1.4](../autonomous-multi-agent-practices-v1.4.md)の第4・6・9・10・12・13章に従い、旧Inbox導入例を標準から外し、単体試験から開始。[Phase 2](../phase2-context-optimization-oss-guide.md)と[キャッシュ調査](../context-cache-and-lazy-loading.md)の観点で品質、総入力、読取、時間を分けた。
