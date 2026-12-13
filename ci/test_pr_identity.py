"""Verify the exact prospective integration identity and fail-closed inputs."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("ci_identity", Path(__file__).with_name("ci-pr-identity.py"))
identity = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(identity)

MERGE, BASE, HEAD = ("a" * 40, "b" * 40, "c" * 40)


class SourceIdentityTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "event.json"
        self.event = {"pull_request": {
            "base": {"sha": BASE, "ref": "dev", "repo": {"full_name": "example/service"}},
            "head": {"sha": HEAD},
        }}
        self.env = {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_SHA": MERGE,
                    "GITHUB_REPOSITORY": "example/service", "GITHUB_EVENT_PATH": str(self.path)}
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.event), encoding="utf-8")

    def git(self, *args):
        return MERGE if args[0] == "rev-parse" else f"{MERGE} {BASE} {HEAD}"

    def test_exact_merge_both_permanent_branches(self):
        for branch in ("dev", "main"):
            self.event["pull_request"]["base"]["ref"] = branch
            self.save()
            identity.verify(self.env, self.git)

    def test_changed_checkout_or_parent_sequence_rejected(self):
        for value in (HEAD, BASE, "d" * 40):
            with self.subTest(value=value), self.assertRaises(ValueError):
                identity.verify(self.env, lambda *args: value)
        for parents in (f"{MERGE} {HEAD} {BASE}", f"{MERGE} {BASE}",
                        f"{MERGE} {BASE} {HEAD} {BASE}", f"{MERGE} {'d' * 40} {HEAD}"):
            with self.subTest(parents=parents), self.assertRaises(ValueError):
                identity.verify(self.env, lambda *args: MERGE if args[0] == "rev-parse" else parents)

    def test_wrong_repository_branch_or_payload_rejected(self):
        for repo, branch in (("other/service", "dev"), ("example/service", "task")):
            self.event["pull_request"]["base"]["repo"]["full_name"] = repo
            self.event["pull_request"]["base"]["ref"] = branch
            self.save()
            with self.assertRaises(ValueError):
                identity.verify(self.env, self.git)
        self.path.write_text("invalid json", encoding="utf-8")
        with self.assertRaises(ValueError):
            identity.verify(self.env, self.git)
        self.path.unlink()
        with self.assertRaises(ValueError):
            identity.verify(self.env, self.git)

    def test_manual_and_direct_commit_validation_without_pr_evidence(self):
        for event in ("workflow_dispatch", "push"):
            env = {"GITHUB_EVENT_NAME": event, "GITHUB_SHA": MERGE}
            identity.verify(env, self.git)
            with self.assertRaises(ValueError):
                identity.verify(env, lambda *args: HEAD)
        with self.assertRaises(ValueError):
            identity.verify({"GITHUB_EVENT_NAME": "release", "GITHUB_SHA": MERGE}, self.git)


if __name__ == "__main__":
    unittest.main()
