import hashlib
import json
import shutil

import pytest

from lae_pipeline import validate as validate_module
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


def _copy_bundle(cli_dist, tmp_path):
    copy = tmp_path / "data"
    shutil.copytree(cli_dist, copy)
    return copy


def _edit_manifest(bundle, edit):
    manifest = json.loads((bundle / "manifest.json").read_text())
    edit(manifest)
    (bundle / "manifest.json").write_text(json.dumps(manifest))


def test_validate_detects_tampered_file(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy / "countries.json").write_text((copy / "countries.json").read_text().replace("Cambodia", "Kambodia"))
    (copy / "extra.json").write_text("{}")
    errors = validate_bundle(copy)
    assert any("checksum" in e and "countries.json" in e for e in errors)
    assert any("extra.json" in e for e in errors)


def test_validate_rejects_fixture_when_production_expected(cli_dist):
    errors = validate_bundle(cli_dist, expect_mode="production")
    assert any("mode" in e for e in errors)


def test_production_floors(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, lambda m: m.update(mode="production"))
    assert validate_bundle(cli_dist, floors=Floors()) == []  # floors don't apply to fixture bundles
    errors = validate_bundle(copy, floors=Floors(languages=6500, classified=1700, countries=200))
    assert any("languages" in e for e in errors) and any("countries" in e for e in errors)


def test_cli_validate_exit_code(cli_dist, capsys):
    assert main(["validate", "--dist-dir", str(cli_dist.parent), "--expect-mode", "production"]) == 1
    assert "mode" in capsys.readouterr().out


def _block(source_id):
    def edit(manifest):
        for source in manifest["sources"]:
            if source["source_id"] == source_id:
                source["redistributable"] = False
    return edit


def test_withholding_derived_from_source_licences(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, _block("equate"))  # declares EQUATE restricted but publishes its values
    errors = validate_bundle(copy)
    assert any("equate_ai_resources" in e for e in errors)
    assert any("lang" in e and "equate" in e for e in errors)


def test_blocked_source_without_withholding_path_rejected(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, _block("fineweb2"))
    assert any("fineweb2" in e for e in validate_bundle(copy))


def test_floors_follow_manifest_mode(cli_dist, tmp_path):
    assert main(["validate", "--dist-dir", str(cli_dist.parent), "--expect-mode", "fixture"]) == 0
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, lambda m: m.update(mode="production"))
    assert main(["validate", "--dist-dir", str(copy.parent), "--mode", "fixture"]) == 1


@pytest.mark.parametrize("edit", [
    lambda m: m.update(release_id=None),
    lambda m: m.update(withheld=[]),
    lambda m: m.update(sources={}),
    lambda m: m.update(mode="staging"),
])
def test_manifest_value_types_validated(cli_dist, tmp_path, edit):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, edit)
    assert validate_bundle(copy)


def test_malformed_manifest_reported_not_raised(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy / "manifest.json").write_text("{not json")
    assert any("manifest.json" in e for e in validate_bundle(copy))


@pytest.mark.parametrize("victim", ["regions.json", "lang/cent1989.json"])
def test_missing_required_files_detected(cli_dist, tmp_path, victim):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy / victim).unlink()
    _edit_manifest(copy, lambda m: m["files"].pop(victim))
    assert any(victim in e for e in validate_bundle(copy))


def test_missing_licence_entry_fails_closed(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, lambda m: m.update(sources=[s for s in m["sources"] if s["source_id"] != "equate"]))
    assert any("equate" in e and "licence" in e for e in validate_bundle(copy))


def _rewrite(bundle, rel, text):
    (bundle / rel).write_text(text)
    _edit_manifest(bundle, lambda m: m["files"].update({rel: hashlib.sha256(text.encode()).hexdigest()}))


@pytest.mark.parametrize("rel, text", [
    ("regions.json", "{oops"), ("sources.json", "{}"), ("qa-summary.json", "null"),
    ("countries.json", "[1, 2"), ("languages.json", "null"), ("languages.json", '[{"name": "x"}]'),
    ("lang/cent1989.json", "[]"), ("lang/cent1989.json", "{bad"),
])
def test_checksum_valid_malformed_json_is_an_error(cli_dist, tmp_path, rel, text):
    copy = _copy_bundle(cli_dist, tmp_path)
    _rewrite(copy, rel, text)
    errors = validate_bundle(copy)
    assert errors and any(rel.split("/")[-1] in e or "languages.json" in e for e in errors)


def test_orphan_detail_file_rejected(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    _rewrite(copy, "lang/orph1234.json", '{"equate": {"cc_gb": 1}}')
    assert any("orph1234" in e for e in validate_bundle(copy))


@pytest.mark.parametrize("bad_key", ["abcd1234\n", "abcd١٢٣٤"])
def test_glottocode_pattern_is_strict(cli_dist, tmp_path, bad_key):
    copy = _copy_bundle(cli_dist, tmp_path)
    languages = json.loads((copy / "languages.json").read_text())
    languages[0]["key"] = bad_key
    _rewrite(copy, "languages.json", json.dumps(languages))
    assert any("invalid Glottocode" in e for e in validate_bundle(copy))


@pytest.mark.parametrize("edit", [
    lambda m: m.update(mode=[]),
    lambda m: m["sources"][0].update(source_id=[]),
])
def test_wrongly_typed_manifest_values_reported_not_raised(cli_dist, tmp_path, edit):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, edit)
    assert validate_bundle(copy)


