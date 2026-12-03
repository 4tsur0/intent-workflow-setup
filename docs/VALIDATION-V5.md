# v5 検証記録

- Linux amd64: npm lockから公式CLIを導入し、Codex 0.173.0 / Claude Code 2.1.335 の起動・CLIオプションを確認。外部モデル呼び出し・ログインなし。
- Docker Compose v5.8.1: `config --quiet` が成功。CLIのみの構成検証で、Engineを用いたイメージbuild・コンテナ起動ではない。
- `make test`: 24件成功。既存v4と、差分・役割配置・MCP生成・proxy拒否・cold input・レビューの判定など。
- minisign 0.11: テスト専用一時鍵で v5 署名検証が成功し、承認済み仕様の1ファイルを書き換えた後に拒否することを確認。
- Codex `sandbox linux /bin/true` はこのクラウドの管理されたsocketディレクトリにより停止。制限を解除して試していない。実Docker、実機macOS／WSL2、モデル利用枠、OMC／OMX／Ouroboros連携、外部MCP疎通は未検証。
- ベース: GitHub `main` の確認済みツリー `833f5979d014bf8d4405fd5be60aed6a679c220c`（当時の `28cab90`）。元の v4 データとツリーが一致。

導入先で最初に `make container` → `make doctor`、さらに署名済みテスト用cloneでbuildの `doctor implement --smoke`。エラーが出た構成は未承認。WPF/WinUIはWindowsで別途確認する。
