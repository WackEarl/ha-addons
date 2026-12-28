#!/usr/bin/env python3
"""Open an update pull request for one add-on when upstream has a new stable release.

Usage: update_addon.py <beszel_agent|arcane_agent> [--dry-run]

Standard library only. All changes are made in a temporary git worktree of HEAD,
the caller's working tree is never touched. Values from upstream (tag, date,
digest) are used only after they passed a strict format check.
"""

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

MIN_AGE = dt.timedelta(hours=72)
PLATFORMS = {("linux", "amd64"), ("linux", "arm64")}
API = "https://api.github.com"
CI_WORKFLOW = "ci.yml"
AUTHOR_NAME = "Wack Earl"
AUTHOR_EMAIL = "wack.earl@googlemail.com"

NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
TAG_RE = re.compile(rf"v({VERSION})")
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")
INDEX_TYPES = (
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
)


class UpdateError(Exception):
    """The update cannot be prepared safely; no pull request is opened."""


@dataclasses.dataclass(frozen=True)
class Addon:
    slug: str
    title: str
    source: str  # GitHub repository with the releases
    image: str  # image name as written in the Dockerfile
    registry: str
    image_path: str
    token_url: str
    tag_prefix: str  # prefix of the image tag in front of X.Y.Z
    readme: str  # version statement in the README of the add-on
    note: str = ""


ADDONS = {
    addon.slug: addon
    for addon in (
        Addon(
            slug="beszel_agent",
            title="Beszel Agent",
            source="henrygd/beszel",
            image="henrygd/beszel-agent",
            registry="https://registry-1.docker.io",
            image_path="henrygd/beszel-agent",
            token_url="https://auth.docker.io/token?service=registry.docker.io",
            tag_prefix="",
            readme="Beszel agent ({version})",
        ),
        Addon(
            slug="arcane_agent",
            title="Arcane Agent",
            source="getarcaneapp/arcane",
            image="ghcr.io/getarcaneapp/agent",
            registry="https://ghcr.io",
            image_path="getarcaneapp/agent",
            token_url="https://ghcr.io/token?service=ghcr.io",
            tag_prefix="v",
            readme="Arcane-Agent (v{version})",
            note="**Merge only when the Arcane manager runs {version} as well.**",
        ),
    )
}


@dataclasses.dataclass(frozen=True)
class Release:
    version: str
    published: str


def semver(version):
    return tuple(int(part) for part in version.split("."))


# --- upstream -----------------------------------------------------------------


def select_release(releases, current, now):
    """Return the highest stable release that is old enough and newer than current."""
    candidates = []
    for item in releases:
        if item["draft"] or item["prerelease"]:
            continue
        match = TAG_RE.fullmatch(item["tag_name"])
        if not match:
            continue
        published = item["published_at"] or ""
        if not DATE_RE.fullmatch(published):
            raise UpdateError(f"release v{match[1]}: unexpected publication date")
        if now - dt.datetime.fromisoformat(published) < MIN_AGE:
            print(f"skipped v{match[1]}: published {published}, less than 72 hours ago")
            continue
        candidates.append(Release(match[1], published))
    best = max(candidates, key=lambda release: semver(release.version), default=None)
    if best is None or semver(best.version) <= semver(current):
        return None
    return best


def check_index(body, content_type, header_digest):
    """Validate an image index and return its digest."""
    if content_type not in INDEX_TYPES:
        raise UpdateError("the image tag does not point to an image index")
    digest = "sha256:" + hashlib.sha256(body).hexdigest()
    if not DIGEST_RE.fullmatch(header_digest or ""):
        raise UpdateError("the registry returned no valid digest")
    if header_digest != digest:
        raise UpdateError("the digest of the registry does not match the content")
    found = set()
    for manifest in json.loads(body).get("manifests", []):
        platform = manifest.get("platform", {})
        found.add((platform.get("os"), platform.get("architecture")))
    missing = sorted("/".join(platform) for platform in PLATFORMS - found)
    if missing:
        raise UpdateError(f"the image index lacks {', '.join(missing)}")
    return digest


