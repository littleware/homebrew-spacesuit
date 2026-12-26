"""Build one approved formula and return its exact anonymous installation run."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import time
from urllib.request import urlopen

TAP = "spacesuitdev/homebrew-spacesuit"
SOURCE = "spacesuitdev/spacesuit"
FORMULA = "Formula/spacesuit.rb"
BOTTLE_ROOT = "https://ghcr.io/v2/spacesuitdev/spacesuit"
NATIVE = {"test-bot (macos-15)", "test-bot (macos-15-intel)"}


def api(path, body=None, method="POST"):
    endpoint = "graphql" if path == "graphql" else f"repos/{TAP}/{path}"
    command = ["gh", "api", "-H", "X-GitHub-Api-Version: 2026-03-10", endpoint]
    if body is not None:
        command += ["--method", method, "--input", "-"]
    result = subprocess.run(command, input=None if body is None else json.dumps(body).encode(),
                            stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout) if result.stdout else None


def main_unchanged():
    if api("commits/main")["sha"] != os.environ["GITHUB_SHA"]:
        raise ValueError("Tap main moved before publication")


def branch_head(branch):
    refs = api("git/matching-refs/heads/" + branch)
    return next((ref["object"]["sha"] for ref in refs if ref["ref"] == "refs/heads/" + branch), None)


def contents(ref, path):
    return base64.b64decode(api(f"contents/{path}?ref={ref}")["content"]).decode()


def proposal(branch, title, changes):
    """Create one GitHub-signed commit or reuse the identical single-parent proposal."""
    main_unchanged()
    base = os.environ["GITHUB_SHA"]
    head = branch_head(branch)
    if not head:
        api("git/refs", {"ref": "refs/heads/" + branch, "sha": base})
        head = base
    if head == base:
        additions = [{"path": path, "contents": base64.b64encode(data.encode()).decode()}
                     for path, data in changes.items()]
        commit = {"branch": {"repositoryNameWithOwner": TAP, "branchName": branch},
                  "expectedHeadOid": base, "message": {"headline": title},
                  "fileChanges": {"additions": additions}}
        query = """mutation($input: CreateCommitOnBranchInput!) {
          createCommitOnBranch(input: $input) { commit { oid } } }"""
        head = api("graphql", {"query": query, "variables": {"input": commit}})[
            "data"]["createCommitOnBranch"]["commit"]["oid"]
    info = api("commits/" + head)
    if ([p["sha"] for p in info["parents"]] != [base] or not info["commit"]["verification"]["verified"]
            or {f["filename"] for f in info["files"]} != set(changes)
            or any(contents(head, path) != data for path, data in changes.items())):
        raise ValueError("Refusing a different proposal or unexpected files")
    pulls = api(f"pulls?state=open&base=main&head={TAP.split('/')[0]}:{branch}")
    if not pulls:
        pulls = [api("pulls", {"head": branch, "base": "main", "title": title,
                               "body": "Automated release from the approved Spacesuit prerelease."})]
    pr, = pulls
    if pr["head"]["sha"] != head or pr["head"]["repo"]["full_name"] != TAP or pr["draft"]:
        raise ValueError("Unexpected formula pull request")
    print(pr["html_url"], flush=True)
    return pr["number"], head


def dispatched_run(number):
    # GitHub can return a run ID before the run is readable. Never repeat the dispatch.
    path = f"actions/runs/{number}"
    for delay in (2, 5, 10):
        try:
            return api(path)
        except subprocess.CalledProcessError as error:
            try:
                response = json.loads(error.stdout or b"{}")
            except ValueError:
                raise error from None
            if not isinstance(response, dict) or response.get("status") not in ("404", 404):
                raise
            time.sleep(delay)
    return api(path)


def verify_run(number, mode, head):
    run = dispatched_run(number)
    if run["id"] != number:
        raise ValueError("Wrong Homebrew run ID")
    # GitHub can return the dispatched ID before it has resolved the run title.
    if run["status"] != "completed":
        return False
    if (run["path"] != ".github/workflows/tests.yml" or run["head_sha"] != head
            or run["event"] != "workflow_dispatch" or run["display_title"] != "Homebrew " + mode
            or run["run_attempt"] != 1):
        raise ValueError("Wrong Homebrew build, revision or attempt")
    jobs = api(f"actions/runs/{number}/attempts/1/jobs?per_page=100")["jobs"]
    native = [j for j in jobs if j["name"] in NATIVE]
    if (run["conclusion"] != "success" or len(native) != 2 or {j["name"] for j in native} != NATIVE
            or any(j["conclusion"] != "success" for j in native)):
        raise ValueError("Both native Homebrew checks must pass")
    return True


def test_bottles(branch, head, mode):
    if branch_head(branch) != head:
        raise ValueError("Homebrew branch changed")
    response = api("actions/workflows/tests.yml/dispatches", {"ref": branch, "inputs": {"mode": mode}})
    number = response["workflow_run_id"]
    if type(number) is not int or number < 1:
        raise ValueError("Missing dispatched build ID")
    print(f"https://github.com/{TAP}/actions/runs/{number}", flush=True)
    while not verify_run(number, mode, head):
        time.sleep(20)
    return number


def formula(version, revision, checksum):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for name in ("SHA256SUMS", "release.json", "collaboration.bundle.json"):
            url = f"https://github.com/{SOURCE}/releases/download/v{version}/{name}"
            with urlopen(url, timeout=120) as response:
                (root / name).write_bytes(response.read())
        render = runpy.run_path(str(Path(__file__).with_name("prepare-release.py")))["render"]
        result = render(root, checksum, SOURCE)
        data = json.loads((root / "release.json").read_bytes())
        if data["version"] != version or data["sourceRevision"] != revision:
            raise ValueError("Source revision or version differs from the approved prerelease")
        subprocess.run(["ruby", "-c"], input=result.encode(), check=True)
        return result


def installation_guide(text):
    pending = (" The first release is pending. No installable\n"
               "formula or bottles are available yet.\n\n## After the first release")
    return text.replace(pending, "\n\n## Install")


def verify_metadata(rendered, bottled):
    # Only the bottle stanza may be added to the reviewed source formula.
    block = re.search(r"^  bottle do\n((?:    [^\n]*\n)+)  end\n\n", bottled, re.M)
    if not block or bottled[:block.start()] + bottled[block.end():] != rendered:
        raise ValueError("Unexpected formula changes outside the bottle block")
    lines = block[1].splitlines()
    if (len(lines) != 4 or lines[0] != f'    root_url "{BOTTLE_ROOT}"'
            or not re.fullmatch(r'    manifest_sha256 "[a-f0-9]{64}"', lines[1])):
        raise ValueError("Expected Homebrew's registry, index digest and two bottle hashes")
    matches = [re.fullmatch(r'    sha256 +(?:cellar: :any(?:_skip_relocation)?, +)?'
                            r'(arm64_sequoia|sequoia): +"[a-f0-9]{64}"', line) for line in lines[2:]]
    if not all(matches) or {match[1] for match in matches} != {"arm64_sequoia", "sequoia"}:
        raise ValueError("Bottle metadata must describe both builds of the exact source formula")


def outputs(**values):
    with open(os.environ["GITHUB_OUTPUT"], "a") as file:
        for key, value in values.items():
            print(f"{key}={value}", file=file)


def prepare(version, revision, checksum):
    main_unchanged()
    rendered = formula(version, revision, checksum)
    changes = {FORMULA: rendered}
    guide = Path("README.md").read_text()
    if installation_guide(guide) != guide:
        changes["README.md"] = installation_guide(guide)
    if Path(FORMULA).exists():
        current = Path(FORMULA).read_text()
        installed = re.search(r'^  version "([0-9]+\.[0-9]+\.[0-9]+)"$', current, re.M)
        if not installed or tuple(map(int, installed[1].split("."))) > tuple(map(int, version.split("."))):
            raise ValueError("Refusing a downgrade or unexpected tap formula")
        if installed[1] == version:
            verify_metadata(rendered, current)
            outputs(branch="main", head=os.environ["GITHUB_SHA"], source_pr=0, bottle_pr=0)
            return
    suffix = f"{version}-{revision[:12]}"
    source = "release/source-" + suffix
    bottles = "release/bottles-" + suffix
    source_pr, sha = proposal(source, f"Build Spacesuit {version}", changes)
    existing = branch_head(bottles)
    if existing and existing != os.environ["GITHUB_SHA"]:
        changes[FORMULA] = contents(existing, FORMULA)
    else:
        number = test_bottles(source, sha, "source")
        main_unchanged()
        if branch_head(source) != sha or not verify_run(number, "source", sha):
            raise ValueError("Source proposal changed before upload")
        for path, data in changes.items():
            Path(path).parent.mkdir(exist_ok=True)
            Path(path).write_text(data)
        upload(number, sha, version)
        changes[FORMULA] = Path(FORMULA).read_text()
    verify_metadata(rendered, changes[FORMULA])
    pr, head = proposal(bottles, f"Publish Spacesuit {version} bottles from #{source_pr}", changes)
    outputs(branch=bottles, head=head, source_pr=source_pr, source_head=sha, bottle_pr=pr)


def verified_archives(root, sha, version):
    platforms = set()
    verified = []
    archives = {file.name: file for file in root.glob("*.bottle.tar.gz")}
    for metadata in root.glob("*.bottle.json"):
        entry, = json.loads(metadata.read_bytes()).values()
        product, bottle = entry["formula"], entry["bottle"]
        (platform, record), = bottle["tags"].items()
        archive = archives.pop(record["local_filename"], None)
        if (archive is None or platform in platforms or product["name"] != "spacesuit"
                or product["pkg_version"] != version or product["tap_git_revision"] != sha
                or product["tap_git_path"] != FORMULA or bottle["root_url"] != BOTTLE_ROOT):
            raise ValueError("Unexpected native bottle or source revision")
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != record["sha256"]:
                raise ValueError("Bottle checksum differs from its metadata")
        platforms.add(platform)
        verified.append(archive)
    if archives or platforms != {"arm64_sequoia", "sequoia"}:
        raise ValueError("Missing native bottle artifacts")
    return verified


def upload(number, sha, version):
    # Select by run ID and exact artifact name. Never search for the latest build.
    with tempfile.TemporaryDirectory() as directory:
        for runner in ("macos-15", "macos-15-intel"):
            subprocess.run(["gh", "run", "download", str(number), "--repo", TAP, "--name",
                            "bottles_" + runner, "--dir", directory], check=True)
        for bottle in verified_archives(Path(directory), sha, version):
            subprocess.run(["gh", "attestation", "verify", str(bottle), "--repo", TAP,
                            "--signer-workflow", TAP + "/.github/workflows/tests.yml",
                            "--source-digest", sha, "--deny-self-hosted-runners"], check=True)
        subprocess.run(["brew", "pr-upload", "--no-commit", "--root-url=" + BOTTLE_ROOT],
                       cwd=directory, check=True)


def verify_main(head, merged):
    current = api("commits/main")
    if current["sha"] != merged or not current["commit"]["verification"]["verified"]:
        raise ValueError("Expected the verified tap commit on main")
    if head != merged:
        tested = api("commits/" + head)
        if ([p["sha"] for p in current["parents"]] != [os.environ["GITHUB_SHA"]]
                or current["commit"]["tree"]["sha"] != tested["commit"]["tree"]["sha"]):
            raise ValueError("Tap merge differs from the tested tree or expected parent")


def finish(revision, checksum):
    branch = os.environ["BRANCH"]
    head = os.environ["HEAD_SHA"]
    number = test_bottles(branch, head, "public")
    main_unchanged()
    if branch != "main":
        source = api("pulls/" + os.environ["SOURCE_PR"])
        if source["state"] != "open" or source["head"]["sha"] != os.environ["SOURCE_HEAD"]:
            raise ValueError("Source PR changed during anonymous testing")
        merged = api("pulls/" + os.environ["BOTTLE_PR"] + "/merge",
                     {"sha": head, "merge_method": "squash"}, "PUT")
        if not merged["merged"]:
            raise ValueError("Bottle metadata was not merged")
        verify_main(head, merged["sha"])
        api("pulls/" + os.environ["SOURCE_PR"], {"state": "closed"}, "PATCH")
        if branch_head(source["head"]["ref"]) == os.environ["SOURCE_HEAD"]:
            subprocess.run(["gh", "api", "--method", "DELETE",
                            f"repos/{TAP}/git/refs/heads/" + source["head"]["ref"]], check=True)
    else:
        verify_main(head, head)
    if contents("main", FORMULA) != contents(head, FORMULA):
        raise ValueError("Merged formula differs from the tested bottles")
    Path(os.environ["RUNNER_TEMP"], "verified.json").write_text(json.dumps(
        dict(head=head, run=number, revision=revision, checksum=checksum)))


if __name__ == "__main__":
    version, revision, checksum = (os.environ[k] for k in ("VERSION", "REVISION", "CHECKSUM"))
    if (not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or not re.fullmatch(r"[a-f0-9]{40}", revision)
            or not re.fullmatch(r"[a-f0-9]{64}", checksum)):
        raise ValueError("Invalid release inputs")
    if os.environ["PHASE"] == "prepare":
        prepare(version, revision, checksum)
    else:
        finish(revision, checksum)
