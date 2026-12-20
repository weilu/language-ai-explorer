import dataclasses
import json
import shutil

import pandas as pd

import pytest
import responses

from lae_pipeline.cli import main
from lae_pipeline.export import export_bundle
from lae_pipeline.publish_posit import PublishRefused, PublishVerificationError, publish
from lae_pipeline.publish_uc import write_tables
from lae_pipeline.site import assemble_site

SERVER = "https://connect.example.org"
GUID = "00000000-0000-0000-0000-000000000000"
SECRET = "sk-test-secret-123"


class FakeWriter:
    def __init__(self, log, columns):
        self.log, self.columns, self.calls = log, columns, {}

    def format(self, fmt):
        self.calls["format"] = fmt
        return self

    def mode(self, mode):
        self.calls["mode"] = mode
        return self

    def option(self, key, value):
        self.calls.setdefault("options", {})[key] = value
        return self

    def partitionBy(self, *cols):
        self.calls["partition"] = cols
        return self

    def saveAsTable(self, name):
        self.log.append((name, self.calls, self.columns))


class FakeSpark:
    def __init__(self, existing=()):
        self.log, self.sql_log, self.existing = [], [], set(existing)
        self.catalog = type("Catalog", (), {"tableExists": lambda _, name: name in self.existing})()

    def sql(self, statement):
        self.sql_log.append(statement)

    def createDataFrame(self, pdf):
        writer = FakeWriter(self.log, list(pdf.columns))
        return type("DF", (), {"write": writer})()


def test_write_tables_appends_each_release_idempotently(built_release):
    spark = FakeSpark()
    names = write_tables(built_release, "prd_mega", "slangu252", spark=spark)
    assert "prd_mega.slangu252.languages" in names and len(names) == len(spark.log) >= 15
    for name, calls, columns in spark.log:
        assert calls["format"] == "delta" and calls["mode"] == "overwrite", name
        assert "release_id" in columns and calls["partition"] == ("release_id",), name
        assert calls["options"]["replaceWhere"] == "release_id = 'test'", name


@pytest.fixture(scope="module")
def site(fixture_config, built_release, tmp_path_factory):
    out = tmp_path_factory.mktemp("pub")
    web = out / "web"
    web.mkdir()
    (web / "index.html").write_text("<!doctype html>")
    return assemble_site(web, export_bundle(fixture_config, built_release), out / "site")


def production_copy(site, tmp_path):
    copy = tmp_path / "site"
    shutil.copytree(site, copy)
    manifest = json.loads((copy / "data" / "manifest.json").read_text())
    manifest["mode"] = "production"
    (copy / "data" / "manifest.json").write_text(json.dumps(manifest))
    return copy


def test_fixture_sites_are_refused(site):
    with pytest.raises(PublishRefused, match="fixture"):
        publish(site, server=SERVER, content_guid=GUID, api_key=SECRET, dry_run=True)


def test_dry_run_prints_command_without_key(site, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    result = publish(production_copy(site, tmp_path), server=SERVER, content_guid=GUID, api_key=SECRET, dry_run=True)
    assert result.deployed is False
    assert result.command[:3] == ["rsconnect", "deploy", "html"] and GUID in result.command
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err and SECRET not in " ".join(result.command)


@responses.activate
def test_deploy_verifies_live_release(site, tmp_path, monkeypatch):
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    calls = []

    def runner(cmd, env, check):
        calls.append((cmd, env))

    responses.get(f"{SERVER}/content/{GUID}/data/manifest.json", json={"release_id": "older"})
    with pytest.raises(PublishVerificationError, match="older"):
        publish(production_copy(site, tmp_path), server=SERVER, content_guid=GUID, api_key=SECRET,
                dry_run=False, runner=runner)
    assert calls and calls[0][1]["CONNECT_API_KEY"] == SECRET and SECRET not in " ".join(calls[0][0])
    assert responses.calls[0].request.headers["Authorization"] == f"Key {SECRET}"


@responses.activate
def test_deploy_success(site, tmp_path, monkeypatch):
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    responses.get(f"{SERVER}/content/{GUID}/data/manifest.json", json={"release_id": "test"})
    result = publish(production_copy(site, tmp_path), server=SERVER, content_guid=GUID, api_key=SECRET,
                     dry_run=False, runner=lambda cmd, env, check: None)
    assert (result.deployed, result.live_release) == (True, "test")


def test_real_deploy_requires_api_key(site, tmp_path, monkeypatch):
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    with pytest.raises(PublishRefused, match="CONNECT_API_KEY"):
        publish(production_copy(site, tmp_path), server=SERVER, content_guid=GUID, api_key=None, dry_run=False)


def test_empty_tables_clear_their_release_partition(built_release, tmp_path):
    empty = tmp_path / "opus_corpora.parquet"
    pd.DataFrame().to_parquet(empty, index=False)
    release = dataclasses.replace(built_release, tables={**built_release.tables, "opus_corpora": empty})
    spark = FakeSpark(existing={"prd_mega.slangu252.opus_corpora"})
    names = write_tables(release, "prd_mega", "slangu252", spark=spark)
    assert "prd_mega.slangu252.opus_corpora" not in [entry[0] for entry in spark.log]
    assert spark.sql_log == ["DELETE FROM prd_mega.slangu252.opus_corpora WHERE release_id = 'test'"]
    assert "prd_mega.slangu252.opus_corpora" in names


def test_publish_mode_rejects_anything_but_known_values(capsys):
    with pytest.raises(SystemExit):
        main(["publish-posit", "--publish-mode=--site=/tmp/evil", "--server=x", "--content-guid=y"])
    assert "invalid choice" in capsys.readouterr().err
