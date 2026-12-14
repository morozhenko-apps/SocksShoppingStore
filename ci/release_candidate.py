"""Bounded public release transport, destination admission and exact cleanup."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile

ROOT = Path("release-candidate")
FILES = ("app.zip", "reports.zip")
SHA = re.compile(r"[0-9a-f]{40}\Z")
MAX_FILES = 20000
MAX_BYTES = 500 * 1024 * 1024


def require(condition):
    if not condition:
        raise ValueError("Release candidate or destination evidence is invalid")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source():
    revision, tag = os.environ["GITHUB_SHA"], os.environ["GITHUB_REF_NAME"]
    require(SHA.fullmatch(revision) and re.fullmatch(r"v\d+\.\d+\.\d+", tag))
    return revision, tag


def archive_files(root):
    require(root.is_dir() and not root.is_symlink())
    files = []
    total = 0
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink())
        if p.is_file():
            name = p.relative_to(root).as_posix()
            require(not any(part.startswith(".") for part in PurePosixPath(name).parts))
            total += p.stat().st_size
            files.append((p, name))
            require(len(files) <= MAX_FILES and total <= MAX_BYTES)
    require(files)
    return files


def unique_object(pairs):
    result = {}
    seen = set()
    for key, value in pairs:
        normalized = key.casefold()
        require(normalized not in seen)
        seen.add(normalized)
        result[key] = value
    return result


def app_config(files):
    for p, name in files:
        require(not re.search(r"\.(pdb|pfx|p12|pem|key|snk|log|trx|sqlite|db)$", name, re.I))
        require("secrets.json" not in name.lower())
        if re.fullmatch(r"appsettings(?:\.[A-Za-z0-9_-]+)?\.json", PurePosixPath(name).name, re.I):
            value = json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
            def inspect(obj):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if re.search(r"secret|password|token|key|connectionstrings", k, re.I):
                            require(v in (None, "", {}, []))
                        else:
                            inspect(v)
                elif isinstance(obj, list):
                    for v in obj:
                        inspect(v)
            inspect(value)


def zip_tree(root, output, app=False):
    files = archive_files(root)
    if app:
        app_config(files)
        require((root / "SocksShoppingStore.dll").is_file())
    else:
        require((root / "index.html").is_file() and (root / "allure/index.html").is_file()
                and (root / "coverage/index.html").is_file())
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for p, name in files:
            z.write(p, name)


def build():
    revision, tag = source()
    ROOT.mkdir()
    zip_tree(Path("publish"), ROOT / FILES[0], app=True)
    zip_tree(Path("site"), ROOT / FILES[1])
    manifest = {"schema": 1, "revision": revision, "tag": tag, "targets": ["azure", "pages"],
                "artifacts": {n: digest(ROOT / n) for n in FILES}}
    (ROOT / "manifest.json").write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")


def verify():
    revision, tag = source()
    require({p.name for p in ROOT.iterdir()} == set(FILES) | {"manifest.json"})
    require(all(p.is_file() and not p.is_symlink() for p in ROOT.iterdir()))
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    require(manifest == {"schema": 1, "revision": revision, "tag": tag, "targets": ["azure", "pages"],
                         "artifacts": {n: digest(ROOT / n) for n in FILES}})


def extract_reports():
    verify()
    destination = Path("site")
    require(not destination.exists())
    destination.mkdir()
    with zipfile.ZipFile(ROOT / FILES[1]) as z:
        infos = z.infolist()
        require(len(infos) <= MAX_FILES and sum(i.file_size for i in infos) <= MAX_BYTES)
        seen = set()
        for i in infos:
            p = PurePosixPath(i.filename)
            require(not p.is_absolute() and "\\" not in i.filename and not any(x in (".", "..") for x in p.parts)
                    and all(not x.startswith(".") for x in p.parts) and i.filename not in seen
                    and not i.is_dir() and (i.external_attr >> 16) & 0o170000 == 0o100000)
            seen.add(i.filename)
        z.extractall(destination)


def public_reports():
    """Only passed synthetic results and containers; never copy raw attachments."""
    root = Path("SocksShoppingStore.Tests")
    out = Path("allure-results")
    out.mkdir(exist_ok=False)
    count = 0
    def clean(value):
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()
                    if k not in ("attachments", "parameters", "statusDetails", "links")}
        if isinstance(value, list):
            return [clean(v) for v in value]
        return value
    for folder in sorted(root.rglob("allure-results")):
        require(not folder.is_symlink())
        for p in sorted(folder.glob("*.json")):
            if not re.fullmatch(r"[a-fA-F0-9-]+-(result|container)\.json", p.name):
                continue
            require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 2 * 1024 * 1024)
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            if p.name.endswith("-result.json"):
                require(data.get("status") == "passed")
                count += 1
            require(not (out / p.name).exists())
            (out / p.name).write_text(json.dumps(clean(data)), encoding="utf-8")
    require(count > 0)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api(path, method="GET", missing=False):
    token = os.environ["GH_TOKEN"]
    repo = os.environ["GITHUB_REPOSITORY"]
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo))
    req = urllib.request.Request("https://api.github.com/repos/" + repo + path, method=method,
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "socks-release-ci"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=15) as response:
            if method == "DELETE":
                require(response.status == 204)
                return None
            raw = response.read(4 * 1024 * 1024 + 1)
            require(len(raw) <= 4 * 1024 * 1024)
            return json.loads(raw)
    except urllib.error.HTTPError as error:
        if missing and error.code == 404:
            return None
        raise


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, timeout=60)


def pages_matches():
    try:
        git("fetch", "--no-tags", "origin", "refs/heads/gh-pages")
        entries = git("ls-tree", "-r", "-z", "FETCH_HEAD").split(b"\x00")
        actual = {}
        for e in entries:
            if not e:
                continue
            meta, name = e.split(b"\t", 1)
            mode, kind, oid = meta.split()
            require(kind == b"blob" and mode in (b"100644", b"100755"))
            actual[name.decode()] = oid.decode()
        expected = {}
        for p, name in archive_files(Path("site")):
            expected[name] = git("hash-object", "--no-filters", str(p)).decode().strip()
        return all(actual.get(n) == h for n, h in expected.items()) and set(actual) - set(expected) <= {".nojekyll"}
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def previous_delivery_is_clear(job_name):
    revision, tag = source()
    run_id = int(os.environ["GITHUB_RUN_ID"])
    # GitHub attempts are not Azure provider reconciliation. Never repeat an
    # ambiguous side effect; an operator must inspect the destination first.
    require(int(os.environ["GITHUB_RUN_ATTEMPT"]) == 1)
    data = api(f"/actions/workflows/test-and-report.yml/runs?event=workflow_dispatch&head_sha={revision}&per_page=100")
    runs = data["workflow_runs"]
    require(len(runs) < 100 and data["total_count"] == len(runs))
    require(sum(run['id'] == run_id for run in runs) == 1)
    for run in runs:
        if run["id"] == run_id:
            require(run['head_branch'] == tag or run.get('display_title') == f'release-v1:{tag}:{revision}')
            continue
        if run["head_branch"] != tag and run.get("display_title") != f"release-v1:{tag}:{revision}":
            # Other branch runs on the same revision cannot publish.
            require(run["head_branch"] is not None)
            continue
        require(run["status"] == "completed" and run["run_attempt"] == 1)
        jobs = api(f"/actions/runs/{run['id']}/attempts/1/jobs?per_page=100")
        require(jobs["total_count"] == len(jobs["jobs"]) and len(jobs["jobs"]) < 100)
        for job in jobs["jobs"]:
            if job["name"] in (job_name, "Full release regression and deployment"):
                # The legacy combined job could already have deployed.
                if job.get("conclusion") == "skipped":
                    continue
                steps = job["steps"]
                require(isinstance(steps, list) and steps)
                delivery = [step for step in steps
                            if step["name"] in ("Deploy to Azure App Service", "Deploy Reports to GitHub Pages")]
                if job["name"] == job_name:
                    require(len(delivery) == 1)
                # The new combined-name quality job is distinguishable only
                # by its exact candidate-upload step, never by absent steps alone.
                elif not delivery:
                    require(any(step["name"] == "Upload exact temporary release candidates" for step in steps))
                require(all(step["conclusion"] == "skipped" for step in delivery))
    return True


def pages_admission():
    if pages_matches():
        deliver = False
    else:
        require(previous_delivery_is_clear("Deliver and verify reports"))
        deliver = True
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"deliver={str(deliver).lower()}\n")


def run_artifacts(run, revision):
    """Validate the entire bounded run inventory before any destructive call."""
    rows = []
    total = None
    ids, names = set(), set()
    for page in range(1, 101):
        data = api(f"/actions/runs/{run}/artifacts?per_page=100&page={page}")
        count = data["total_count"]
        batch = data["artifacts"]
        require(type(count) is int and 0 <= count <= 10000
                and isinstance(batch, list) and len(batch) <= 100)
        if total is None:
            total = count
        require(count == total)
        for a in batch:
            ident, name = a["id"], a["name"]
            owner = a["workflow_run"]
            require(type(ident) is int and ident > 0 and ident not in ids
                    and isinstance(name, str) and name not in names
                    and re.fullmatch(r"socks-release-" + run + r"-[1-9][0-9]*", name)
                    and owner["id"] == int(run) and owner["head_sha"] == revision)
            ids.add(ident)
            names.add(name)
            rows.append(a)
        require(len(rows) <= total)
        if len(rows) == total:
            return rows
        require(batch)
    raise ValueError("Incomplete artifact inventory")


def cleanup():
    ident = os.environ["ARTIFACT_ID"]
    run = os.environ["GITHUB_RUN_ID"]
    revision, _ = source()
    require(re.fullmatch(r"[1-9][0-9]*", ident) and re.fullmatch(r"[1-9][0-9]*", run))
    current = api("/actions/artifacts/" + ident, missing=True)
    rows = run_artifacts(run, revision)
    if current is not None:
        require(current["id"] == int(ident)
                and current["workflow_run"]["id"] == int(run)
                and current["workflow_run"]["head_sha"] == revision
                and any(a["id"] == int(ident) and a["name"] == current["name"] for a in rows))
    else:
        require(all(a["id"] != int(ident) for a in rows))
    for a in rows:
        path = "/actions/artifacts/" + str(a["id"])
        api(path, method="DELETE", missing=True)
        require(api(path, missing=True) is None)
    require(not run_artifacts(run, revision))

def main():
    actions = {"build": build, "verify": verify, "extract-reports": extract_reports, "reports": public_reports,
               "pages-admission": pages_admission, "pages-verify": lambda: require(pages_matches()),
               "azure-admission": lambda: require(previous_delivery_is_clear("Deliver app to Azure")),
               "cleanup": cleanup}
    try:
        require(len(sys.argv) == 2 and sys.argv[1] in actions)
        actions[sys.argv[1]]()
        print("Release contract check passed.")
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile):
        print("Release contract check failed; inspect scoped evidence before retrying.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
