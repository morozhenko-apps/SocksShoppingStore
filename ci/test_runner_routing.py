from pathlib import Path
import importlib.util
import os
import json
import zipfile
import tempfile
import unittest
from unittest.mock import patch

TEXT = Path(".github/workflows/test-and-report.yml").read_text(encoding="utf-8")
SPEC = importlib.util.spec_from_file_location("candidate", Path(__file__).with_name("release_candidate.py"))
candidate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(candidate)


class WorkflowTest(unittest.TestCase):
    def test_native_pr_external_push_and_hosted_only(self):
        self.assertIn("branches: [main, dev]", TEXT)
        self.assertNotIn("\n  push:\n", TEXT)
        self.assertIn("preflight-pr-v1:{0}:{1}", TEXT)
        self.assertIn("python3 ci/ci-pr-identity.py", TEXT)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", TEXT)
        self.assertNotIn("runs-on: $", TEXT)
        self.assertEqual(TEXT.count("runs-on: ubuntu-latest"), 7)

    def test_aggregate_gate_precedes_delivery(self):
        build, tail = TEXT.split("\n  quality-gate:\n", 1)
        self.assertNotIn("azure/webapps-deploy", build)
        self.assertNotIn("peaceiris/actions-gh-pages", build)
        self.assertIn("retention-days: 1", build)
        self.assertEqual(build.count("bash ci/run-ui-coverage.sh"), 1)
        self.assertNotIn('TestCategory=UI-Smoke', build)
        self.assertIn("needs: [main-tests, quality-gate]", tail)
        self.assertEqual(tail.count("needs.quality-gate.result == 'success'"), 2)
        self.assertIn("needs.deliver-pages.result == 'success' && needs.deliver-azure.result == 'success'", tail)
        self.assertIn("artifact-ids: ${{ needs.main-tests.outputs.artifact-id }}", tail)
        self.assertIn("github.ref_type == 'branch' && inputs.run_ui == 'true'", tail)
        self.assertIn("azure-admission", tail)

    def test_quality_and_public_artifact_boundary(self):
        self.assertIn("NU1903%3BNU1904", TEXT)
        self.assertIn("coverlet.runsettings", TEXT)
        self.assertIn("coverage-ui/coverage.cobertura.xml", TEXT)
        self.assertNotIn("Coverage Unavailable", TEXT)
        self.assertNotIn("COVERAGE_FAILED", TEXT)
        self.assertEqual(TEXT.split("\n  manual-ui:\n", 1)[0].count("actions/upload-artifact@"), 1)
        self.assertIn("name: allure-results-ui", TEXT.split("\n  manual-ui:\n", 1)[1])
        self.assertIn("release-candidate/manifest.json", TEXT)


