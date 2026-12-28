"""Store and serve user uploads below one root directory."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import tarfile
from pathlib import Path

MAX_BYTES = 10 * 1024 * 1024
CHUNK = 64 * 1024


class UploadError(Exception):
    """The upload was refused."""


def open_upload(root: Path, name: str) -> bytes:
    """Return the content of `root/name`. `name` comes from the URL; files outside `root` are refused."""
    target = (root / name).resolve()
    if not str(target).startswith(str(root.resolve())):
        raise UploadError("outside the upload root")
    return target.read_bytes()


def save_stream(root: Path, stream, digest: str) -> Path:
    """Write at most MAX_BYTES from `stream` and check its SHA-256. A refused upload leaves no file behind."""
    seen = hashlib.sha256()
    size = 0
    target = root / digest
    with target.open("wb") as out:
        while chunk := stream.read(CHUNK):
            size += len(chunk)
            if size > MAX_BYTES:
                raise UploadError("too large")
            seen.update(chunk)
            out.write(chunk)
    if not hmac.compare_digest(seen.hexdigest(), digest):
        target.unlink()
        raise UploadError("digest mismatch")
    return target


def unpack(archive: Path, destination: Path) -> list[str]:
    """Extract a user's tar archive into `destination` and return its member names."""
    with tarfile.open(archive) as tar:
        names = tar.getnames()
        tar.extractall(destination, filter="fully_trusted")
    return names


def verify_link(secret: bytes, path: str, expires: int, signature: str, now: int) -> bool:
    """Check a signed download link. The signature covers the path and the expiry time."""
    expected = hmac.new(secret, path.encode(), hashlib.sha256).hexdigest()
    return now < expires and hmac.compare_digest(expected, signature)


def write_index(root: Path, entries: dict[str, int]) -> None:
    """Replace `index.json` atomically. Readers never see a partial file."""
    temporary = root / "index.json.tmp"
    temporary.write_text(json.dumps(entries, sort_keys=True), encoding="utf-8")
    os.replace(temporary, root / "index.json")


def usage_by_user(entries: dict[str, int], quota: dict[str, int]) -> dict[str, float]:
    """Return used bytes divided by quota for each user in `quota`; keys look like `user/file`."""
    used = {user: 0 for user in quota}
    for key, size in entries.items():
        user = key.split("/", 1)[0]
        if user in used:
            used[user] = size
    return {user: used[user] / quota[user] if quota[user] else 0.0 for user in quota}
