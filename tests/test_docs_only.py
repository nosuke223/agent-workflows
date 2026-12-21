"""ci/web/docs_only.sh のテスト。本物の git のリポジトリを作って確かめる。"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "ci" / "web" / "docs_only.sh"
GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull,
}


class DocsOnlyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.commit({"src/app.ts": "a\n" * 20, "docs/spec.md": "a", "README.md": "a"})

    def git(self, *args):
        out = subprocess.run(
            ["git", *args], cwd=self.dir, env=GIT_ENV, check=True, capture_output=True, text=True
        )
        return out.stdout.strip()

    def commit(self, files):
        for name, text in files.items():
            path = self.dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def run_script(self, event, before=""):
        env = {**GIT_ENV, "EVENT_NAME": event, "BEFORE": before}
        out = subprocess.run(
            ["bash", str(SCRIPT)], cwd=self.dir, env=env, check=True, capture_output=True, text=True
        )
        return out.stdout.strip()

    def pull_request(self, *commits):
        """PR のブランチに commits を積み、GitHub と同じく main に取り込んだ形にして調べる。"""
        self.git("switch", "-q", "-c", "issue-1-x")
        for files in commits:
            self.commit(files)
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "issue-1-x")
        return self.run_script("pull_request")

    def test_documents_only(self):
        files = {"docs/spec.md": "b", "docs/img/絵 1.png": "b", "CLAUDE.md": "b", "README.md": "b"}
        self.assertEqual(self.pull_request(files), "true")

    def test_program_change(self):
        self.assertEqual(self.pull_request({"docs/spec.md": "b", "src/app.ts": "b"}), "false")

    def test_looks_at_the_whole_pull_request_not_the_last_push(self):
        self.assertEqual(self.pull_request({"src/app.ts": "b"}, {"docs/spec.md": "b"}), "false")

    def test_markdown_outside_docs_may_be_part_of_the_app(self):
        self.assertEqual(self.pull_request({"src/pages/terms.md": "b"}), "false")

    def test_markdown_in_the_places_the_project_added(self):
        self.commit(
            {".github/docs-paths": "# フォルダの README\r\n\nsrc/*/README.md\n  \nnotes/*.md"}
        )
        self.assertEqual(
            self.pull_request({"src/machine/README.md": "b", "src/a/b/README.md": "b"}), "true"
        )

    def test_added_places_count_only_markdown(self):
        self.commit({".github/docs-paths": "src/*"})
        self.assertEqual(self.pull_request({"src/machine/run.ts": "b"}), "false")

    def test_markdown_outside_the_added_places(self):
        self.commit({".github/docs-paths": "src/*/README.md"})
        self.assertEqual(self.pull_request({"src/pages/terms.md": "b"}), "false")

    def test_changing_the_added_places_is_not_documents_only(self):
        self.assertEqual(
            self.pull_request({".github/docs-paths": "src/*", "src/pages/terms.md": "b"}), "false"
        )

    def test_program_under_docs(self):
        self.assertEqual(self.pull_request({"docs/build.mjs": "b"}), "false")

    def test_odd_file_names(self):
        self.assertEqual(self.pull_request({"docs/a\nb.ts": "b"}), "false")

    def test_program_moved_into_docs(self):
        self.git("switch", "-q", "-c", "issue-1-x")
        self.git("mv", "src/app.ts", "docs/app.md")
        self.commit({})
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "issue-1-x")
        self.assertEqual(self.run_script("pull_request"), "false")

    def test_empty_change(self):
        self.assertEqual(self.pull_request({}), "false")

    def test_pull_request_that_is_not_a_merge_commit(self):
        self.commit({"docs/spec.md": "b"})
        self.assertEqual(self.run_script("pull_request"), "false")

    def test_push(self):
        before = self.git("rev-parse", "HEAD")
        self.commit({"docs/spec.md": "b"})
        self.assertEqual(self.run_script("push", before), "true")
        # 一度に複数のコミットが入ったら、差の全体が見えないので動かす
        self.commit({"docs/spec.md": "c"})
        self.assertEqual(self.run_script("push", before), "false")

    def test_unknown_event_or_no_history(self):
        self.commit({"docs/spec.md": "b"})
        self.assertEqual(self.run_script("workflow_dispatch"), "false")
        self.git("checkout", "-q", "--orphan", "new")
        self.commit({"docs/spec.md": "c"})
        self.assertEqual(self.run_script("push"), "false")


class ActionTest(unittest.TestCase):
    def test_every_step_after_the_check_is_skipped_for_documents(self):
        # 手順を足したときに、飛ばす条件を付け忘れないため
        text = (SCRIPT.parent / "action.yml").read_text(encoding="utf-8")
        after = text.split("id: docs", 1)[1].split("\n    - ")[1:]
        self.assertGreaterEqual(len(after), 6)
        for step in after:
            self.assertIn("if: steps.docs.outputs.only != 'true'", step)