def request(url, *, method="GET", headers=None, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    req.add_header("User-Agent", "ha-addons-update")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.read(), response.headers
    except urllib.error.HTTPError as error:
        detail = error.read(300).decode(errors="replace") if url.startswith(API) else ""
        raise UpdateError(f"{method} {url}: HTTP {error.code} {detail!r}") from error
    except OSError as error:
        raise UpdateError(f"{method} {url}: {error}") from error


def fetch_digest(addon, version):
    scope = urllib.parse.quote(f"repository:{addon.image_path}:pull")
    body, _ = request(f"{addon.token_url}&scope={scope}")
    token = json.loads(body)["token"]
    body, headers = request(
        f"{addon.registry}/v2/{addon.image_path}/manifests/{addon.tag_prefix}{version}",
        headers={"Accept": ", ".join(INDEX_TYPES), "Authorization": f"Bearer {token}"},
    )
    return check_index(
        body, headers.get_content_type(), headers.get("Docker-Content-Digest")
    )


class GitHub:
    """The few REST calls this script needs."""

    def __init__(self, repo, token):
        self.repo = repo
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def call(self, method, path, payload=None):
        body, _ = request(
            API + path, method=method, headers=dict(self.headers), payload=payload
        )
        return json.loads(body) if body else None

    def pages(self, path):
        items, page = [], 1
        while True:
            batch = self.call("GET", f"{path}per_page=100&page={page}")
            items += batch
            if len(batch) < 100:
                return items
            page += 1

    def releases(self, source):
        return self.pages(f"/repos/{source}/releases?")

    def pulls_for_branch(self, branch):
        owner = self.repo.split("/")[0]
        head = urllib.parse.quote(f"{owner}:{branch}")
        return self.pages(f"/repos/{self.repo}/pulls?state=all&head={head}&")

    def open_pulls(self):
        return self.pages(f"/repos/{self.repo}/pulls?state=open&")

    def create_pull(self, title, branch, body):
        payload = {"title": title, "head": branch, "base": "main", "body": body}
        return self.call("POST", f"/repos/{self.repo}/pulls", payload)

    def has_ci_run(self, sha):
        path = f"/repos/{self.repo}/actions/workflows/{CI_WORKFLOW}/runs?head_sha={sha}"
        runs = self.call("GET", path)["workflow_runs"]
        # GitHub creates a run that waits for approval for pull requests opened
        # with GITHUB_TOKEN. It has not tested anything.
        return any(run["conclusion"] != "action_required" for run in runs)

    def start_ci(self, branch):
        path = f"/repos/{self.repo}/actions/workflows/{CI_WORKFLOW}/dispatches"
        self.call("POST", path, {"ref": branch})

    def close_pull(self, number, comment):
        path = f"/repos/{self.repo}"
        self.call("POST", f"{path}/issues/{number}/comments", {"body": comment})
        self.call("PATCH", f"{path}/pulls/{number}", {"state": "closed"})


# --- files --------------------------------------------------------------------


def upstream_re(addon):
    return re.compile(
        rf"^FROM {re.escape(addon.image)}:{re.escape(addon.tag_prefix)}({VERSION})"
        r"@sha256:[0-9a-f]{64} AS upstream$",
        re.MULTILINE,
    )


def current_version(root, addon):
    text = (root / addon.slug / "Dockerfile").read_text(encoding="utf-8")
    matches = upstream_re(addon).findall(text)
    if len(matches) != 1:
        raise UpdateError(
            f"{addon.slug}/Dockerfile: {len(matches)} upstream lines, expected 1"
        )
    return matches[0]


def replace_once(path, pattern, replacement):
    text = path.read_text(encoding="utf-8")
    text, count = re.subn(pattern, lambda _: replacement, text, flags=re.MULTILINE)
    if count != 1:
        raise UpdateError(
            f"{path.parent.name}/{path.name}: {count} matches, expected 1"
        )
    path.write_text(text, encoding="utf-8")


def apply_update(root, addon, version, digest):
    """Write tag, digest and version into the four files of the add-on."""
    current = current_version(root, addon)
    folder = root / addon.slug
    replace_once(
        folder / "Dockerfile",
        upstream_re(addon).pattern,
        f"FROM {addon.image}:{addon.tag_prefix}{version}@{digest} AS upstream",
    )
    replace_once(
        folder / "config.yaml",
        rf'^version: "{re.escape(current)}-[0-9]+"$',
        f'version: "{version}-1"',
    )
    replace_once(
        folder / "README.md",
        re.escape(addon.readme.format(version=current)),
        addon.readme.format(version=version),
    )
    replace_once(
        folder / "CHANGELOG.md",
        r"\A# Changelog\n\n(?=## )",
        f"# Changelog\n\n## {version}-1\n\n"
        f"- Updated the upstream agent from {current} to {version}, "
        "image pinned by digest.\n\n",
    )


def pull_text(addon, current, release, digest):
    link = f"https://github.com/{addon.source}/releases/tag/v{release.version}"
    lines = [
        f"Updates the {addon.title} add-on to a new upstream release.",
        "",
        "| | |",
        "| --- | --- |",
        f"| Old version | {current} |",
        f"| New version | {release.version} |",
        f"| Image | `{addon.image}:{addon.tag_prefix}{release.version}` |",
        f"| Digest | `{digest}` |",
        f"| Published | {release.published} |",
        f"| Release notes | {link} |",
        "",
    ]
    if addon.note:
        lines += [addon.note.format(version=release.version), ""]
    lines.append("Closing this pull request without merging rejects this version.")
    return f"Update {addon.title} to {release.version}-1", "\n".join(lines)


# --- git and pull request -------------------------------------------------------


def git(root, *args, env=None):
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, **(env or {})},
    )
    return result.stdout.strip()


