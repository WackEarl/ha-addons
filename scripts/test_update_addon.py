"""Tests for update_addon.py. No network, fixed sample data."""

import contextlib
import datetime as dt
import hashlib
import io
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

import update_addon as ua

NOW = dt.datetime(2026, 12, 28, 12, 0, 0, tzinfo=dt.UTC)
OLD = "2026-12-01T00:00:00Z"
OLD_DIGEST = "sha256:" + "a" * 64
NEW_DIGEST = "sha256:" + "b" * 64
REPO = pathlib.Path(__file__).resolve().parent.parent
BESZEL = ua.ADDONS["beszel_agent"]
ARCANE = ua.ADDONS["arcane_agent"]

SAMPLES = {
    "beszel_agent": {
        "Dockerfile": f"FROM henrygd/beszel-agent:0.21.2@{OLD_DIGEST} AS upstream\n\n"
        f"FROM ghcr.io/home-assistant/base:3.24@{OLD_DIGEST}\n",
        "config.yaml": 'name: Beszel Agent\nversion: "0.21.2-3"\nslug: beszel_agent\n',
        "README.md": "# Beszel Agent\n\nBeszel agent (0.21.2) for Home Assistant OS.\n",
        "CHANGELOG.md": "# Changelog\n\n## 0.21.2-3\n\n- Old entry.\n",
    },
    "arcane_agent": {
        "Dockerfile": f"FROM ghcr.io/getarcaneapp/agent:v3.4.2@{OLD_DIGEST} AS upstream\n"
        f"\nFROM ghcr.io/home-assistant/base:3.24@{OLD_DIGEST}\n",
        "config.yaml": 'name: Arcane Agent\nversion: "3.4.2-1"\nslug: arcane_agent\n',
        "README.md": "# Arcane Agent\n\nArcane-Agent (v3.4.2) für Home Assistant OS.\n",
        "CHANGELOG.md": "# Changelog\n\n## 3.4.2-1\n\n- Old entry.\n",
    },
}


def release(tag, published=OLD, draft=False, prerelease=False):
    return {
        "tag_name": tag,
        "published_at": published,
        "draft": draft,
        "prerelease": prerelease,
    }


def write_samples(root):
    for slug, files in SAMPLES.items():
        (root / slug).mkdir()
        for name, text in files.items():
            (root / slug / name).write_text(text, encoding="utf-8")


class QuietTest(unittest.TestCase):
    def setUp(self):
        self.log = io.StringIO()
        redirect = contextlib.redirect_stdout(self.log)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name)


class SelectReleaseTest(QuietTest):
    def select(self, *releases, current="0.21.2"):
        found = ua.select_release(releases, current, NOW)
        return found and found.version

    def test_draft_and_prerelease_are_skipped(self):
        self.assertEqual(
            self.select(
                release("v0.24.0", draft=True),
                release("v0.23.0", prerelease=True),
                release("v0.22.0"),
            ),
            "0.22.0",
        )

    def test_draft_without_date_is_skipped(self):
        self.assertIsNone(self.select(release("v0.24.0", published=None, draft=True)))

    def test_too_young_release_falls_back_to_the_next_older_one(self):
        self.assertEqual(
            self.select(
                release("v0.23.0", published="2026-12-25T12:00:01Z"),
                release("v0.22.0"),
            ),
            "0.22.0",
        )

    def test_exactly_72_hours_is_old_enough(self):
        self.assertEqual(
            self.select(release("v0.23.0", published="2026-12-25T12:00:00Z")), "0.23.0"
        )

    def test_versions_are_compared_as_numbers(self):
        self.assertEqual(
            self.select(release("v0.21.9"), release("v0.21.10"), release("v0.21.8")),
            "0.21.10",
        )

    def test_same_version_and_downgrade_give_nothing(self):
        self.assertIsNone(self.select(release("v0.21.2"), release("v0.21.1")))
        self.assertIsNone(self.select())

    def test_invalid_tags_are_ignored(self):
        tags = ("0.22.0", "v0.22", "v0.22.0-rc1", "v0.022.0", "v0.22.0\n", "x/v0.22.0",
                "v0.22.0;id", "v٣.0.0")
        self.assertIsNone(self.select(*(release(tag) for tag in tags)))

    def test_invalid_date_is_an_error(self):
        with self.assertRaises(ua.UpdateError):
            self.select(release("v0.22.0", published="yesterday"))


