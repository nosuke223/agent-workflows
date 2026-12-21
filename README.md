# agent-workflows

[agent-env](https://github.com/nosuke223/agent-env)（非公開）の自律開発で、各プロジェクトの GitHub Actions から呼ぶ共通の部品（アクション）です。ここを直せば、呼んでいるすべてのプロジェクトに効きます。

GitHub では、公開のリポジトリから非公開のリポジトリのワークフローやアクションを呼べないため、共通の部品はこの公開のリポジトリに置いています。中身は、各プロジェクトに写していたものと同じで、秘密情報は含みません。

| 部品 | 中身 | 呼び出し側 |
|---|---|---|
| `auto-merge` | エージェントの PR が条件を満たせば、承認してマージする。`mode` が `on` なら所有者が `merge:auto` を付けた Issue の PR だけ、`all` なら `merge:manual` のないすべての PR（所有者が書いたか、所有者が `agent:ready` を付けた Issue）と、Dependabot の更新の PR（依存のファイルだけを変え、テストが通ったもの）（`auto-merge/auto_merge.py`） | `.github/workflows/auto-merge.yml` |
| `ci/python-cli` | 型 python-cli のテスト（uv、pytest、ruff） | `.github/workflows/ci.yml`（ジョブ名 `test`） |
| `ci/web` | 型 web のテスト（npm の lint、test、build、Playwright の e2e）。変わったファイルが文書だけ（一番上の `*.md` と、`docs/` の `*.md` と画像。ほかの場所の `*.md` は、プロジェクトが `.github/docs-paths` に書いたものだけ）なら、飛ばして成功にする | `.github/workflows/ci.yml`（ジョブ名 `test`） |

呼び出し側のファイルは、agent-env の `template/` と `template-types/` にあり、プロジェクトを追加するとき（`setup/add_project.py`）に配置されます。

```yaml
# 例: 型 web のテスト
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: nosuke223/agent-workflows/ci/web@main
```

- 呼び出し側は `@main` を使う。このリポジトリの main を変えると、次の実行からすべてのプロジェクトに効く。変更は PR で行い、Codex のレビューとテストを通してからマージする
- `auto-merge` の所有者（Issue を書き、承認する人）は、ふつうはリポジトリの持ち主。組織のリポジトリでは、呼び出し側が `owner-account` に所有者のログイン名を渡す（各プロジェクトでは、リポジトリの変数 `OWNER_ACCOUNT`）
- `auto-merge` は、Actions のトークンでマージするので、main への push で動くワークフロー（本番に置く処理など）は動かない（GitHub の決まり）。マージの後に動かしたいワークフローは、呼び出し側が `dispatch-after-merge` に書く（各プロジェクトでは、リポジトリの変数 `DISPATCH_AFTER_MERGE`）。1行に1つ、`deploy-table.yml: table/ src/sim/` の形（`:` の後はパスの頭。ワークフローの `on.push.paths` と同じものを書く。なければマージのたびに動かす）。マージの後に `gh workflow run` で動かし、PR にコメントを残す。呼び出し側に `actions: write` の権限が要る
- `ci/web` の `.github/docs-paths` は、1行に1つ、文書と見る `*.md` の場所のパターン（例: `src/*/README.md`。`*` はフォルダの区切りもまたぐ）。`#` で始まる行は読まない。画面に組み込む `*.md`（`?raw` で読み込むものなど）の場所は書かない。このファイルを変える PR は、文書だけとは見ない
- 自動マージの方式と条件は、agent-env の `docs/decisions.md`「自動マージの方式」と `docs/review-and-merge.md`「自動マージ」
- テスト: `python3 -m unittest discover -s tests`。lint: `uvx ruff check .`、`uvx ruff format --check .`
