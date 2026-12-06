"""Check the console readiness message without requiring Docker."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    scripts = root / "scripts"
    scripts.mkdir()
    shutil.copyfile(ROOT / "scripts/start.sh", scripts / "start.sh")
    docker = root / "docker"
    docker.write_text(
        '#!/bin/sh\n'
        '[ "$*" = "compose up --build -d --wait --wait-timeout 120" ] || exit 99\n'
        '[ -d data ] && [ -n "$PAINTER_UID" ] && [ -n "$PAINTER_GID" ] || exit 98\n'
        'exit "$TEST_EXIT"\n',
        encoding="utf-8",
    )
    docker.chmod(0o755)
    env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"])
    env.pop("PAINTER_DATA_DIR", None)
    for code in (0, 7):
        result = subprocess.run(
            ["sh", str(scripts / "start.sh")],
            cwd="/",
            env=dict(env, TEST_EXIT=str(code)),
            text=True,
            capture_output=True,
        )
        assert result.returncode == code, result
        if code == 0:
            assert "Both containers are healthy." in result.stdout
            assert "http://127.0.0.1:5173" in result.stdout
            assert "http://127.0.0.1:5173/api/health" in result.stdout
            assert "http://backend:8000 (not published to host)" in result.stdout
        else:
            assert not result.stdout, result
print("Startup message checks passed: success only after Compose succeeds; failure propagated.")
