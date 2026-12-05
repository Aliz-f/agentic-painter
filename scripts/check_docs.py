"""Check all authored Markdown without third-party dependencies."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md", "AGENTS.md", "CHANGELOG.md", "docs/PROJECT_STATE.md",
    "docs/SPEC.md", "docs/REQUIREMENTS.md", "docs/ARCHITECTURE.md",
    "docs/AGENTS.md", "docs/API.md", "docs/DATA_MODEL.md", "docs/TESTING.md",
    "docs/ROADMAP.md", "docs/DEVELOPMENT.md", "docs/decisions/README.md",
    ".github/pull_request_template.md",
]
paths = {ROOT / name for name in REQUIRED}
paths.update((ROOT / "docs").rglob("*.md"))
errors = []
for path in sorted(paths):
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
