import json
import shutil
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
    assert json.loads((site / "data" / "release.json").read_text())["release_id"] == "test"
    assert (site / "NOTICE.md").read_text() == (dist_data / "NOTICE.md").read_text()


def test_site_has_no_file_connect_would_drop(web_dist, dist_data, tmp_path):
    # rsconnect leaves every manifest.json out of a bundle, at any depth (it is
    # Connect's own deployment manifest), so a data file by that name never arrives.
    site = assemble_site(web_dist, dist_data, tmp_path / "site")
    assert not [p for p in site.rglob("manifest.json")]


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


def _copy(dist_data, tmp_path):
    copy = tmp_path / "data"
    shutil.copytree(dist_data, copy)
    return copy


def test_symlinks_in_bundle_are_refused(web_dist, dist_data, tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    (private / "secret.txt").write_text("secret")
    copy = _copy(dist_data, tmp_path)
    (copy / "extra").symlink_to(private, target_is_directory=True)
    with pytest.raises(InvalidBundleError, match="symlink"):
        assemble_site(web_dist, copy, tmp_path / "site")
    assert not (tmp_path / "site").exists()


def test_web_build_must_have_index(dist_data, tmp_path):
    empty = tmp_path / "empty-web"
    empty.mkdir()
    with pytest.raises(InvalidBundleError, match="index.html"):
        assemble_site(empty, dist_data, tmp_path / "site")


def test_production_floors_apply(web_dist, dist_data, tmp_path):
    copy = _copy(dist_data, tmp_path)
    manifest = json.loads((copy / "release.json").read_text())
    manifest["mode"] = "production"
    (copy / "release.json").write_text(json.dumps(manifest))
    with pytest.raises(InvalidBundleError, match="expected at least"):
        assemble_site(web_dist, copy, tmp_path / "site")
