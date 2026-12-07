"""Check project documentation and relative links without extra dependencies."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md", "AGENTS.md", "CHANGELOG.md", "docs/README.md",
    "docs/SPEC.md", "docs/REQUIREMENTS.md", "docs/ARCHITECTURE.md",
    "docs/AGENTS.md", "docs/API.md", "docs/DATA_MODEL.md", "docs/TESTING.md",
    "docs/WORKFLOW.md", "docs/CANVAS.md", "docs/PAINTER.md", "docs/CRITIC.md",
    "docs/VISION.md", "docs/FOUNDATION.md", "docs/DEPLOYMENT.md",
    "docs/FRONTEND.md", "docs/UI_DESIGN.md", "docs/BACKEND_VALIDATION.md",
    "docs/EVALUATION.md", "docs/PAINTER_BENCHMARK.md", "docs/DEVELOPMENT.md",
    "docs/decisions/README.md", "backend/README.md", "frontend/README.md",
    "backend/app/domain/README.md", "backend/app/application/README.md",
    "backend/app/infrastructure/agents/README.md",
    "backend/app/infrastructure/canvas/README.md",
    "backend/app/infrastructure/persistence/README.md",
    "backend/app/presentation/api/README.md", "backend/prompts/README.md",
    "backend/tests/README.md", "scripts/README.md", "examples/README.md",
    "examples/prompts.md",
    "examples/robot-portrait/README.md", ".github/pull_request_template.md",
]
paths = {ROOT / name for name in REQUIRED}
paths.update((ROOT / "docs").rglob("*.md"))
errors = []
for path in sorted(paths):
    if not path.is_file():
        errors.append(f"Missing: {path.relative_to(ROOT)}")
        continue
    content = path.read_text(encoding="utf-8")
    if re.search(r"^(<{7}|={7}|>{7})(?:\s|$)", content, re.M):
        errors.append(f"Possible merge conflict: {path.relative_to(ROOT)}")
    if re.search(r"cm_api_[A-Za-z0-9]{12,}", content):
        errors.append(f"Possible Lehmus secret: {path.relative_to(ROOT)}")
    if re.search(r"\bphases?[\s_-]+\d|\bphase\d|\bPROJECT_STATE\.md\b|\bROADMAP\.md\b",
                 content, re.I):
        errors.append(f"Obsolete project-planning reference: {path.relative_to(ROOT)}")
    for diagram in re.findall(r"```mermaid\s*\n([\s\S]*?)```", content):
        if diagram.lstrip().startswith("sequenceDiagram"):
            for line in diagram.splitlines():
                if ";" in line:
                    errors.append(
                        f"Sequence diagram uses a literal semicolon: {path.relative_to(ROOT)}"
                    )
                    break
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
