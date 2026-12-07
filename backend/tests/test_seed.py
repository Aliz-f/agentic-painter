import asyncio
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import ConfigurationError
from app.infrastructure.persistence.seed import (
    MARKER_NAME,
    SeedDataError,
    initialize_seed_store,
    validate_seed_store,
)
from app.infrastructure.persistence.sqlite import SQLiteRunStore
from app.presentation.api.main import create_app

SEED_ROOT = Path(__file__).resolve().parents[2] / "examples" / "seed-data"


def copy_seed(tmp_path):
    target = tmp_path / "seed"
    shutil.copytree(SEED_ROOT, target)
    return target


def test_bundled_seed_is_consistent_and_initializes_fresh_store(tmp_path):
    manifest = validate_seed_store(SEED_ROOT)
    root = tmp_path / "data" / "runs"
    assert initialize_seed_store(root, SEED_ROOT) is True
    store = SQLiteRunStore(root)
    history = list(reversed(store.list_runs()))
    assert [row["id"] for row in history] == [run["id"] for run in manifest["runs"]]
    assert len(history) == 10
    assert {row["status"] for row in history} == {"completed", "failed", "interrupted"}
    for row in history:
        rounds = store.list_rounds(row["id"])
        for round_row in rounds:
            if round_row["image_path"] and round_row["status"] != "error":
                assert store.read_image(row["id"], round_row["round_number"]).startswith(
                    b"\x89PNG\r\n\x1a\n"
                )


def test_existing_store_is_preserved_and_repeat_is_idempotent(tmp_path):
    root = tmp_path / "data" / "runs"
    existing = SQLiteRunStore(root)
    assert existing.list_runs() == []
    before = existing.database.read_bytes()
    assert initialize_seed_store(root, SEED_ROOT) is False
    assert existing.database.read_bytes() == before
    assert existing.list_runs() == []

    seeded = tmp_path / "fresh" / "runs"
    assert initialize_seed_store(seeded, SEED_ROOT) is True
    first = SQLiteRunStore(seeded).list_runs()
    assert initialize_seed_store(seeded, SEED_ROOT) is False
    assert SQLiteRunStore(seeded).list_runs() == first


@pytest.mark.parametrize("problem", ["missing", "corrupt"])
def test_missing_or_corrupt_seed_does_not_initialize_target(tmp_path, problem):
    seed = copy_seed(tmp_path)
    if problem == "missing":
        (seed / "manifest.json").unlink()
    else:
        image = next((seed / "runs").glob("*/round_001.png"))
        image.write_bytes(b"not a png")
    root = tmp_path / "target" / "runs"
    with pytest.raises(SeedDataError):
        initialize_seed_store(root, seed)
    assert not (root.parent / "painter.sqlite3").exists()
    assert not root.exists()


def test_interrupted_publication_recovers_without_duplicates(monkeypatch, tmp_path):
    root = tmp_path / "data" / "runs"
    real_replace = os.replace
    interrupted = False

    def fail_database_publication(source, target):
        nonlocal interrupted
        if Path(source).name == "painter.sqlite3" and not interrupted:
            interrupted = True
            raise OSError("simulated interruption")
        return real_replace(source, target)

    monkeypatch.setattr("app.infrastructure.persistence.seed.os.replace", fail_database_publication)
    with pytest.raises(OSError, match="simulated interruption"):
        initialize_seed_store(root, SEED_ROOT)
    assert root.is_dir()
    assert not (root.parent / "painter.sqlite3").exists()
    assert (root.parent / MARKER_NAME).is_file()

    monkeypatch.setattr("app.infrastructure.persistence.seed.os.replace", real_replace)
    assert initialize_seed_store(root, SEED_ROOT) is True
    assert len(SQLiteRunStore(root).list_runs()) == 10
    assert not (root.parent / MARKER_NAME).exists()


def test_concurrent_initialization_has_one_publisher(tmp_path):
    root = tmp_path / "data" / "runs"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: initialize_seed_store(root, SEED_ROOT), range(2)))
    assert sorted(results) == [False, True]
    assert len(SQLiteRunStore(root).list_runs()) == 10


def test_seeded_examples_are_available_without_model_configuration(monkeypatch, tmp_path):
    def missing():
        raise ConfigurationError("Missing model configuration.")

    monkeypatch.setattr("app.presentation.api.main.load_settings", missing)
    root = tmp_path / "data" / "runs"
    app = create_app(output_root=root, seed_root=SEED_ROOT)

    async def exercise():
        async with app.router.lifespan_context(app):
            print("seed-api: lifespan")
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000"
            ) as client:
                assert (await client.get("/api/health")).json()["model_configured"] is False
                print("seed-api: health")
                history = (await client.get("/api/v1/runs")).json()["items"]
                print("seed-api: history")
                assert len(history) == 10
                run_id = history[0]["id"]
                rounds = (await client.get(f"/api/v1/runs/{run_id}/rounds")).json()
                print("seed-api: rounds")
                assert rounds
                image = await client.get(rounds[0]["image_url"])
                print("seed-api: image")
                assert image.status_code == 200
                assert sha256(image.content).hexdigest() == rounds[0]["image_sha256"]
                assert (
                    await client.get(f"/api/v1/runs/{run_id}/conversation")
                ).status_code == 200
                print("seed-api: conversation")
                assert (await client.get(f"/api/v1/runs/{run_id}/metrics")).status_code == 200
                print("seed-api: metrics")
                exported = await client.get(f"/api/v1/runs/{run_id}/export")
                print("seed-api: export")
                assert exported.status_code == 200
                assert (
                    await client.post("/api/v1/runs", json={"subject": "No key"})
                ).status_code == 503

    asyncio.run(exercise())
