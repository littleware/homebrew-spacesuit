"""Render the complete source formula from reviewed release or local precheck inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def render(directory, checksum, repository, *, local_payload=False, private_release=None, asset_repository=None):
    if asset_repository is None:
        asset_repository = repository
    for slug in (repository, asset_repository):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", slug):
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
    if local_payload and private_release is not None:
        raise ValueError("Local payload and private release are mutually exclusive")
    # Match the producer's source_binding using the two reviewed inputs.
    binding = hashlib.sha256(metadata["sourceRevision"].encode("ascii") + b"\0")
    binding.update(inputs["collaboration.bundle.json"])
    values = {"REPOSITORY": repository, "REVISION": metadata["sourceRevision"],
              "VERSION": metadata["version"], "PRODUCT_VERSION": metadata["version"],
              "PAYLOAD_AUTH": "", "TRUST_CAVEAT": "",
              "DOWNLOAD_SUPPORT": "",
              "PAYLOAD_BINDING": binding.hexdigest(),
              "PAYLOAD_SHA256": files["collaboration.bundle.json"],
              "PAYLOAD_URL": ((directory / "collaboration.bundle.json").resolve().as_uri() if local_payload else
                              f"https://github.com/{asset_repository}/releases/download/v{metadata['version']}/collaboration.bundle.json")}
    if private_release is not None:
        tag = f"homebrew-test-{metadata['sourceRevision'][:12]}"
        if (not isinstance(private_release, dict) or private_release.get("tag_name") != tag
                or private_release.get("prerelease") is not True
                or private_release.get("draft") is not False):
            raise ValueError("Private delivery requires a published source-derived test prerelease")
        assets = private_release.get("assets", [])
        if not isinstance(assets, list):
            raise ValueError("Private release assets must be a list")
        matches = [a for a in assets if isinstance(a, dict) and a.get("name") == "collaboration.bundle.json"]
        if len(matches) != 1:
            raise ValueError("Expected exactly one collaboration payload release asset")
        asset = matches[0]
        asset_id = asset.get("id")
        api_url = f"https://api.github.com/repos/{asset_repository}/releases/assets/{asset_id}"
        if (type(asset_id) is not int or asset_id <= 0 or asset.get("state") != "uploaded"
                or asset.get("size") != len(inputs["collaboration.bundle.json"])
                or asset.get("digest") != f"sha256:{files['collaboration.bundle.json']}"
                or asset.get("url") != api_url
                or asset.get("browser_download_url") !=
                   f"https://github.com/{asset_repository}/releases/download/{tag}/collaboration.bundle.json"):
            raise ValueError("Private payload asset differs from the frozen candidate")
        values.update(VERSION=f"{metadata['version']}-pre.{metadata['sourceRevision'][:12]}",
                      DOWNLOAD_SUPPORT='require "#{Tap.fetch("littleware/spacesuit").path}/lib/github_release"',
                      PAYLOAD_URL=asset["browser_download_url"],
                      PAYLOAD_AUTH=", using: SpacesuitPrivateReleaseDownloadStrategy",
                      TRUST_CAVEAT="Unsigned private test build; signing and notarization are deferred. ")
    formula = (Path(__file__).parent.parent / "templates/spacesuit.rb.in").read_text()
    for key, value in values.items():
        formula = formula.replace("@" + key + "@", value)
    return formula


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--checksums-sha256", required=True)
    parser.add_argument("--repository", default="littleware/spacesuit")
    parser.add_argument("--asset-repository", help="GitHub repository hosting the release assets (defaults to the source repository)")
    parser.add_argument("--local-payload", action="store_true",
                        help="Render a temporary Mac precheck formula using the checked local payload; never publish this formula")
    parser.add_argument("--private-release-json", type=Path,
                        help="Render a private test formula from the published source-derived prerelease metadata")
    args = parser.parse_args()
    try:
        private_release = json.loads(args.private_release_json.read_text()) if args.private_release_json else None
        sys.stdout.write(render(args.bundle, args.checksums_sha256, args.repository,
                               local_payload=args.local_payload, private_release=private_release, asset_repository=args.asset_repository))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Formula preparation failed: {error}\n")