class CheckIndexTest(unittest.TestCase):
    def index(self, *architectures):
        manifests = [
            {"platform": {"os": "linux", "architecture": name}} for name in architectures
        ]
        body = json.dumps({"manifests": manifests}).encode()
        return body, "sha256:" + hashlib.sha256(body).hexdigest()

    def test_valid_index(self):
        body, digest = self.index("amd64", "arm64", "arm")
        self.assertEqual(ua.check_index(body, ua.INDEX_TYPES[0], digest), digest)

    def test_missing_platform(self):
        body, digest = self.index("amd64")
        with self.assertRaisesRegex(ua.UpdateError, "linux/arm64"):
            ua.check_index(body, ua.INDEX_TYPES[0], digest)

    def test_missing_or_wrong_digest(self):
        body, _ = self.index("amd64", "arm64")
        for digest in (None, "", OLD_DIGEST):
            with self.subTest(digest=digest), self.assertRaises(ua.UpdateError):
                ua.check_index(body, ua.INDEX_TYPES[0], digest)

    def test_single_platform_manifest(self):
        body, digest = self.index("amd64", "arm64")
        with self.assertRaises(ua.UpdateError):
            ua.check_index(body, "application/vnd.oci.image.manifest.v1+json", digest)


class ApplyUpdateTest(QuietTest):
    def setUp(self):
        super().setUp()
        write_samples(self.root)

    def read(self, slug, name):
        return (self.root / slug / name).read_text(encoding="utf-8")

    def test_both_addons(self):
        for addon, current, version in (
            (BESZEL, "0.21.2", "0.22.0"),
            (ARCANE, "3.4.2", "3.5.0"),
        ):
            with self.subTest(addon=addon.slug):
                before = SAMPLES[addon.slug]
                ua.apply_update(self.root, addon, version, NEW_DIGEST)
                self.assertEqual(
                    self.read(addon.slug, "Dockerfile"),
                    before["Dockerfile"]
                    .replace(current, version)
                    .replace(OLD_DIGEST, NEW_DIGEST, 1),
                )
                self.assertIn(
                    f'\nversion: "{version}-1"\n', self.read(addon.slug, "config.yaml")
                )
                self.assertEqual(
                    self.read(addon.slug, "README.md"),
                    before["README.md"].replace(current, version),
                )
                self.assertEqual(
                    self.read(addon.slug, "CHANGELOG.md"),
                    before["CHANGELOG.md"].replace(
                        "# Changelog\n",
                        f"# Changelog\n\n## {version}-1\n\n- Updated the upstream agent "
                        f"from {current} to {version}, image pinned by digest.\n",
                        1,
                    ),
                )

    def test_missing_match_aborts(self):
        for name in SAMPLES["beszel_agent"]:
            with self.subTest(file=name):
                path = self.root / "beszel_agent" / name
                path.write_text("nothing here\n", encoding="utf-8")
                with self.assertRaisesRegex(ua.UpdateError, name):
                    ua.apply_update(self.root, BESZEL, "0.22.0", NEW_DIGEST)
                shutil.rmtree(self.root / "beszel_agent")
                shutil.rmtree(self.root / "arcane_agent")
                write_samples(self.root)

    def test_double_match_aborts(self):
        path = self.root / "beszel_agent" / "README.md"
        path.write_text(path.read_text(encoding="utf-8") * 2, encoding="utf-8")
        with self.assertRaisesRegex(ua.UpdateError, "2 matches"):
            ua.apply_update(self.root, BESZEL, "0.22.0", NEW_DIGEST)

    def test_files_of_this_repository_can_be_updated(self):
        for addon in ua.ADDONS.values():
            with self.subTest(addon=addon.slug):
                shutil.rmtree(self.root / addon.slug)
                shutil.copytree(REPO / addon.slug, self.root / addon.slug)
                ua.apply_update(self.root, addon, "999.0.0", NEW_DIGEST)
                self.assertEqual(ua.current_version(self.root, addon), "999.0.0")


class FakeGitHub:
    repo = "WackEarl/ha-addons"

    def __init__(self, pulls=(), releases=(), create_fails=False):
        self.pulls = list(pulls)
        self.release_list = list(releases)
        self.create_fails = create_fails
        self.calls = []
        self.ci_runs = set()

    def releases(self, _source):
        return self.release_list

    def pulls_for_branch(self, branch):
        return [pull for pull in self.pulls if pull["head"]["ref"] == branch]

    def open_pulls(self):
        return [pull for pull in self.pulls if pull["state"] == "open"]

    def create_pull(self, title, branch, body):
        if self.create_fails:
            raise ua.UpdateError("HTTP 403")
        self.calls.append(("create", branch))
        self.title, self.body = title, body
        self.pulls.append(pull(9, branch))
        return self.pulls[-1]

    def has_ci_run(self, sha):
        return sha in self.ci_runs

    def start_ci(self, branch):
        self.calls.append(("ci", branch))

    def close_pull(self, number, comment):
        self.calls.append(("close", number, comment))


def pull(number, branch, state="open", repo="WackEarl/ha-addons"):
    head = {"ref": branch, "sha": f"sha{number}", "repo": {"full_name": repo}}
    return {"number": number, "state": state, "head": head}