def push_commit(tree, slug, branch, message):
    """Commit the add-on and push it, replacing a leftover branch without a PR."""
    identity = {
        "GIT_AUTHOR_NAME": AUTHOR_NAME,
        "GIT_AUTHOR_EMAIL": AUTHOR_EMAIL,
        "GIT_COMMITTER_NAME": AUTHOR_NAME,
        "GIT_COMMITTER_EMAIL": AUTHOR_EMAIL,
    }
    git(tree, "add", "--", slug)
    git(tree, "commit", "--quiet", "-m", message, env=identity)
    ref = f"refs/heads/{branch}"
    leftover = git(tree, "ls-remote", "origin", ref).split("\t")[0]
    if leftover:
        print(f"replacing {branch} ({leftover}) left by an interrupted run")
    # The lease only allows the state seen above; empty means "must not exist".
    git(tree, "push", "--quiet", f"--force-with-lease={ref}:{leftover}", "origin",
        f"HEAD:{ref}")


def finish_pull(github, addon, version, pull, branch):
    """Start CI and close superseded pull requests. Safe to repeat."""
    if not github.has_ci_run(pull["head"]["sha"]):
        github.start_ci(branch)
        print(f"started CI on {branch}")
    branch_re = re.compile(rf"update/{re.escape(addon.slug)}-({VERSION})")
    for other in github.open_pulls():
        match = branch_re.fullmatch(other["head"]["ref"])
        origin = (other["head"]["repo"] or {}).get("full_name")
        if not match or origin != github.repo:
            continue
        if semver(match[1]) < semver(version):
            github.close_pull(other["number"], f"Superseded by #{pull['number']}.")
            print(f"closed superseded pull request #{other['number']}")


def run(root, addon, github, dry_run, now, digest_of=fetch_digest):
    current = current_version(root, addon)
    print(f"{addon.slug}: current upstream version {current}")
    release = select_release(github.releases(addon.source), current, now)
    if release is None:
        print(f"{addon.slug}: nothing to do, no newer stable release older than 72 hours")
        return
    print(f"{addon.slug}: selected {release.version}, published {release.published}")

    branch = f"update/{addon.slug}-{release.version}"
    if not dry_run:
        pulls = github.pulls_for_branch(branch)
        opened = [pull for pull in pulls if pull["state"] == "open"]
        if opened:
            print(f"{addon.slug}: pull request #{opened[0]['number']} is already open")
            finish_pull(github, addon, release.version, opened[0], branch)
            return
        if pulls:
            print(
                f"{addon.slug}: nothing to do, pull request #{pulls[0]['number']} "
                "for this version was closed"
            )
            return

    digest = digest_of(addon, release.version)
    print(f"{addon.slug}: index digest {digest} (linux/amd64 and linux/arm64 present)")
    title, body = pull_text(addon, current, release, digest)

    with tempfile.TemporaryDirectory() as folder:
        tree = pathlib.Path(folder) / "tree"
        git(root, "worktree", "add", "--quiet", "--detach", str(tree), "HEAD")
        try:
            apply_update(tree, addon, release.version, digest)
            subprocess.run(["scripts/check-versions.sh"], cwd=tree, check=True)
            print(git(tree, "diff"))
            if dry_run:
                print(f"\n--- dry run, no push, no pull request ---\n{title}\n\n{body}")
                return
            push_commit(tree, addon.slug, branch, title)
        finally:
            git(root, "worktree", "remove", "--force", str(tree))

    pull = github.create_pull(title, branch, body)
    print(f"{addon.slug}: opened pull request #{pull['number']}")
    finish_pull(github, addon, release.version, pull, branch)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("addon", choices=sorted(ADDONS))
    parser.add_argument("--dry-run", action="store_true", help="stop after the diff")
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    root = pathlib.Path(__file__).resolve().parent.parent
    github = GitHub(
        os.environ.get("GITHUB_REPOSITORY", "WackEarl/ha-addons"),
        os.environ.get("GH_TOKEN"),
    )
    now = dt.datetime.now(dt.UTC)
    try:
        run(root, ADDONS[args.addon], github, args.dry_run, now)
    except (UpdateError, subprocess.CalledProcessError) as error:
        print(f"{args.addon}: FAILED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
