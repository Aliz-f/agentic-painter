"""Prepare the local delivery package from a clean Git commit, without inference."""

import argparse
import hashlib
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from select_submission_seed import PRIMARY, ROOT, validate_seed_store

FORBIDDEN = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
             ".ruff_cache", ".mypy_cache", ".idea", ".vscode"}
SECRET_PATTERNS = [
    rb"cm_api_[A-Za-z0-9_-]{12,}",
    rb"gh[pousr]_[A-Za-z0-9]{20,}",
    rb"github_pat_[A-Za-z0-9_]{20,}",
    rb"sk-(?:proj-)?[A-Za-z0-9_-]{20,}",
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    rb"(?i)(?:LEHMUS_API_KEY|OPENAI_API_KEY)\s*[:=]\s*['\"]?[A-Za-z0-9_-]{16,}",
]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_path(name: str) -> None:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Unsafe archive member.")
    if any(part in FORBIDDEN for part in path.parts):
        raise ValueError(f"Unwanted archive member: {name}")
    if path.parts[0] in {"data", "outputs", "dist", "build"}:
        raise ValueError(f"Runtime output in source archive: {name}")
    if any(
        (part == ".env" or part.startswith(".env.")) and part != ".env.example"
        for part in path.parts
    ) or name.endswith((".run.lock", "-wal", "-shm", "-journal")):
        raise ValueError(f"Private environment or temporary database file: {name}")


def scan_evidence(seed: Path) -> None:
    findings = []
    for path in sorted(seed.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            if any(re.search(pattern, data) for pattern in SECRET_PATTERNS):
                findings.append(path.relative_to(seed).as_posix())
    if findings:
        # Never print the matching secret.
        raise ValueError("Possible secret patterns in archive files: " + ", ".join(findings))
    print("Archive credential-pattern scan passed; manual personal-data review is still required.")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def package(output: Path, approve_data: bool) -> None:
    if output.exists():
        raise ValueError("Output already exists; choose a new directory.")
    if output.is_relative_to(ROOT):
        raise ValueError("Choose an output directory outside the repository.")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Tracked source has changes; commit and verify first.")
    commit = git("rev-parse", "HEAD")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".submission-") as temp:
        staging = Path(temp) / "package"
        staging.mkdir()
        source = staging / "agentic-painter-source.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", str(source), commit],
                       cwd=ROOT, check=True)
        extracted = Path(temp) / "source"
        with zipfile.ZipFile(source) as archive:
            for info in archive.infolist():
                inspect_path(info.filename)
                if stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError("Source archive contains a symbolic link.")
            if archive.testzip() is not None:
                raise ValueError("Source ZIP CRC verification failed.")
            archive.extractall(extracted)
        required = (
            "README.md", "LICENSE", ".env.example", "compose.yaml", "scripts/start.sh",
            "backend/requirements.txt", "backend/uv.lock", "backend/pyproject.toml",
            "frontend/package-lock.json", "frontend/package.json", "submission/README.md",
        )
        for name in required:
            if not (extracted / name).is_file():
                raise ValueError(f"Missing required source file: {name}")
        seed = extracted / "examples" / "seed-data"
        manifest = validate_seed_store(seed)
        if [run["id"] for run in manifest["runs"]] != list(PRIMARY):
            raise ValueError("Release requires the eight selected runs; run selection and commit.")
        scan_evidence(extracted)
        if not approve_data:
            raise ValueError("Review private data before rerunning with --approve-data.")
        results = staging / "results"
        results.mkdir()
        for run_id, name in PRIMARY.items():
            dest = results / name
            shutil.copytree(seed / "runs" / run_id, dest)
            expected = {
                path.split("/", 2)[2]: meta["sha256"]
                for path, meta in manifest["files"].items()
                if path.startswith(f"runs/{run_id}/")
            }
            actual = {
                path.relative_to(dest).as_posix(): digest(path)
                for path in dest.rglob("*") if path.is_file()
            }
            if actual != expected:
                raise ValueError(f"Raw result verification failed: {name}")
        readme = (extracted / "submission" / "README.md").read_text(encoding="utf-8")
        readme = readme.replace("{{SOURCE_COMMIT}}", commit)
        if "{{SOURCE_COMMIT}}" in readme:
            raise ValueError("Unresolved source revision.")
        (staging / "README.md").write_text(readme, encoding="utf-8")
        for link in re.findall(r"\[[^\]\n]+\]\(([^)\s]+)\)", readme):
            if "://" in link or link.startswith("#"):
                continue
            if not (staging / link.split("#", 1)[0]).exists():
                raise ValueError(f"Broken submission link: {link}")
        members = sorted(path for path in staging.rglob("*") if path.is_file())
        sums = [(digest(path), path.relative_to(staging).as_posix()) for path in members]
        (staging / "SHA256SUMS").write_text(
            "".join(f"{sha}  {name}\n" for sha, name in sums), encoding="utf-8"
        )
        for sha, name in sums:
            if digest(staging / name) != sha:
                raise ValueError(f"Final checksum mismatch: {name}")
        staging.rename(output)
    print(f"Source commit: {commit}")
    print(f"Package: {output}")
    for path in sorted(output.iterdir()):
        size = sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.is_dir() else path.stat().st_size
        print(f"{path.name}: {size} bytes")
    print(f"Source ZIP SHA-256: {digest(output / 'agentic-painter-source.zip')}")
    print("Package created locally. No upload or publication performed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT.parent / "agentic-painter-submission")
    parser.add_argument("--approve-data", action="store_true",
                        help="Confirm manual review and approval of selected historical data")
    args = parser.parse_args()
    package(args.output.resolve(), args.approve_data)


if __name__ == "__main__":
    main()
