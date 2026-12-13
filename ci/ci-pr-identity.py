#!/usr/bin/env python3
"""Verify the checked-out prospective merge before admitting PR test evidence."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}\Z")


def require(ok):
    if not ok:
        raise ValueError("Invalid CI source identity")


def verify(env, git):
    event = env.get("GITHUB_EVENT_NAME")
    require(event in ("pull_request", "workflow_dispatch", "push"))
    sha = env.get("GITHUB_SHA", "")
    require(SHA.fullmatch(sha) and git("rev-parse", "HEAD").strip() == sha)
    if event != "pull_request":
        return
    path = Path(env["GITHUB_EVENT_PATH"])
    require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024)
    payload = json.loads(path.read_text(encoding="utf-8"))
    pr = payload["pull_request"]
    base, head = pr["base"], pr["head"]
    require(base["repo"]["full_name"] == env["GITHUB_REPOSITORY"])
    require(base["ref"] in ("dev", "main"))
    require(SHA.fullmatch(base["sha"]) and SHA.fullmatch(head["sha"]))
    parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()
    require(parents == [sha, base["sha"], head["sha"]])


def main():
    try:
        verify(os.environ, lambda *args: subprocess.check_output(
            ["git", *args], text=True, stderr=subprocess.DEVNULL, timeout=15))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("CI source identity could not be established.", file=sys.stderr)
        return 1
    print("CI source identity verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
