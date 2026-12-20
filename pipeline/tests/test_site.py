import json
import tarfile

import pytest

from lae_pipeline.export import export_bundle
from lae_pipeline.site import InvalidBundleError, assemble_site


@pytest.fixture(scope="module")
def dist_data(fixture_config, built_release):
    return export_bundle(fixture_config, built_release)


@pytest.fixture
def web_dist(tmp_path):
    web = tmp_path / "web-dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<!doctype html><title>x</title>")
    (web / "assets" / "app.js").write_text("console.log(1)")
    return web


def test_site_assembled_from_web_build_and_bundle(web_dist, dist_data, tmp_path):
    site = assemble_site(web_dist, dist_data, tmp_path / "site")
    assert (site / "index.html").exists() and (site / "assets" / "app.js").exists()
    assert json.loads((site / "data" / "manifest.json").read_text())["release_id"] == "test"
    assert (site / "NOTICE.md").read_text() == (dist_data / "NOTICE.md").read_text()


def test_site_accepts_prebuilt_archive(web_dist, dist_data, tmp_path):
    archive = tmp_path / "web-dist.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(web_dist, arcname=".")
    site = assemble_site(archive, dist_data, tmp_path / "site")
    assert (site / "index.html").exists() and (site / "data" / "languages.json").exists()


def test_site_refuses_invalid_bundle(web_dist, dist_data, tmp_path):
    broken = tmp_path / "data"
    broken.mkdir()
    for path in dist_data.rglob("*"):
        if path.is_file():
            target = broken / path.relative_to(dist_data)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    (broken / "countries.json").write_text("[]")
    with pytest.raises(InvalidBundleError, match="checksum"):
        assemble_site(web_dist, broken, tmp_path / "site")


def test_archive_paths_cannot_escape(dist_data, tmp_path):
    evil = tmp_path / "evil.tar.gz"
    payload = tmp_path / "payload.txt"
    payload.write_text("x")
    with tarfile.open(evil, "w:gz") as tar:
        tar.add(payload, arcname="../escaped.txt")
    with pytest.raises(InvalidBundleError):
        assemble_site(evil, dist_data, tmp_path / "site")
    assert not (tmp_path / "escaped.txt").exists()
