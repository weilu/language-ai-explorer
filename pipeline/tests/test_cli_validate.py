import json

import pytest

from lae_pipeline.cli import main
from lae_pipeline.validate import Floors, validate_bundle

from conftest import FIXTURES


@pytest.fixture(scope="module")
def cli_dist(tmp_path_factory):
    out = tmp_path_factory.mktemp("cli")
    code = main(["all", "--skip-fetch", "--mode", "fixture", "--release-id", "test",
                 "--snapshot-date", "2026-12-19", "--raw-dir", str(FIXTURES), "--manual-dir", str(FIXTURES),
                 "--reference-dir", str(FIXTURES / "reference"), "--curated-dir", str(out / "curated"),
                 "--dist-dir", str(out / "dist")])
    assert code == 0
    return out / "dist" / "data"


def test_cli_all_on_fixtures(cli_dist):
    assert json.loads((cli_dist / "manifest.json").read_text())["mode"] == "fixture"
    assert validate_bundle(cli_dist, expect_mode="fixture") == []


def test_validate_detects_tampered_file(cli_dist, tmp_path):
    copy = tmp_path / "data"
    copy.mkdir()
    for path in cli_dist.rglob("*"):
        if path.is_file():
            target = copy / path.relative_to(cli_dist)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    (copy / "countries.json").write_text((copy / "countries.json").read_text().replace("Cambodia", "Kambodia"))
    (copy / "extra.json").write_text("{}")
    errors = validate_bundle(copy)
    assert any("checksum" in e and "countries.json" in e for e in errors)
    assert any("extra.json" in e for e in errors)


def test_validate_rejects_fixture_when_production_expected(cli_dist):
    errors = validate_bundle(cli_dist, expect_mode="production")
    assert any("mode" in e for e in errors)


def test_production_floors(cli_dist):
    errors = validate_bundle(cli_dist, floors=Floors(languages=6500, classified=1700, countries=200))
    assert any("languages" in e for e in errors) and any("countries" in e for e in errors)


def test_cli_validate_exit_code(cli_dist, capsys):
    assert main(["validate", "--dist-dir", str(cli_dist.parent), "--expect-mode", "production"]) == 1
    assert "mode" in capsys.readouterr().out
