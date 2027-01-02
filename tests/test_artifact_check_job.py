from __future__ import annotations

import hashlib
import importlib
import io
import runpy
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from mainsequence_sdk_tutorial.contracts import (
    ARTIFACT_CHECK_ARTIFACT,
    ARTIFACT_CHECK_BUCKET,
    ARTIFACT_CHECK_JOB_ENTRYPOINT,
    MIGRATION_NAMESPACE,
)

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
JOB_MODULE = "scripts.artifact_check"
SIGNED_ADDRESS = "https://storage.example.invalid/signed"


class Storage:
    """Stands for the platform and its storage: what was uploaded, read and deleted."""

    def __init__(self) -> None:
        self.files: dict[tuple[str, str], bytes] = {}
        self.buckets: set[str] = set()
        self.deleted: list[str] = []
        self.gives: bytes | None = None
        self.upload_error: Exception | None = None

    def upload_file(self, filepath: str, name: str, bucket_name: str) -> SimpleNamespace:
        if self.upload_error is not None:
            raise self.upload_error
        self.buckets.add(bucket_name)
        self.files[(bucket_name, name)] = Path(filepath).read_bytes()
        return SimpleNamespace(content=SIGNED_ADDRESS)

    def filter(self, name: str) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(delete=lambda found=found: self._delete(found))
            for found in sorted(self.buckets)
            if found == name
        ]

    def _delete(self, name: str) -> None:
        self.buckets.discard(name)
        self.deleted.append(name)

    def urlopen(self, address: str, timeout: int) -> io.BytesIO:
        assert address == SIGNED_ADDRESS and timeout > 0
        stored = self.files[(ARTIFACT_CHECK_BUCKET, ARTIFACT_CHECK_ARTIFACT)]
        return io.BytesIO(stored if self.gives is None else self.gives)


@pytest.fixture
def storage() -> Storage:
    return Storage()


@pytest.fixture
def artifact_check(storage: Storage, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.delitem(sys.modules, JOB_MODULE, raising=False)
    module = importlib.import_module(JOB_MODULE)
    monkeypatch.setattr(module.Artifact, "upload_file", storage.upload_file)
    monkeypatch.setattr(module.Bucket, "filter", storage.filter)
    monkeypatch.setattr(module.urllib.request, "urlopen", storage.urlopen)
    yield module
    sys.modules.pop(JOB_MODULE, None)


def test_the_check_names_its_own_bucket() -> None:
    assert ARTIFACT_CHECK_BUCKET == f"{MIGRATION_NAMESPACE}-artifact-check"
    assert "_" not in ARTIFACT_CHECK_BUCKET


def test_a_run_stores_reads_back_and_leaves_no_bucket(
    artifact_check: ModuleType, storage: Storage, capsys: pytest.CaptureFixture[str]
) -> None:
    artifact_check.main()

    stored = storage.files[(ARTIFACT_CHECK_BUCKET, ARTIFACT_CHECK_ARTIFACT)]
    assert len(stored) == 4096
    assert storage.deleted == [ARTIFACT_CHECK_BUCKET] and not storage.buckets
    digest = hashlib.sha256(stored).hexdigest()
    assert capsys.readouterr().out == f"Stored and read back 4096 bytes, sha256 {digest}.\n"


def test_each_run_stores_new_content(artifact_check: ModuleType, storage: Storage) -> None:
    artifact_check.main()
    first = storage.files[(ARTIFACT_CHECK_BUCKET, ARTIFACT_CHECK_ARTIFACT)]
    artifact_check.main()

    assert storage.files[(ARTIFACT_CHECK_BUCKET, ARTIFACT_CHECK_ARTIFACT)] != first


def test_a_run_fails_when_storage_gives_back_another_file(
    artifact_check: ModuleType, storage: Storage
) -> None:
    storage.gives = b"another file"

    with pytest.raises(SystemExit, match="Storage gave back another file"):
        artifact_check.main()

    assert storage.deleted == [ARTIFACT_CHECK_BUCKET]


def test_a_run_fails_with_the_upload_error_when_storage_is_not_reached(
    artifact_check: ModuleType, storage: Storage
) -> None:
    storage.upload_error = ConnectionError("The file did not reach storage")

    with pytest.raises(ConnectionError, match="did not reach storage"):
        artifact_check.main()

    # Nothing was stored, so no Bucket exists and none is deleted.
    assert storage.deleted == [] and not storage.files


def test_the_platform_runs_the_job_entrypoint_as_a_script() -> None:
    assert ARTIFACT_CHECK_JOB_ENTRYPOINT == "scripts/artifact_check.py"

    # Importing the script does nothing: the run starts only under __main__.
    namespace = runpy.run_path(str(CODE_REPOSITORY_ROOT / ARTIFACT_CHECK_JOB_ENTRYPOINT))
    assert callable(namespace["main"])
