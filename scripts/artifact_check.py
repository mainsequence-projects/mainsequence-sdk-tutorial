"""Main Sequence Job: store a file as an Artifact and read it back from storage.

An Artifact's file lives in the storage of the Organization's cloud, and the SDK sends and
reads it there directly, at a signed address. This Job does both from inside a run, so a run
that succeeds shows that a workload placed in that cloud reaches the storage, in both
directions. It needs no table and no declared access: its first upload creates the Bucket, the
Job's own identity owns what it creates, and the Bucket is removed again before the run ends.

No deployment step runs this Job. Run it by hand, or let the platform's own tests run it.
"""

from __future__ import annotations

import hashlib
import secrets
import tempfile
import urllib.request
from pathlib import Path

from mainsequence.client import Artifact, Bucket

from mainsequence_sdk_tutorial.contracts import ARTIFACT_CHECK_ARTIFACT, ARTIFACT_CHECK_BUCKET

READ_TIMEOUT_SECONDS = 60


def store_and_read_back(content: bytes) -> str:
    """Store the content as the check's Artifact and return the digest of what storage gives."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / ARTIFACT_CHECK_ARTIFACT
        path.write_bytes(content)
        artifact = Artifact.upload_file(
            str(path), name=ARTIFACT_CHECK_ARTIFACT, bucket_name=ARTIFACT_CHECK_BUCKET
        )
    # `content` is the Artifact's signed address in storage: no platform credential goes with it.
    with urllib.request.urlopen(artifact.content, timeout=READ_TIMEOUT_SECONDS) as response:
        return hashlib.sha256(response.read()).hexdigest()


def remove_bucket() -> None:
    """Delete the check's Bucket with what it holds; a run that stored nothing finds none."""
    for bucket in Bucket.filter(name=ARTIFACT_CHECK_BUCKET):
        bucket.delete()


def main() -> None:
    # New content for each run, so an older file can never pass for this run's.
    content = secrets.token_bytes(4096)
    stored = hashlib.sha256(content).hexdigest()
    try:
        read = store_and_read_back(content)
    finally:
        remove_bucket()
    if read != stored:
        raise SystemExit(f"Storage gave back another file: stored {stored}, read {read}.")
    print(f"Stored and read back {len(content)} bytes, sha256 {stored}.", flush=True)


if __name__ == "__main__":
    main()
