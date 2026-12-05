"""Check the planning baseline without third-party dependencies."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "SPEC.md", "REQUIREMENTS.md", "ARCHITECTURE.md", "AGENTS.md",
    "API.md", "DATA_MODEL.md", "TESTING.md", "ROADMAP.md", "DEVELOPMENT.md",
]
paths = [ROOT / "docs" / name for name in REQUIRED] + [
    ROOT / "AGENTS.md", ROOT / "README.md",
]
errors = []
for path in paths:
    if not path.is_file():
        errors.append(f"Missing: {path.relative_to(ROOT)}")
        continue
    content = path.read_text(encoding="utf-8")
    if not re.search(r"```mermaid\s*\n[\s\S]+?\n```", content):
        errors.append(f"Missing Mermaid diagram: {path.relative_to(ROOT)}")
    if re.search(r"^(<{7}|={7}|>{7})(?:\s|$)", content, re.M):
        errors.append(f"Possible merge conflict: {path.relative_to(ROOT)}")
    if re.search(r"cm_api_[A-Za-z0-9]{12,}", content):
        errors.append(f"Possible Lehmus secret: {path.relative_to(ROOT)}")
    for link in re.findall(r"\[[^\]\n]+\]\(([^)\s]+)\)", content):
        if "://" in link or link.startswith(("#", "mailto:")):
            continue
        target = link.split("#", 1)[0]
        if target and not (path.parent / target).exists():
            errors.append(f"Broken local link in {path.relative_to(ROOT)}: {link}")
if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
print(f"Documentation checks passed ({len(paths)} files).")