class RunTest(QuietTest):
    """The whole flow against a local bare repository and a fake GitHub API."""

    BRANCH = "update/arcane_agent-3.5.0"

    def setUp(self):
        super().setUp()
        self.origin = self.root / "origin.git"
        self.work = self.root / "work"
        self.work.mkdir()
        write_samples(self.work)
        (self.work / "scripts").mkdir()
        shutil.copy2(REPO / "scripts" / "check-versions.sh", self.work / "scripts")
        subprocess.run(["git", "init", "-q", "--bare", self.origin], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.work], check=True)
        ua.git(self.work, "config", "user.name", "Test")
        ua.git(self.work, "config", "user.email", "test@example.invalid")
        ua.git(self.work, "remote", "add", "origin", str(self.origin))
        ua.git(self.work, "add", ".")
        ua.git(self.work, "commit", "-q", "-m", "Initial")
        ua.git(self.work, "push", "-q", "origin", "main")

    def run_update(self, github, dry_run=False, digest_of=lambda *_: NEW_DIGEST):
        github.release_list = [release("v3.5.0")]
        ua.run(self.work, ARCANE, github, dry_run, NOW, digest_of)

    def branches(self):
        return ua.git(self.origin, "for-each-ref", "--format=%(refname:short)").split()

    def test_opens_pull_request_then_starts_ci_then_closes_the_older_one(self):
        github = FakeGitHub(
            [
                pull(3, "update/arcane_agent-3.4.10"),
                pull(4, "update/beszel_agent-0.1.0"),
                pull(5, "update/arcane_agent-3.6.0"),
                pull(6, "update/arcane_agent-3.4.9", repo="someone/ha-addons"),
            ]
        )
        self.run_update(github)
        self.assertEqual(
            github.calls,
            [
                ("create", self.BRANCH),
                ("ci", self.BRANCH),
                ("close", 3, "Superseded by #9."),
            ],
        )
        self.assertEqual(
            ua.git(self.origin, "log", "-1", "--format=%an <%ae> / %cn <%ce>|%B", self.BRANCH),
            "Wack Earl <wack.earl@googlemail.com> / Wack Earl <wack.earl@googlemail.com>"
            "|Update Arcane Agent to 3.5.0-1",
        )
        for text in ("3.4.2", "3.5.0", NEW_DIGEST, OLD, "Arcane manager runs 3.5.0",
                     "https://github.com/getarcaneapp/arcane/releases/tag/v3.5.0"):
            self.assertIn(text, github.body)
        self.assertEqual(ua.git(self.work, "status", "--porcelain"), "")

    def test_existing_pull_request_is_left_alone(self):
        for state in ("open", "closed"):
            with self.subTest(state=state):
                github = FakeGitHub([pull(7, self.BRANCH, state)])
                github.ci_runs.add("sha7")
                self.run_update(github)
                self.assertEqual(github.calls, [])
                self.assertEqual(self.branches(), ["main"])

    def test_open_pull_request_without_ci_run_gets_one(self):
        github = FakeGitHub([pull(7, self.BRANCH)])
        self.run_update(github)
        self.assertEqual(github.calls, [("ci", self.BRANCH)])

    def test_run_interrupted_between_push_and_pull_request_is_resumed(self):
        with self.assertRaises(ua.UpdateError):
            self.run_update(FakeGitHub([pull(3, "update/arcane_agent-3.4.10")],
                                       create_fails=True))
        self.assertIn(self.BRANCH, self.branches())
        ua.git(self.work, "commit", "-q", "--allow-empty", "-m", "Main moved on")
        github = FakeGitHub()
        self.run_update(github)
        self.assertEqual(github.calls, [("create", self.BRANCH), ("ci", self.BRANCH)])
        self.assertEqual(
            ua.git(self.origin, "rev-parse", f"{self.BRANCH}^"),
            ua.git(self.work, "rev-parse", "HEAD"),
        )

    def test_digest_error_opens_nothing(self):
        def broken(*_):
            raise ua.UpdateError("no digest")

        github = FakeGitHub()
        with self.assertRaises(ua.UpdateError):
            self.run_update(github, digest_of=broken)
        self.assertEqual(github.calls, [])
        self.assertEqual(self.branches(), ["main"])

    def test_dry_run_changes_nothing(self):
        github = FakeGitHub()
        self.run_update(github, dry_run=True)
        self.assertEqual(github.calls, [])
        self.assertEqual(self.branches(), ["main"])
        self.assertEqual(ua.git(self.work, "status", "--porcelain"), "")
        self.assertIn('+version: "3.5.0-1"', self.log.getvalue())


class HasCiRunTest(unittest.TestCase):
    def test_run_waiting_for_approval_does_not_count(self):
        github = ua.GitHub("o/r", None)
        for conclusion, expected in (("action_required", False), (None, True),
                                     ("success", True), ("failure", True)):
            with self.subTest(conclusion=conclusion):
                runs = {"workflow_runs": [{"conclusion": conclusion}]}
                github.call = lambda *_, runs=runs: runs
                self.assertIs(github.has_ci_run("abc"), expected)


if __name__ == "__main__":
    unittest.main()
