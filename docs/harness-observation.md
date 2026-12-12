# ローカルハーネスの棚卸し

`python -m controlplane.harnesses` は、起動元の絶対パスの `PATH` にある `claude`、`opencode`、`codex`、`hermes`、`agy` を確認し、JSONを返す。最初に見つかった実行可能ファイルを採用し、npmの対応するパッケージマニフェスト、Pythonのインストール情報、mise・Homebrew・Claude Codeのインストール先に版があれば、その根拠とともに返す。対応する版情報が見つからない場合は `version: null` となる。[Claude Code の配布方式](https://code.claude.com/docs/en/setup#install-with-npm)・[OpenCode の配布方式](https://opencode.ai/docs/)・[Codex の npm マニフェスト](https://github.com/openai/codex/blob/main/codex-cli/package.json)・[Hermes Agent のエントリーポイント](https://github.com/NousResearch/hermes-agent/blob/main/pyproject.toml)

`origin` は観測経路、`observed_at` は観測時刻、`generation` は観測した実行ファイルの属性と版情報から計算したスナップショットID。応答にローカルのファイル名や利用者名は含めない。`not_found` は、そのサービスの検索範囲に対応する実行可能ファイルが見つからなかったことを表す。

観測はインストール情報の読取りだけで完結し、各ハーネスの動作、設定の有効化、選択モデル、子プロセスへの制約の適用は `unverified` として報告する。実行資格はハーネスごとの起動・隔離・終了の試験で判定する。

## 登録済み技術ジョブと本人承認

`python -m controlplane` はこのリポジトリの技術管理CLI。プロジェクトのモデル設定、登録済み世代、結果の照合と任意の [Paperclipアダプター](qualification/paperclip.md) を管理する。通常の診断や候補比較にはこの連携の設定は不要。

既存のButler環境では、本人サービスと同じカタログを `--state` で指定する。旧プロジェクトの表示は `python -m controlplane --state /path/to/catalog project show PROJECT`、登録済みの世代の確認は `catalog status PROJECT` を使う。状態の移動時にはSQLiteと世代ディレクトリを一組で扱う。

本人用Webから承認するジョブだけは、AI Butler側の本人確認とUnixソケットを使用する。両リポジトリを並べて配置した場合は、AI ButlerのPython環境で以下を実行する。パスは使用中の本人サービスの状態ディレクトリに合わせる。

```sh
PYTHONPATH=../ai-butler ../ai-butler/.venv/bin/python -m controlplane run --owner-state /path/to/web list
```

実行受付、完了結果、課金の観測を個別に記録する。CLIの発見や設定の登録だけで利用可能と判定しない。