def test_country_floor_counts_distinct_countries(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    countries = json.loads((copy / "countries.json").read_text())
    _rewrite(copy, "countries.json", json.dumps([countries[0]] * 250))
    _edit_manifest(copy, lambda m: m.update(mode="production"))
    assert any("countries" in e for e in validate_bundle(copy, floors=Floors(languages=0, classified=0)))


def test_fixture_mode_survives_separate_export(tmp_path):
    common = ["--release-id", "test", "--snapshot-date", "2026-12-19", "--raw-dir", str(FIXTURES),
              "--manual-dir", str(FIXTURES), "--reference-dir", str(FIXTURES / "reference"),
              "--curated-dir", str(tmp_path / "curated"), "--dist-dir", str(tmp_path / "dist")]
    assert main(["build", "--mode", "fixture", *common]) == 0
    assert main(["export", *common]) == 0
    manifest = json.loads((tmp_path / "dist" / "data" / "manifest.json").read_text())
    assert manifest["mode"] == "fixture"
    assert main(["export", "--mode", "production", *common]) == 1


@pytest.mark.parametrize("source", ["fineweb2", "urielplus"])
def test_every_source_needs_a_licence_entry(cli_dist, tmp_path, source):
    copy = _copy_bundle(cli_dist, tmp_path)
    _edit_manifest(copy, lambda m: m.update(sources=[s for s in m["sources"] if s["source_id"] != source]))
    assert any(source in e and "licence" in e for e in validate_bundle(copy))


def test_undecodable_manifest_reported(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy / "manifest.json").write_bytes(b"\xff\xfe\x00{")
    assert any("manifest.json" in e for e in validate_bundle(copy))


@pytest.mark.parametrize("entry", ["../outside.json", "/etc/hosts", "lang"])
def test_unsafe_or_non_file_inventory_entries_rejected(cli_dist, tmp_path, entry):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy.parent / "outside.json").write_text("{}")
    _edit_manifest(copy, lambda m: m["files"].update({entry: "0" * 64}))
    assert any(entry in e for e in validate_bundle(copy))


def test_symlink_escaping_bundle_rejected(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    outside = copy.parent / "secret.json"
    outside.write_text("{}")
    (copy / "link.json").symlink_to(outside)
    _edit_manifest(copy, lambda m: m["files"].update({"link.json": hashlib.sha256(b"{}").hexdigest()}))
    assert any("link.json" in e for e in validate_bundle(copy))


def test_invalid_keys_never_read_outside_bundle(cli_dist, tmp_path, monkeypatch):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy.parent / "outside.json").write_text('{"secret": 1}')
    languages = json.loads((copy / "languages.json").read_text())
    languages[0]["key"] = "../../outside"
    _rewrite(copy, "languages.json", json.dumps(languages))
    read = []
    real = type(copy).read_text
    monkeypatch.setattr(type(copy), "read_text", lambda self, *a, **k: (read.append(self.resolve()), real(self, *a, **k))[1])
    validate_bundle(copy)
    assert all(p.is_relative_to(copy.resolve()) for p in read)


def test_core_symlink_not_parsed(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    outside = copy.parent / "regions.json"
    outside.write_text((copy / "regions.json").read_text())
    (copy / "regions.json").unlink()
    (copy / "regions.json").symlink_to(outside)
    assert any("regions.json" in e and "outside" in e for e in validate_bundle(copy))


def test_non_standard_json_constants_rejected(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    text = (copy / "languages.json").read_text().replace('"words":null', '"words":NaN', 1)
    assert "NaN" in text
    _rewrite(copy, "languages.json", text)
    assert any("languages.json" in e for e in validate_bundle(copy))


def test_manifest_symlink_outside_bundle_rejected(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    outside = copy.parent / "manifest.json"
    outside.write_text((copy / "manifest.json").read_text())
    (copy / "manifest.json").unlink()
    (copy / "manifest.json").symlink_to(outside)
    assert any("manifest.json" in e and "outside" in e for e in validate_bundle(copy))


def test_detail_key_must_match_filename(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    detail = json.loads((copy / "lang" / "cent1989.json").read_text())
    _rewrite(copy, "lang/cent1989.json", json.dumps(detail | {"key": "stan1293"}))
    assert any("cent1989" in e and "stan1293" in e for e in validate_bundle(copy))


def test_unreadable_inventory_file_reported(cli_dist, tmp_path, monkeypatch):
    copy = _copy_bundle(cli_dist, tmp_path)
    real = validate_module.sha256

    def deny(path):
        if path.name == "regions.json":
            raise PermissionError("denied")
        return real(path)

    monkeypatch.setattr(validate_module, "sha256", deny)
    assert any("regions.json" in e and "unreadable" in e for e in validate_bundle(copy))


def test_core_paths_must_be_regular_files(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy / "NOTICE.md").unlink()
    (copy / "NOTICE.md").mkdir()
    _edit_manifest(copy, lambda m: m["files"].pop("NOTICE.md"))
    assert any("NOTICE.md" in e for e in validate_bundle(copy))


def test_symlink_loop_reported_not_raised(cli_dist, tmp_path):
    copy = _copy_bundle(cli_dist, tmp_path)
    (copy / "loop.json").symlink_to(copy / "loop.json")
    _edit_manifest(copy, lambda m: m["files"].update({"loop.json": "0" * 64}))
    assert any("loop.json" in e for e in validate_bundle(copy))