class CandidateTest(unittest.TestCase):
    def test_reject_secret_and_debug_files(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "appsettings.json"
            p.write_text('{"Stripe":{"SecretKey":"test-placeholder"}}')
            with self.assertRaises(ValueError):
                candidate.app_config([(p, p.name)])
            p.write_text('{"Stripe":{"SecretKey":""}}')
            candidate.app_config([(p, p.name)])
            with self.assertRaises(ValueError):
                candidate.app_config([(p, "app.pdb")])

    def test_previous_delivery_missing_evidence_and_attempt(self):
        env = {"GITHUB_SHA": "a" * 40, "GITHUB_REF_NAME": "v1.2.3", "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "1"}
        current = {"id": 7, "head_branch": "v1.2.3"}
        with patch.dict(os.environ, env), patch.object(candidate, "api", return_value={"total_count": 1, "workflow_runs": [current]}):
            self.assertTrue(candidate.previous_delivery_is_clear("Deliver app to Azure"))
            with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}):
                with self.assertRaises(ValueError):
                    candidate.previous_delivery_is_clear("Deliver app to Azure")
        run = {"id": 6, "head_branch": "v1.2.3", "status": "completed", "run_attempt": 1}
        jobs = {"total_count": 1, "jobs": [{"name": "Deliver app to Azure", "steps": [
            {"name": "Deploy to Azure App Service", "conclusion": "failure"}]}]}
        with patch.dict(os.environ, env), patch.object(candidate, "api", side_effect=[{"total_count": 2, "workflow_runs": [current, run]}, jobs]):
            with self.assertRaises(ValueError):
                candidate.previous_delivery_is_clear("Deliver app to Azure")

    def test_missing_current_run_is_not_reusable(self):
        env = {"GITHUB_SHA": "a" * 40, "GITHUB_REF_NAME": "v1.2.3", "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "1"}
        with patch.dict(os.environ, env), patch.object(candidate, "api", return_value={"total_count": 0, "workflow_runs": []}):
            with self.assertRaises(ValueError):
                candidate.previous_delivery_is_clear("Deliver app to Azure")

    def test_archive_roundtrip_and_changed_bytes(self):
        env = {"GITHUB_SHA": "a" * 40, "GITHUB_REF_NAME": "v1.2.3"}
        cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, env):
            try:
                os.chdir(work)
                Path("publish").mkdir()
                Path("publish/SocksShoppingStore.dll").write_bytes(b"fixture")
                for name in ("site/index.html", "site/allure/index.html", "site/coverage/index.html"):
                    path = Path(name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("fixture")
                candidate.build()
                candidate.verify()
                Path("site").rename("original-site")
                candidate.extract_reports()
                self.assertEqual(Path("site/allure/index.html").read_text(), "fixture")
                with (candidate.ROOT / "app.zip").open("ab") as stream:
                    stream.write(b"changed")
                with self.assertRaises(ValueError):
                    candidate.verify()
            finally:
                os.chdir(cwd)

    def test_config_checks_nested_and_case_insensitive_duplicate_settings(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "settings.json"
            for content in (
                '{"Stripe":{"SecretKey":"fixture"}}',
                '{"Stripe":{"SecretKey":"","secretkey":"fixture"}}',
                '{"Stripe":{"SecretKey":"fixture","SecretKey":""}}',
            ):
                p.write_text(content)
                with self.subTest(content=content), self.assertRaises(ValueError):
                    candidate.app_config([(p, "nested/appsettings.Production.json")])
            p.write_text('{"Stripe":{"SecretKey":""}}')
            candidate.app_config([(p, "nested/appsettings.Production.json")])

    def test_cleanup_exact_inventory_and_idempotency(self):
        env = {"ARTIFACT_ID": "3", "GITHUB_RUN_ID": "7",
               "GITHUB_SHA": "a" * 40, "GITHUB_REF_NAME": "v1.2.3"}
        rows = [{"id": n, "workflow_run": {"id": 7, "head_sha": "a" * 40},
                 "name": f"socks-release-7-{attempt}"}
                for n, attempt in ((2, 1), (3, 2))]
        deleted = []

        def api(path, method="GET", missing=False):
            if path.startswith("/actions/runs/7/artifacts?"):
                return {"total_count": len(rows), "artifacts": list(rows)}
            ident = int(path.rsplit("/", 1)[1])
            if method == "DELETE":
                deleted.append(ident)
                rows[:] = [row for row in rows if row["id"] != ident]
                return None
            return next((row for row in rows if row["id"] == ident), None)

        with patch.dict(os.environ, env), patch.object(candidate, "api", side_effect=api):
            candidate.cleanup()
            self.assertEqual(deleted, [2, 3])
            self.assertEqual(rows, [])
            candidate.cleanup()
            self.assertEqual(deleted, [2, 3])

    def test_cleanup_refuses_invalid_inventory_before_delete(self):
        env = {"ARTIFACT_ID": "3", "GITHUB_RUN_ID": "7",
               "GITHUB_SHA": "a" * 40, "GITHUB_REF_NAME": "v1.2.3"}
        valid = {"id": 3, "workflow_run": {"id": 7, "head_sha": "a" * 40},
                 "name": "socks-release-7-2"}
        for invalid in (
            valid | {"id": 4, "name": "unrelated"},
            valid | {"id": 4},
            valid | {"name": "socks-release-7-1"},
            valid | {"id": 4, "name": "socks-release-7-1",
                     "workflow_run": {"id": 8, "head_sha": "a" * 40}},
            valid | {"id": 4, "name": "socks-release-7-1",
                     "workflow_run": {"id": 7, "head_sha": "b" * 40}},
        ):
            with self.subTest(invalid=invalid), patch.dict(os.environ, env), patch.object(
                    candidate, "api", side_effect=[valid, {"total_count": 2, "artifacts": [valid, invalid]}]) as mock:
                with self.assertRaises(ValueError):
                    candidate.cleanup()
                self.assertFalse(any(call.kwargs.get("method") == "DELETE" for call in mock.call_args_list))


if __name__ == "__main__":
    unittest.main()
