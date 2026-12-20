"""`lae site`: the deployable static site — a web build (fresh directory or a
prebuilt .tar.gz from CI) with a validated data bundle under data/."""
from __future__ import annotations

import shutil
import tarfile
import tempfile
from pathlib import Path

from lae_pipeline.fsutil import replace_dir
from lae_pipeline.validate import Floors, validate_bundle


class InvalidBundleError(ValueError):
    pass


def _extract(archive: Path, dest: Path) -> None:
    with tarfile.open(archive) as tar:
        # The "data" filter rejects absolute paths, ".." and links that escape dest.
        try:
            tar.extractall(dest, filter="data")
        except tarfile.FilterError as exc:
            raise InvalidBundleError(f"{archive.name}: unsafe path in archive ({exc})") from exc


def _symlinks(root: Path) -> list[Path]:
    # rglob doesn't descend into linked directories, so validation alone can't
    # see what a link points at; refuse links outright rather than publish it.
    return [p for p in root.rglob("*") if p.is_symlink()]


def assemble_site(web_dist: Path, dist_data: Path, out: Path) -> Path:
    if links := _symlinks(dist_data):
        raise InvalidBundleError(f"bundle contains symlinks: {[str(p.relative_to(dist_data)) for p in links[:5]]}")
    errors = validate_bundle(dist_data, floors=Floors())
    if errors:
        raise InvalidBundleError("refusing to assemble an invalid bundle: " + "; ".join(errors[:5]))
    staging = out.with_name(out.name + ".staging")
    if staging.exists():
        shutil.rmtree(staging)
    with tempfile.TemporaryDirectory() as tmp:
        web = web_dist
        if web_dist.is_file():
            web = Path(tmp) / "web"
            _extract(web_dist, web)
        if not (web / "index.html").is_file():
            raise InvalidBundleError(f"{web_dist.name}: web build has no index.html at its root")
        if links := _symlinks(web):
            raise InvalidBundleError(f"web build contains symlinks: {[str(p.relative_to(web)) for p in links[:5]]}")
        shutil.copytree(web, staging)
    shutil.copytree(dist_data, staging / "data")
    shutil.copy2(dist_data / "NOTICE.md", staging / "NOTICE.md")
    replace_dir(staging, out)
    return out
