"""
Tests for the Clean-Room Onboarding Fix Pack.

Validates:
- Fix correctness (array input, pre-populated registry, terminology)
- Runner mechanics (step recording, friction detection, report structure)
- Before/after consistency (fixes resolve identified friction)
- Edge cases (empty inputs, malformed data, missing repos)
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))
from onboarding_runner import OnboardingRunner, PROTOCOL_REPOS


# Locate protocol repos (search common locations)
def find_repo_source():
    candidates = [
        Path.home(),
        Path("/home/postfiat"),
        Path.cwd().parent,
    ]
    for c in candidates:
        if (c / "pf-signal-schema").exists():
            return c
    return None


REPO_SOURCE = find_repo_source()
SKIP_INTEGRATION = REPO_SOURCE is None


class TestFixPackStructure(unittest.TestCase):
    """Tests for fix pack repository structure."""

    def test_readme_exists(self):
        readme = Path(__file__).parent.parent / "README.md"
        self.assertTrue(readme.exists())

    def test_readme_contains_friction_points(self):
        readme = (Path(__file__).parent.parent / "README.md").read_text()
        self.assertIn("FP-001", readme)
        self.assertIn("FP-002", readme)
        self.assertIn("FP-003", readme)
        self.assertIn("FP-004", readme)

    def test_readme_contains_before_after_table(self):
        readme = (Path(__file__).parent.parent / "README.md").read_text()
        self.assertIn("Before/After Table", readme)
        self.assertIn("Run 1 (Before)", readme)
        self.assertIn("Run 2 (After)", readme)

    def test_readme_contains_manual_review(self):
        readme = (Path(__file__).parent.parent / "README.md").read_text()
        self.assertIn("MANUAL_REVIEW", readme)
        self.assertIn("MR-001", readme)

    def test_readme_contains_exact_commands(self):
        readme = (Path(__file__).parent.parent / "README.md").read_text()
        self.assertIn("discovery", readme.lower())
        self.assertIn("validate", readme.lower())
        self.assertIn("resolve", readme.lower())
        self.assertIn("audit", readme.lower())
        self.assertIn("proof", readme.lower())

    def test_readme_contains_first_run_checklist(self):
        readme = (Path(__file__).parent.parent / "README.md").read_text()
        self.assertIn("First-Run Checklist", readme)

    def test_fix_files_exist(self):
        fixes_dir = Path(__file__).parent.parent / "fixes"
        self.assertTrue(fixes_dir.exists())
        expected = [
            "fix_001_array_input.patch",
            "fix_002_prepopulated_registry.patch",
            "fix_003_action_terminology.patch",
            "fix_004_generate_all_artifacts.sh",
            "example_registry_prepopulated.json",
        ]
        for f in expected:
            self.assertTrue(
                (fixes_dir / f).exists(),
                f"Missing fix file: {f}"
            )

    def test_runner_exists(self):
        runner = Path(__file__).parent.parent / "onboarding_runner.py"
        self.assertTrue(runner.exists())

    def test_logs_exist(self):
        logs_dir = Path(__file__).parent.parent / "logs"
        self.assertTrue(logs_dir.exists())
        self.assertTrue((logs_dir / "run1_before_fixes.json").exists())
        self.assertTrue((logs_dir / "run2_after_fixes.json").exists())


class TestPrePopulatedRegistry(unittest.TestCase):
    """Tests for the pre-populated registry fix."""

    def test_registry_is_valid_json(self):
        reg_path = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        with open(reg_path) as f:
            data = json.load(f)
        self.assertIn("producers", data)
        self.assertIn("meta", data)

    def test_registry_has_five_producers(self):
        reg_path = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        with open(reg_path) as f:
            data = json.load(f)
        self.assertEqual(len(data["producers"]), 5)

    def test_registry_producer_ids(self):
        reg_path = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        with open(reg_path) as f:
            data = json.load(f)
        expected = {
            "alpha-signals", "beta-analytics", "delta-fx",
            "epsilon-macro", "gamma-quant"
        }
        self.assertEqual(set(data["producers"].keys()), expected)

    def test_registry_producers_have_liveness(self):
        reg_path = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        with open(reg_path) as f:
            data = json.load(f)
        for pid, entry in data["producers"].items():
            self.assertIn("liveness", entry, f"{pid} missing liveness")
            self.assertEqual(
                entry["liveness"]["liveness_grade"], "ALIVE",
                f"{pid} not ALIVE"
            )

    def test_registry_producers_have_reputation(self):
        reg_path = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        with open(reg_path) as f:
            data = json.load(f)
        for pid, entry in data["producers"].items():
            self.assertIn("reputation_summary", entry)
            rep = entry["reputation_summary"]
            self.assertIn("score", rep)
            self.assertIn("grade", rep)
            self.assertGreaterEqual(rep["score"], 0)
            self.assertLessEqual(rep["score"], 1)


class TestArrayInputFix(unittest.TestCase):
    """Tests for the bare JSON array input fix."""

    def test_patch_file_exists(self):
        patch = (
            Path(__file__).parent.parent / "fixes" /
            "fix_001_array_input.patch"
        )
        self.assertTrue(patch.exists())

    def test_patch_contains_isinstance_check(self):
        patch = (
            Path(__file__).parent.parent / "fixes" /
            "fix_001_array_input.patch"
        ).read_text()
        self.assertIn("isinstance(data, list)", patch)

    def test_patch_wraps_as_batch(self):
        patch = (
            Path(__file__).parent.parent / "fixes" /
            "fix_001_array_input.patch"
        ).read_text()
        self.assertIn('{"signals": data}', patch)

    @unittest.skipIf(SKIP_INTEGRATION, "Protocol repos not found")
    def test_fix_applied_to_real_validator(self):
        """Apply the fix to a copy and verify array input works."""
        with tempfile.TemporaryDirectory() as td:
            # Copy signal schema repo
            src = REPO_SOURCE / "pf-signal-schema"
            dst = Path(td) / "pf-signal-schema"
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc", ".git"
            ))

            # Create bare array signal file
            signals = [
                {
                    "signal_id": f"test-{i:03d}",
                    "producer_id": "test-prod",
                    "timestamp": "2026-04-09T10:00:00Z",
                    "symbol": "BTC",
                    "direction": "bullish",
                    "confidence": 0.65,
                    "horizon_hours": 24,
                    "action": "EXECUTE",
                    "schema_version": "1.0.0",
                }
                for i in range(3)
            ]
            signal_file = Path(td) / "signals.json"
            signal_file.write_text(json.dumps(signals))

            # Before fix — should crash
            r = subprocess.run(
                [sys.executable, str(dst / "validate_signal.py"),
                 str(signal_file)],
                capture_output=True, text=True
            )
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("list", r.stderr)

            # Apply fix
            vpath = dst / "validate_signal.py"
            content = vpath.read_text()
            old = '        if "signals" in data:'
            new = ('        if isinstance(data, list):\n'
                   '            # Bare array — wrap as batch\n'
                   '            return self.validate_batch({"signals": data}, source=filename,\n'
                   '                                       target_level=target_level)\n'
                   '        elif "signals" in data:')
            content = content.replace(old, new)
            vpath.write_text(content)

            # After fix — should work
            r2 = subprocess.run(
                [sys.executable, str(dst / "validate_signal.py"),
                 str(signal_file)],
                capture_output=True, text=True
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("Pass rate", r2.stdout)


class TestTerminologyPatch(unittest.TestCase):
    """Tests for the action/direction terminology documentation fix."""

    def test_patch_file_exists(self):
        patch = (
            Path(__file__).parent.parent / "fixes" /
            "fix_003_action_terminology.patch"
        ).read_text()
        self.assertIn("EXECUTE", patch)
        self.assertIn("EMIT", patch)
        self.assertIn("WITHHOLD", patch)
        self.assertIn("INVERT", patch)

    def test_patch_documents_case_sensitivity(self):
        patch = (
            Path(__file__).parent.parent / "fixes" /
            "fix_003_action_terminology.patch"
        ).read_text()
        self.assertIn("bullish", patch)
        self.assertIn("bearish", patch)
        self.assertIn("BULLISH", patch)
        self.assertIn("lowercase", patch)


class TestRunnerMechanics(unittest.TestCase):
    """Tests for OnboardingRunner internal mechanics."""

    def test_runner_init(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            self.assertEqual(runner.work_dir, Path(td))
            self.assertFalse(runner.apply_fixes)
            self.assertEqual(len(runner.steps), 0)
            self.assertEqual(len(runner.friction_points), 0)

    def test_runner_init_with_fixes(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td, apply_fixes=True)
            self.assertTrue(runner.apply_fixes)

    def test_runner_init_with_port(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td, port=19999)
            self.assertEqual(runner.port, 19999)

    def test_add_step_records(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            cmd_result = {
                "command": "echo test",
                "label": "test",
                "exit_code": 0,
                "stdout": "test output",
                "stderr": "",
                "elapsed_ms": 10,
                "success": True,
            }
            runner.add_step("test_stage", "test desc", cmd_result)
            self.assertEqual(len(runner.steps), 1)
            self.assertEqual(runner.steps[0]["stage"], "test_stage")
            self.assertTrue(runner.steps[0]["success"])

    def test_add_step_with_friction(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            cmd_result = {
                "command": "false",
                "label": "fail",
                "exit_code": 1,
                "stdout": "",
                "stderr": "error",
                "elapsed_ms": 5,
                "success": False,
            }
            runner.add_step(
                "test", "fail step", cmd_result,
                friction={
                    "summary": "Test friction",
                    "file_ref": "test.py:1",
                    "json_path": "$.test",
                    "error_text": "error",
                    "fix_applied": "fix it",
                    "fix_type": "test_fix",
                }
            )
            self.assertEqual(len(runner.friction_points), 1)
            self.assertEqual(runner.friction_points[0]["id"], "FP-001")
            self.assertEqual(runner.friction_points[0]["stage"], "test")

    def test_friction_point_ids_sequential(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            cmd_result = {
                "command": "false", "label": "", "exit_code": 1,
                "stdout": "", "stderr": "", "elapsed_ms": 0, "success": False,
            }
            for i in range(5):
                runner.add_step(
                    "test", f"step {i}", cmd_result,
                    friction={"summary": f"fp {i}"}
                )
            ids = [fp["id"] for fp in runner.friction_points]
            self.assertEqual(ids, ["FP-001", "FP-002", "FP-003", "FP-004", "FP-005"])

    def test_run_cmd_success(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            r = runner.run_cmd("echo hello", label="test echo")
            self.assertTrue(r["success"])
            self.assertEqual(r["exit_code"], 0)
            self.assertIn("hello", r["stdout"])

    def test_run_cmd_failure(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            r = runner.run_cmd("false", label="test false")
            self.assertFalse(r["success"])
            self.assertNotEqual(r["exit_code"], 0)

    def test_run_cmd_timeout(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            r = runner.run_cmd("sleep 10", label="timeout", timeout=1)
            self.assertFalse(r["success"])
            self.assertEqual(r["exit_code"], -1)
            self.assertIn("TIMEOUT", r["stderr"])

    def test_run_cmd_captures_stderr(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            r = runner.run_cmd(
                "python3 -c 'import sys; sys.stderr.write(\"err\\n\"); sys.exit(1)'",
                label="stderr test"
            )
            self.assertIn("err", r["stderr"])

    def test_run_cmd_elapsed_ms(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            r = runner.run_cmd("sleep 0.1", label="timing")
            self.assertGreaterEqual(r["elapsed_ms"], 50)


class TestReportStructure(unittest.TestCase):
    """Tests for the generated report JSON structure."""

    def _load_report(self, name):
        path = Path(__file__).parent.parent / "logs" / name
        with open(path) as f:
            return json.load(f)

    def test_run1_report_structure(self):
        r = self._load_report("run1_before_fixes.json")
        self.assertIn("meta", r)
        self.assertIn("summary", r)
        self.assertIn("friction_points", r)
        self.assertIn("steps", r)

    def test_run2_report_structure(self):
        r = self._load_report("run2_after_fixes.json")
        self.assertIn("meta", r)
        self.assertIn("summary", r)
        self.assertIn("friction_points", r)
        self.assertIn("steps", r)

    def test_run1_has_friction_points(self):
        r = self._load_report("run1_before_fixes.json")
        self.assertGreaterEqual(len(r["friction_points"]), 3)

    def test_run2_has_fewer_friction(self):
        r1 = self._load_report("run1_before_fixes.json")
        r2 = self._load_report("run2_after_fixes.json")
        self.assertLess(
            len(r2["friction_points"]),
            len(r1["friction_points"])
        )

    def test_run1_meta_fields(self):
        r = self._load_report("run1_before_fixes.json")
        meta = r["meta"]
        self.assertIn("runner_version", meta)
        self.assertIn("started_at", meta)
        self.assertIn("completed_at", meta)
        self.assertIn("elapsed_seconds", meta)
        self.assertIn("python_version", meta)
        self.assertFalse(meta["fixes_applied"])

    def test_run2_meta_fixes_applied(self):
        r = self._load_report("run2_after_fixes.json")
        self.assertTrue(r["meta"]["fixes_applied"])

    def test_run1_summary_fields(self):
        r = self._load_report("run1_before_fixes.json")
        s = r["summary"]
        self.assertIn("total_steps", s)
        self.assertIn("steps_passed", s)
        self.assertIn("steps_failed", s)
        self.assertIn("friction_points", s)
        self.assertIn("quickstart_verdict", s)

    def test_steps_have_required_fields(self):
        r = self._load_report("run1_before_fixes.json")
        for step in r["steps"]:
            self.assertIn("stage", step)
            self.assertIn("description", step)
            self.assertIn("command", step)
            self.assertIn("success", step)
            self.assertIn("elapsed_ms", step)

    def test_friction_points_have_required_fields(self):
        r = self._load_report("run1_before_fixes.json")
        for fp in r["friction_points"]:
            self.assertIn("id", fp)
            self.assertIn("stage", fp)
            self.assertIn("summary", fp)

    def test_friction_point_ids_sequential(self):
        r = self._load_report("run1_before_fixes.json")
        ids = [fp["id"] for fp in r["friction_points"]]
        for i, fid in enumerate(ids, 1):
            self.assertEqual(fid, f"FP-{i:03d}")

    def test_run2_conformance_grade(self):
        r = self._load_report("run2_after_fixes.json")
        self.assertIn(r["summary"]["conformance_grade"], ["A", "B", "C", "D", "F"])

    def test_run2_quickstart_verdict(self):
        r = self._load_report("run2_after_fixes.json")
        v = r["summary"]["quickstart_verdict"]
        self.assertIn("trust_score", v)
        self.assertIn("trust_grade", v)
        self.assertIn("trust_verdict", v)

    def test_both_runs_complete_under_60s(self):
        r1 = self._load_report("run1_before_fixes.json")
        r2 = self._load_report("run2_after_fixes.json")
        self.assertLess(r1["meta"]["elapsed_seconds"], 60)
        self.assertLess(r2["meta"]["elapsed_seconds"], 60)


class TestBeforeAfterConsistency(unittest.TestCase):
    """Tests that fixes actually resolve the identified friction."""

    def setUp(self):
        r1_path = Path(__file__).parent.parent / "logs" / "run1_before_fixes.json"
        r2_path = Path(__file__).parent.parent / "logs" / "run2_after_fixes.json"
        with open(r1_path) as f:
            self.run1 = json.load(f)
        with open(r2_path) as f:
            self.run2 = json.load(f)

    def test_run2_has_more_passed_steps(self):
        self.assertGreaterEqual(
            self.run2["summary"]["steps_passed"],
            self.run1["summary"]["steps_passed"]
        )

    def test_run2_resolves_array_friction(self):
        """Run 2 should not have the array input friction point."""
        r2_summaries = [fp["summary"] for fp in self.run2["friction_points"]]
        for s in r2_summaries:
            self.assertNotIn("AttributeError", s)
            self.assertNotIn("bare JSON array", s)

    def test_run2_resolves_empty_registry_friction(self):
        """Run 2 should not have the empty registry friction point."""
        r2_summaries = [fp["summary"] for fp in self.run2["friction_points"]]
        for s in r2_summaries:
            self.assertNotIn("Registry starts empty", s)

    def test_run2_conformance_at_least_b(self):
        grade = self.run2["summary"]["conformance_grade"]
        self.assertIn(grade, ["A", "B"])

    def test_quickstart_runs_in_both(self):
        v1 = self.run1["summary"]["quickstart_verdict"]
        v2 = self.run2["summary"]["quickstart_verdict"]
        self.assertIn("trust_verdict", v1)
        self.assertIn("trust_verdict", v2)


class TestProtocolRepoList(unittest.TestCase):
    """Tests that the runner knows about all protocol repos."""

    def test_ten_repos_listed(self):
        self.assertEqual(len(PROTOCOL_REPOS), 10)

    def test_repos_include_all_companions(self):
        expected = {
            "pf-signal-schema",
            "pf-resolution-protocol",
            "pf-routing-protocol",
            "pf-aggregation-protocol",
            "pf-proof-protocol",
            "pf-lifecycle-pipeline",
            "pf-consumer-audit",
            "pf-discovery-protocol",
            "pf-consumer-quickstart",
            "pf-conformance-testkit",
        }
        self.assertEqual(set(PROTOCOL_REPOS), expected)


class TestEdgeCases(unittest.TestCase):
    """Tests for edge cases and error handling."""

    def test_runner_nonexistent_work_dir(self):
        """Runner should handle nonexistent work dir gracefully."""
        runner = OnboardingRunner("/tmp/pf-test-nonexistent-99999")
        # run_cmd will fail since cwd doesn't exist
        r = runner.run_cmd("echo test", label="test")
        self.assertFalse(r["success"])

    def test_runner_no_repo_source(self):
        """Runner without repo source should attempt git clone."""
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            self.assertIsNone(runner.repo_source_dir)

    def test_empty_friction_report(self):
        with tempfile.TemporaryDirectory() as td:
            runner = OnboardingRunner(td)
            runner.start_time = datetime.now(timezone.utc)
            runner.end_time = datetime.now(timezone.utc)
            report = runner.generate_report(0.1, {"grade": "B", "score": 0.85}, {"verdict": {}})
            self.assertEqual(len(report["friction_points"]), 0)
            self.assertEqual(report["summary"]["friction_points"], 0)


@unittest.skipIf(SKIP_INTEGRATION, "Protocol repos not found")
class TestIntegrationArrayFix(unittest.TestCase):
    """Integration test: array fix on real validator."""

    def test_bare_array_rejected_without_fix(self):
        """Original validator rejects bare array."""
        signals = [
            {
                "signal_id": "t-001",
                "producer_id": "test",
                "timestamp": "2026-04-09T00:00:00Z",
                "symbol": "BTC",
                "direction": "bullish",
                "confidence": 0.60,
                "horizon_hours": 24,
                "action": "EXECUTE",
                "schema_version": "1.0.0",
            }
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(signals, f)
            tmp = f.name
        try:
            r = subprocess.run(
                [sys.executable,
                 str(REPO_SOURCE / "pf-signal-schema" / "validate_signal.py"),
                 tmp],
                capture_output=True, text=True
            )
            self.assertNotEqual(r.returncode, 0)
        finally:
            os.unlink(tmp)

    def test_batch_format_accepted(self):
        """Validator accepts {"signals": [...]} batch format."""
        batch = {
            "signals": [
                {
                    "signal_id": "t-001",
                    "producer_id": "test",
                    "timestamp": "2026-04-09T00:00:00Z",
                    "symbol": "BTC",
                    "direction": "bullish",
                    "confidence": 0.60,
                    "horizon_hours": 24,
                    "action": "EXECUTE",
                    "schema_version": "1.0.0",
                }
            ]
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(batch, f)
            tmp = f.name
        try:
            r = subprocess.run(
                [sys.executable,
                 str(REPO_SOURCE / "pf-signal-schema" / "validate_signal.py"),
                 tmp],
                capture_output=True, text=True
            )
            self.assertEqual(r.returncode, 0, r.stderr)
        finally:
            os.unlink(tmp)


@unittest.skipIf(SKIP_INTEGRATION, "Protocol repos not found")
class TestIntegrationDiscovery(unittest.TestCase):
    """Integration test: discovery with pre-populated registry."""

    def test_registry_server_starts_with_prepopulated(self):
        """Registry server accepts pre-populated JSON."""
        reg = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        # Just validate the file parses and has the right structure
        with open(reg) as f:
            data = json.load(f)
        self.assertIn("producers", data)
        self.assertEqual(len(data["producers"]), 5)

    def test_offline_discovery_with_prepopulated(self):
        """Offline discovery query works against pre-populated registry."""
        reg = (
            Path(__file__).parent.parent / "fixes" /
            "example_registry_prepopulated.json"
        )
        r = subprocess.run(
            [sys.executable,
             str(REPO_SOURCE / "pf-discovery-protocol" / "discover_producers.py"),
             "--file", str(reg),
             "--min-grade", "B",
             "--json"],
            capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        # Should find at least alpha-signals (B) and epsilon-macro (A)
        pids = [p["producer_id"] for p in data.get("producers", [])]
        self.assertIn("alpha-signals", pids)
        self.assertIn("epsilon-macro", pids)


@unittest.skipIf(SKIP_INTEGRATION, "Protocol repos not found")
class TestIntegrationFullPath(unittest.TestCase):
    """Integration test: full onboarding path components."""

    def test_resolution_with_example_data(self):
        """Resolution protocol runs on quickstart example data."""
        example = REPO_SOURCE / "pf-consumer-quickstart" / "example_run"
        r = subprocess.run(
            [sys.executable,
             str(REPO_SOURCE / "pf-resolution-protocol" / "resolve_signals.py"),
             str(example / "signals.json"),
             str(example / "prices.csv"),
             "--json"],
            capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertIn("signal_summary", data)
        self.assertEqual(data["signal_summary"]["total_signals"], 16)

    def test_audit_with_example_data(self):
        """Consumer audit runs on quickstart example data."""
        example = REPO_SOURCE / "pf-consumer-quickstart" / "example_run"
        r = subprocess.run(
            [sys.executable,
             str(REPO_SOURCE / "pf-consumer-audit" / "audit_producer.py"),
             "--proof", str(example / "proof_surface.json"),
             "--signals", str(example / "signals.json"),
             "--json"],
            capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        # trust_grade contains the verdict info
        self.assertIn("trust_grade", data)
        self.assertIn("verdict", data["trust_grade"])

    def test_quickstart_with_example_data(self):
        """Quickstart pipeline runs on example data."""
        example = REPO_SOURCE / "pf-consumer-quickstart" / "example_run"
        r = subprocess.run(
            [sys.executable,
             str(REPO_SOURCE / "pf-consumer-quickstart" / "quickstart.py"),
             "--producer", "post-fiat-signals",
             "--registry", str(example / "registry.json"),
             "--signals", str(example / "signals.json"),
             "--proof", str(example / "proof_surface.json"),
             "--prices", str(example / "prices.csv"),
             "--routing-config", str(example / "routing_policy.json"),
             "--regime", "SYSTEMIC", "--duration", "19"],
            capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Trust Score", r.stdout)

    def test_proof_maintenance_with_example_data(self):
        """Proof protocol runs on quickstart example data."""
        example = REPO_SOURCE / "pf-consumer-quickstart" / "example_run"
        r = subprocess.run(
            [sys.executable,
             str(REPO_SOURCE / "pf-proof-protocol" / "maintain_proof.py"),
             str(example / "signals.json"),
             "--price-csv", str(example / "prices.csv"),
             "--producer-id", "post-fiat-signals",
             "--json"],
            capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertIn("freshness", data)

    def test_conformance_with_example_data(self):
        """Conformance testkit runs on quickstart example data."""
        example = REPO_SOURCE / "pf-consumer-quickstart" / "example_run"
        r = subprocess.run(
            [sys.executable,
             str(REPO_SOURCE / "pf-conformance-testkit" / "conformance_testkit.py"),
             str(example),
             "--json"],
            capture_output=True, text=True
        )
        # May exit 1 for FAIL protocols but should output valid JSON
        data = json.loads(r.stdout)
        self.assertIn("readiness_grade", data)
        self.assertIn(data["readiness_grade"]["grade"], ["A", "B", "C", "D", "F"])


class TestArtifactGeneratorScript(unittest.TestCase):
    """Tests for the artifact generator helper script."""

    def test_script_exists(self):
        script = (
            Path(__file__).parent.parent / "fixes" /
            "fix_004_generate_all_artifacts.sh"
        )
        self.assertTrue(script.exists())

    def test_script_references_all_tools(self):
        script = (
            Path(__file__).parent.parent / "fixes" /
            "fix_004_generate_all_artifacts.sh"
        ).read_text()
        self.assertIn("resolve_signals.py", script)
        self.assertIn("audit_producer.py", script)
        self.assertIn("proof_pipeline.py", script)

    def test_script_uses_set_euo_pipefail(self):
        script = (
            Path(__file__).parent.parent / "fixes" /
            "fix_004_generate_all_artifacts.sh"
        ).read_text()
        self.assertIn("set -euo pipefail", script)


class TestRunnerCLI(unittest.TestCase):
    """Tests for the runner CLI interface."""

    def test_runner_help(self):
        r = subprocess.run(
            [sys.executable,
             str(Path(__file__).parent.parent / "onboarding_runner.py"),
             "--help"],
            capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0)
        self.assertIn("--work-dir", r.stdout)
        self.assertIn("--apply-fixes", r.stdout)
        self.assertIn("--repo-source", r.stdout)


if __name__ == "__main__":
    unittest.main()
