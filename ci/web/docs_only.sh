#!/usr/bin/env bash
# この実行で変わったファイルが文書だけなら true、そうでなければ false を出力する。
# 分からないときは、いつも false（テストを動かす側に倒す）。
#
# 文書と見るのは、一番上の *.md と、docs/ の下の *.md と画像だけ。
# ほかのフォルダの *.md は、画面に組み込まれることがあるので含めない。
# ただし、プロジェクトが .github/docs-paths に書いた場所の *.md も、文書と見る。
#   1行に1つ、リポジトリの一番上からのパスのパターン（例: src/*/README.md）。* はフォルダの区切りもまたぐ。
#   # で始まる行と空の行は読まない。パターンに合っても、*.md でないファイルは文書と見ない。
#   このファイルは .github/ の下にあるので、変える PR は文書だけとは見ない（テストを動かし、自動マージもしない）。
#
# 前提: HEAD の1つ前まで取り出してあること（actions/checkout の fetch-depth: 2）。
#   PR（pull_request）の HEAD は、main に PR を取り込んだコミットなので、1つ目の親との差が、PR 全体の変更になる
#   （最後の push の分だけではない。前の push でプログラムを変えていれば、テストを動かす）
set -uo pipefail

no() { echo false; exit 0; }

parent=$(git rev-parse --verify --quiet 'HEAD^1') || no
case "${EVENT_NAME:-}" in
  pull_request)
    git rev-parse --verify --quiet 'HEAD^2' >/dev/null || no
    ;;
  push)
    # push の前の main が1つ前でなければ（まとめて複数のコミットが入った）、差の全体が見えない
    [ "${BEFORE:-}" = "$parent" ] || no
    ;;
  *) no ;;
esac

# プロジェクトが足した場所。HEAD の中身を読む（取り出した作業の場所は、変えられているかもしれないため）
extra=()
if config=$(git show 'HEAD:.github/docs-paths' 2>/dev/null); then
  while IFS= read -r line || [ -n "$line" ]; do
    line=${line%$'\r'}
    [[ -z "${line//[[:space:]]/}" || "$line" == \#* ]] && continue
    extra+=("$line")
  done <<<"$config"
fi

is_document() {
  local file=$1 pattern
  [[ "$file" =~ ^[^/]+\.md$ || "$file" =~ ^docs/.+\.(md|png|jpe?g|gif|webp|svg)$ ]] && return 0
  [[ "$file" == *.md ]] || return 1
  for pattern in ${extra[@]+"${extra[@]}"}; do
    # shellcheck disable=SC2053  # パターンとして比べる
    [[ "$file" == $pattern ]] && return 0
  done
  return 1
}

# 名前を変えたファイルは、変える前の名前も見る（--no-renames）。
# プログラムを文書の場所へ移した変更を、文書だけと見ないため
list=$(mktemp) || no
trap 'rm -f "$list"' EXIT
git diff --name-only --no-renames -z "$parent" HEAD >"$list" || no
[ -s "$list" ] || no
while IFS= read -r -d '' file; do
  is_document "$file" || no
done <"$list"
echo true
