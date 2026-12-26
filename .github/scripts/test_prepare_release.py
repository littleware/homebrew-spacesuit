import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("prepare_release", Path(__file__).with_name("prepare-release.py"))
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class FormulaPreparation(unittest.TestCase):
    def test_local_formula_binds_the_reviewed_payload_to_the_complete_source_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = b"reviewed payload\n"
            (root / "collaboration.bundle.json").write_bytes(payload)
            for revision in ("a" * 40, "a" * 64, "a" * 63 + "b"):
                with self.subTest(revision=revision):
                    metadata = json.dumps({"sourceRevision": revision, "version": "0.2.0"}).encode()
                    (root / "release.json").write_bytes(metadata)
                    sums = (f"{hashlib.sha256(metadata).hexdigest()}  release.json\n"
                            f"{hashlib.sha256(payload).hexdigest()}  collaboration.bundle.json\n").encode()
                    (root / "SHA256SUMS").write_bytes(sums)
                    formula = subprocess.check_output([
                        sys.executable, "-B", prepare.__file__, "--bundle", directory,
                        "--checksums-sha256", hashlib.sha256(sums).hexdigest(), "--local-payload",
                    ], text=True)
                    binding = hashlib.sha256(revision.encode("ascii") + b"\0" + payload).hexdigest()
                    self.assertIn('url "https://github.com/spacesuitdev/spacesuit.git"', formula)
                    self.assertIn(f'ENV["SPACESUIT_COLLABORATION_BINDING"] = "{binding}"', formula)

    def test_frozen_source_and_resource_are_rendered_without_old_bottle_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            metadata = json.dumps({"sourceRevision": "a" * 64, "version": "0.2.0"}).encode()
            payload = b"frozen collaboration payload"
            (root / "release.json").write_bytes(metadata)
            (root / "collaboration.bundle.json").write_bytes(payload)
            sums = (f"{hashlib.sha256(metadata).hexdigest()}  release.json\n"
                    f"{hashlib.sha256(payload).hexdigest()}  collaboration.bundle.json\n").encode()
            (root / "SHA256SUMS").write_bytes(sums)
            checksum = hashlib.sha256(sums).hexdigest()
            formula = prepare.render(root, checksum, "spacesuitdev/spacesuit")
            self.assertIn('revision: "' + "a" * 64 + '"', formula)
            self.assertIn('version "0.2.0"', formula)
            self.assertIn('/releases/download/v0.2.0/collaboration.bundle.json', formula)
            self.assertIn(hashlib.sha256(payload).hexdigest(), formula)
            self.assertNotIn("bottle do", formula)
            self.assertIn('url "https://github.com/spacesuitdev/spacesuit.git"', formula)
            self.assertIn('url "https://github.com/spacesuitdev/spacesuit/releases/download/v0.2.0/collaboration.bundle.json"', formula)
            self.assertNotIn("file://", formula)
            self.assertNotIn("using:", formula)
            self.assertNotIn("ENV.fetch", formula)
            self.assertIn(hashlib.sha256(b"a" * 64 + b"\0" + payload).hexdigest(), formula)
            self.assertNotRegex(formula, r"@[A-Z_]+@")
            local = prepare.render(root, checksum, "spacesuitdev/spacesuit", local_payload=True)
            public_url = "https://github.com/spacesuitdev/spacesuit/releases/download/v0.2.0/collaboration.bundle.json"
            self.assertEqual(local, formula.replace(public_url, (root / "collaboration.bundle.json").as_uri()))
            with self.assertRaisesRegex(ValueError, "Checksum list differs"):
                prepare.render(root, "0" * 64, "spacesuitdev/spacesuit")
            (root / "collaboration.bundle.json").write_bytes(b"substituted")
            with self.assertRaisesRegex(ValueError, "input bytes differ"):
                prepare.render(root, checksum, "spacesuitdev/spacesuit")


if __name__ == "__main__":
    unittest.main()
