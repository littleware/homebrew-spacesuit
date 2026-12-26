"""Render the complete source formula from reviewed release or local precheck inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def render(directory, checksum, repository, *, local_payload=False):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", repository):
        raise ValueError("Invalid release repository")
    sums = (directory / "SHA256SUMS").read_bytes()
    if hashlib.sha256(sums).hexdigest() != checksum:
        raise ValueError("Checksum list differs from the reviewed candidate")
    files = {}
    for line in sums.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9._+-]*)", line)
        if not match or match[2] in files:
            raise ValueError("Invalid checksum list")
        files[match[2]] = match[1]
    inputs = {}
    for name in ("release.json", "collaboration.bundle.json"):
        inputs[name] = (directory / name).read_bytes()
        if hashlib.sha256(inputs[name]).hexdigest() != files.get(name):
            raise ValueError("Formula input bytes differ from the candidate")
    metadata = json.loads(inputs["release.json"])
    if (not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", metadata["sourceRevision"])
            or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", metadata["version"])):
        raise ValueError("A frozen source revision and stable package version are required")
    # Match the producer's source_binding using the two reviewed inputs.
    binding = hashlib.sha256(metadata["sourceRevision"].encode("ascii") + b"\0")
    binding.update(inputs["collaboration.bundle.json"])
    values = {"REPOSITORY": repository, "REVISION": metadata["sourceRevision"],
              "VERSION": metadata["version"], "PRODUCT_VERSION": metadata["version"],
              "PAYLOAD_BINDING": binding.hexdigest(),
              "PAYLOAD_SHA256": files["collaboration.bundle.json"],
              "PAYLOAD_URL": ((directory / "collaboration.bundle.json").resolve().as_uri() if local_payload else
                              f"https://github.com/{repository}/releases/download/v{metadata['version']}/collaboration.bundle.json")}
    formula = (Path(__file__).parent.parent / "templates/spacesuit.rb.in").read_text()
    for key, value in values.items():
        formula = formula.replace("@" + key + "@", value)
    return formula


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--checksums-sha256", required=True)
    parser.add_argument("--repository", default="spacesuitdev/spacesuit")
    parser.add_argument("--local-payload", action="store_true",
                        help="Render a temporary Mac precheck formula using the checked local payload; never publish this formula")
    args = parser.parse_args()
    try:
        sys.stdout.write(render(args.bundle, args.checksums_sha256, args.repository,
                               local_payload=args.local_payload))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Formula preparation failed: {error}\n")
