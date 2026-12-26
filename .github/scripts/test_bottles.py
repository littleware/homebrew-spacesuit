"""Fixture-only checks for the approved release and exact native handoff."""
import base64
from contextlib import chdir, ExitStack, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import bottles


REVISION = "a" * 40
BASE = "b" * 40
HEAD = "c" * 40
VERSION = "0.1.0"
INDEX_SHA = "1" * 64


def metadata(rendered):
    block = (f'  bottle do\n    root_url "{bottles.BOTTLE_ROOT}"\n'
             f'    manifest_sha256 "{INDEX_SHA}"\n'
             f'    sha256 cellar: :any_skip_relocation, arm64_sequoia: "{"e"*64}"\n'
             f'    sha256 cellar: :any_skip_relocation, sequoia:       "{"f"*64}"\n  end\n\n')
    return rendered.replace("  depends_on", block + "  depends_on", 1)


class Bottles(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(chdir(root))
        self.stack.enter_context(redirect_stdout(io.StringIO()))
        self.stack.enter_context(patch.dict(os.environ, {
            "GITHUB_SHA": BASE, "GITHUB_OUTPUT": str(root / "output"), "RUNNER_TEMP": str(root)}))
        self.data = {"release.json": json.dumps(dict(sourceRevision=REVISION, version=VERSION)).encode(),
                     "collaboration.bundle.json": b"frozen resource"}
        self.data["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                         for name, data in self.data.items()).encode()
        self.checksum = hashlib.sha256(self.data["SHA256SUMS"]).hexdigest()
        self.stack.enter_context(patch.object(bottles, "urlopen", side_effect=self.download))
        Path("README.md").write_bytes((Path(__file__).parents[2] / "README.md").read_bytes())

    def download(self, url, timeout):
        self.assertTrue(url.startswith(f"https://github.com/spacesuitdev/spacesuit/releases/download/v{VERSION}/"))
        return io.BytesIO(self.data[url.rsplit("/", 1)[1]])

    def render(self):
        return bottles.formula(VERSION, REVISION, self.checksum)

    def test_first_release_pr_and_matching_retry(self):
        def upload(number, head, version):
            self.assertEqual((number, head), (33, HEAD))
            self.assertEqual(version, VERSION)
            file = Path(bottles.FORMULA)
            file.write_text(metadata(file.read_text()))
        with patch.object(bottles, "main_unchanged"), patch.object(bottles, "branch_head", side_effect=[None, HEAD]), \
                patch.object(bottles, "proposal", side_effect=[(12, HEAD), (13, REVISION)]) as propose, \
                patch.object(bottles, "test_bottles", return_value=33), \
                patch.object(bottles, "verify_run", return_value=True), \
                patch.object(bottles, "upload", side_effect=upload) as uploaded:
            bottles.prepare(VERSION, REVISION, self.checksum)
            self.assertEqual(propose.call_count, 2)
            self.assertIn("## Install", Path("README.md").read_text())
            self.assertNotIn("pending", Path("README.md").read_text())
            self.assertIn("bottle_pr=13", Path("output").read_text())
            bottles.prepare(VERSION, REVISION, self.checksum)
            self.assertIn("branch=main", Path("output").read_text())
            uploaded.assert_called_once()
            self.assertEqual(propose.call_count, 2)

    def test_changed_inputs_do_not_create_pr(self):
        with patch.object(bottles, "main_unchanged"), patch.object(bottles, "proposal") as propose:
            with self.assertRaisesRegex(ValueError, "revision"):
                bottles.prepare(VERSION, HEAD, self.checksum)
            self.data["collaboration.bundle.json"] += b"x"
            with self.assertRaisesRegex(ValueError, "bytes"):
                bottles.prepare(VERSION, REVISION, self.checksum)
            propose.assert_not_called()

    def test_native_archives_require_the_two_exact_builds(self):
        formula = dict(name="spacesuit", pkg_version=VERSION, tap_git_revision=HEAD, tap_git_path=bottles.FORMULA)
        for platform in ("sequoia", "arm64_sequoia"):
            path = Path(platform + ".bottle.tar.gz")
            path.write_bytes(platform.encode())
            record = dict(local_filename=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            bottle = dict(root_url=bottles.BOTTLE_ROOT, tags={platform: record})
            Path(platform + ".bottle.json").write_text(json.dumps({"spacesuit": dict(formula=formula, bottle=bottle)}))
        self.assertEqual(len(bottles.verified_archives(Path.cwd(), HEAD, VERSION)), 2)
        with self.assertRaisesRegex(ValueError, "revision"):
            bottles.verified_archives(Path.cwd(), BASE, VERSION)
        path.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "checksum"):
            bottles.verified_archives(Path.cwd(), HEAD, VERSION)

    def test_both_bottles_and_only_the_reviewed_formula(self):
        rendered = self.render()
        good = metadata(rendered)
        bottles.verify_metadata(rendered, good)
        for bad in (good.replace("arm64_sequoia:", "sequoia:"), good.replace(REVISION, HEAD),
                    good.replace("root_url", "other"), good.replace("  bottle do", "  bottle do\n    extra"),
                    good.replace("e" * 64, "e" * 63)):
            with self.assertRaises(ValueError):
                bottles.verify_metadata(rendered, bad)

    def test_require_exactly_one_valid_index_digest_before_the_two_bottle_hashes(self):
        rendered = self.render()
        good = metadata(rendered)
        pin = f'    manifest_sha256 "{INDEX_SHA}"\n'
        for replacement in ("", pin * 2, pin.replace(INDEX_SHA, INDEX_SHA[:-1]),
                            pin.replace(INDEX_SHA, "g" * 64), pin.replace("manifest_sha256", "sha256")):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                bottles.verify_metadata(rendered, good.replace(pin, replacement))

    def test_dispatch_waits_for_github_to_finish_initializing_the_run(self):
        run = dict(path=".github/workflows/tests.yml", event="workflow_dispatch", display_title="Homebrew source",
                   id=27, head_sha=HEAD, status="completed", conclusion="success", run_attempt=1)
        jobs = [{"name": name, "conclusion": "success"} for name in bottles.NATIVE]
        missing = subprocess.CalledProcessError(1, "gh", output=b'{"message":"Not Found","status":"404"}')
        responses = [{"workflow_run_id": 27}, missing, missing,
                     dict(run, status="queued", display_title="", conclusion=None),
                     dict(run, status="in_progress", conclusion=None), run, {"jobs": jobs}]
        with patch.object(bottles, "api", side_effect=responses) as api, \
                patch.object(bottles, "branch_head", return_value=HEAD), patch.object(bottles.time, "sleep") as sleep:
            self.assertEqual(bottles.test_bottles("release/source", HEAD, "source"), 27)
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 5, 20, 20])
            self.assertEqual([call.args[0] for call in api.call_args_list],
                             ["actions/workflows/tests.yml/dispatches"] + ["actions/runs/27"] * 5
                             + ["actions/runs/27/attempts/1/jobs?per_page=100"])

    def test_run_lookup_bounds_missing_run_retries_and_propagates_other_errors(self):
        for output, delays in ((b'{"status":"404"}', [2, 5, 10]), (b'{"status":"403"}', []),
                               (b'{"status":"500"}', []), (b"connection failed", [])):
            error = subprocess.CalledProcessError(1, "gh", output=output)
            with self.subTest(output=output), patch.object(bottles, "api", side_effect=error) as api, \
                    patch.object(bottles.time, "sleep") as sleep:
                with self.assertRaises(subprocess.CalledProcessError):
                    bottles.verify_run(27, "public", HEAD)
                self.assertEqual([call.args for call in api.call_args_list],
                                 [("actions/runs/27",)] * (len(delays) + 1))
                self.assertEqual([call.args[0] for call in sleep.call_args_list], delays)

    def test_failed_dispatch_is_never_repeated(self):
        error = subprocess.CalledProcessError(1, "gh", output=b'{"status":"404"}')
        with patch.object(bottles, "api", side_effect=error) as api, \
                patch.object(bottles, "branch_head", return_value=HEAD):
            with self.assertRaises(subprocess.CalledProcessError):
                bottles.test_bottles("main", HEAD, "public")
            api.assert_called_once_with("actions/workflows/tests.yml/dispatches",
                                        {"ref": "main", "inputs": {"mode": "public"}})

    def test_completed_run_requires_exact_dispatch_identity_before_reading_jobs(self):
        run = dict(path=".github/workflows/tests.yml", event="workflow_dispatch", display_title="Homebrew source",
                   id=27, head_sha=HEAD, status="completed", conclusion="success", run_attempt=1)
        for change in (dict(id=28), dict(path="other.yml"), dict(event="push"), dict(display_title=""),
                       dict(display_title="Homebrew public"), dict(head_sha=BASE), dict(run_attempt=2)):
            with self.subTest(change=change), patch.object(bottles, "api", return_value=run | change) as api:
                with self.assertRaisesRegex(ValueError, "Wrong Homebrew"):
                    bottles.verify_run(27, "source", HEAD)
                api.assert_called_once_with("actions/runs/27")

    def test_exact_native_dispatch_rejects_substitution_and_skipped_job(self):
        run = dict(path=".github/workflows/tests.yml", event="workflow_dispatch", display_title="Homebrew public",
                   id=27, head_sha=HEAD, status="completed", conclusion="success", run_attempt=1)
        jobs = [{"name": name, "conclusion": "success"} for name in bottles.NATIVE]
        def api(path, body=None):
            if body:
                self.assertEqual(body, dict(ref="main", inputs={"mode": "public"}))
            return {"actions/workflows/tests.yml/dispatches": {"workflow_run_id": 27},
                    "actions/runs/27": run, "actions/runs/27/attempts/1/jobs?per_page=100": {"jobs": jobs}}[path]
        with patch.object(bottles, "api", side_effect=api), patch.object(bottles, "branch_head", return_value=HEAD):
            self.assertEqual(bottles.test_bottles("main", HEAD, "public"), 27)
            with self.assertRaisesRegex(ValueError, "Wrong Homebrew"):
                bottles.verify_run(27, "source", HEAD)
            jobs[1]["conclusion"] = "skipped"
            with self.assertRaisesRegex(ValueError, "native"):
                bottles.test_bottles("main", HEAD, "public")

    def test_existing_proposal_requires_identical_contents_and_parent(self):
        def api(path):
            return {"commits/" + HEAD: {"parents": [{"sha": BASE}], "commit": {"verification": {"verified": True}},
                                        "files": [{"filename": bottles.FORMULA}]},
                    f"contents/{bottles.FORMULA}?ref={HEAD}": {"content": base64.b64encode(b"changed").decode()}}[path]
        with patch.object(bottles, "main_unchanged"), patch.object(bottles, "api", side_effect=api), \
                patch.object(bottles, "branch_head", return_value=HEAD):
            with self.assertRaisesRegex(ValueError, "different proposal"):
                bottles.proposal("release/formula", "Build", {bottles.FORMULA: "approved"})

    def test_require_verified_main_with_tested_tree_and_expected_parent(self):
        merged = "d" * 40
        tested = {"commit": {"tree": {"sha": "e" * 40}}}
        current = dict(sha=merged, parents=[dict(sha=BASE)],
                       commit=dict(tree=tested["commit"]["tree"], verification={"verified": True}))
        with patch.object(bottles, "api", side_effect={"commits/main": current, "commits/" + HEAD: tested}.__getitem__):
            bottles.verify_main(HEAD, merged)
            bottles.verify_main(merged, merged)
            with self.assertRaisesRegex(ValueError, "verified"):
                bottles.verify_main(HEAD, REVISION)
            current["parents"] = [{"sha": REVISION}]
            with self.assertRaisesRegex(ValueError, "parent"):
                bottles.verify_main(HEAD, merged)
            current["parents"] = [{"sha": BASE}]
            current["commit"]["tree"] = {"sha": "f" * 40}
            with self.assertRaisesRegex(ValueError, "tree"):
                bottles.verify_main(HEAD, merged)
            current["commit"]["verification"]["verified"] = False
            with self.assertRaisesRegex(ValueError, "verified"):
                bottles.verify_main(merged, merged)

    def test_merge_and_receipt_require_successful_public_check_and_same_formula(self):
        with patch.dict(os.environ, dict(BRANCH="release/bottles", HEAD_SHA=HEAD, SOURCE_HEAD=REVISION,
                                         SOURCE_PR="1", BOTTLE_PR="2")), \
                patch.object(bottles, "main_unchanged"), patch.object(bottles, "branch_head", return_value=None), \
                patch.object(bottles, "test_bottles", side_effect=ValueError("not poured")) as tests, \
                patch.object(bottles, "api") as api, patch.object(bottles, "contents", return_value="formula"):
            with self.assertRaisesRegex(ValueError, "not poured"):
                bottles.finish(REVISION, self.checksum)
            self.assertFalse(Path("verified.json").exists())
            api.assert_not_called()
            tests.side_effect = None
            tests.return_value = 27
            merged = "d" * 40
            tree = {"sha": "e" * 40}
            api.side_effect = [dict(state="open", head=dict(ref="release/source", sha=REVISION)),
                               dict(merged=True, sha=merged),
                               dict(sha=merged, parents=[dict(sha=BASE)],
                                    commit=dict(tree=tree, verification={"verified": True})),
                               dict(commit=dict(tree=tree)), {}]
            bottles.finish(REVISION, self.checksum)
            self.assertEqual(api.call_args_list[1].args, ("pulls/2/merge", {"sha": HEAD, "merge_method": "squash"}, "PUT"))
            self.assertEqual(json.loads(Path("verified.json").read_text()),
                             dict(head=HEAD, run=27, revision=REVISION, checksum=self.checksum))


if __name__ == "__main__":
    unittest.main()
