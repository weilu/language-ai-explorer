import dataclasses
import io
import json
import shutil
import tarfile

import pandas as pd

import pytest
import requests
import responses

from lae_pipeline.cli import main
from lae_pipeline.export import export_bundle
from lae_pipeline.publish_posit import PublishRefused, PublishVerificationError, _bundle, publish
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
    manifest = json.loads((copy / "data" / "release.json").read_text())
    manifest["mode"] = "production"
    (copy / "data" / "release.json").write_text(json.dumps(manifest))
    return copy


def test_fixture_sites_are_refused(site):
    with pytest.raises(PublishRefused, match="fixture"):
        publish(site, server=SERVER, content_guid=GUID, api_key=SECRET, dry_run=True)


API = f"{SERVER}/__api__/v1"
LIVE = f"{SERVER}/content/{GUID}/data/release.json"
LOOKUP_FAILURE = {"code": 141, "error": "Task lookup failures can indicate that a load balancer is not using sticky sessions"}


def deploy(site, tmp_path, monkeypatch, **kwargs):
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    return publish(production_copy(site, tmp_path), server=SERVER, content_guid=GUID, api_key=SECRET,
                   dry_run=False, sleep=lambda _: None, **kwargs)


def uploaded_files(request):
    with tarfile.open(fileobj=io.BytesIO(request.body), mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


def test_dry_run_describes_the_upload_without_the_key(site, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    result = publish(production_copy(site, tmp_path), server=SERVER, content_guid=GUID, api_key=SECRET, dry_run=True)
    assert result.deployed is False
    out = capsys.readouterr()
    assert GUID in out.out and SECRET not in out.out + out.err


@responses.activate
def test_deploy_uploads_a_static_bundle_activates_it_and_checks_the_live_release(site, tmp_path, monkeypatch):
    responses.post(f"{API}/content/{GUID}/bundles", json={"id": "7"})
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json={"finished": True, "code": 0, "error": ""})
    responses.get(LIVE, json={"release_id": "test"})
    result = deploy(site, tmp_path, monkeypatch)
    assert (result.deployed, result.bundle_id, result.live_release) == (True, "7", "test")
    files = uploaded_files(responses.calls[0].request)
    manifest = json.loads(files["manifest.json"])
    assert manifest["metadata"]["appmode"] == "static" and manifest["metadata"]["primary_html"] == "index.html"
    assert "data/release.json" in files and "index.html" in files and "data/release.json" in manifest["files"]
    assert json.loads(responses.calls[1].request.body) == {"bundle_id": "7"}
    assert all(c.request.headers["Authorization"] == f"Key {SECRET}" for c in responses.calls)


@responses.activate
def test_task_lookup_failures_fall_back_to_the_active_bundle(site, tmp_path, monkeypatch):
    # Behind a load balancer without sticky sessions, most task lookups miss the node running the task.
    responses.post(f"{API}/content/{GUID}/bundles", json={"id": "7"})
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json=LOOKUP_FAILURE, status=404)
    responses.get(f"{API}/content/{GUID}", json={"bundle_id": "6"})
    responses.get(f"{API}/content/{GUID}", json={"bundle_id": "7"})
    responses.get(LIVE, json={"release_id": "test"})
    assert deploy(site, tmp_path, monkeypatch).bundle_id == "7"


@responses.activate
def test_a_lost_upload_response_recovers_the_bundle_by_size(site, tmp_path, monkeypatch):
    # The bundle reaches Connect but its response is lost on the way back (seen on datanalytics-int).
    copy = production_copy(site, tmp_path)
    size = len(_bundle(copy)[0])
    responses.post(f"{API}/content/{GUID}/bundles", body=requests.exceptions.ReadTimeout("lost"))
    # The first lookup hits the same network drop; a retry gets through.
    responses.get(f"{API}/content/{GUID}/bundles", body=requests.exceptions.ConnectionError("dns"))
    responses.get(f"{API}/content/{GUID}/bundles", json=[
        {"id": "9", "size": size + 1, "created_time": "2999-01-01T00:00:00Z"},
        {"id": "8", "size": size, "created_time": "2999-01-01T00:00:00Z"},
        {"id": "5", "size": size, "created_time": "2000-01-01T00:00:00Z"},
    ])
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json={"finished": True, "code": 0, "error": ""})
    responses.get(LIVE, json={"release_id": "test"})
    monkeypatch.setattr("lae_pipeline.publish_posit.validate_bundle", lambda *a, **k: [])
    result = publish(copy, server=SERVER, content_guid=GUID, api_key=SECRET, dry_run=False, sleep=lambda _: None)
    assert result.bundle_id == "8"


@responses.activate
def test_a_lost_upload_without_a_matching_bundle_fails(site, tmp_path, monkeypatch):
    responses.post(f"{API}/content/{GUID}/bundles", body=requests.exceptions.ReadTimeout("lost"))
    responses.get(f"{API}/content/{GUID}/bundles", json=[])
    with pytest.raises(PublishVerificationError, match="upload"):
        deploy(site, tmp_path, monkeypatch)


@responses.activate
def test_failed_activation_is_reported(site, tmp_path, monkeypatch):
    responses.post(f"{API}/content/{GUID}/bundles", json={"id": "7"})
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json={"finished": True, "code": 1, "error": "bundle rejected"})
    with pytest.raises(PublishVerificationError, match="bundle rejected"):
        deploy(site, tmp_path, monkeypatch)


@responses.activate
def test_activation_that_never_finishes_times_out(site, tmp_path, monkeypatch):
    responses.post(f"{API}/content/{GUID}/bundles", json={"id": "7"})
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json={"finished": False, "code": 0, "error": ""})
    responses.get(f"{API}/content/{GUID}", json={"bundle_id": "6"})
    with pytest.raises(PublishVerificationError, match="did not finish"):
        deploy(site, tmp_path, monkeypatch, task_timeout_s=0)


@responses.activate
def test_live_check_waits_for_the_new_bundle_to_reach_every_server(site, tmp_path, monkeypatch):
    # Seen from Databricks: the first fetch after activation hit a server without the new bundle.
    responses.post(f"{API}/content/{GUID}/bundles", json={"id": "7"})
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json={"finished": True, "code": 0, "error": ""})
    responses.get(LIVE, status=404)
    responses.get(LIVE, json={"release_id": "older"})
    responses.get(LIVE, json={"release_id": "test"})
    assert deploy(site, tmp_path, monkeypatch).live_release == "test"


@responses.activate
def test_deploy_verifies_live_release(site, tmp_path, monkeypatch):
    responses.post(f"{API}/content/{GUID}/bundles", json={"id": "7"})
    responses.post(f"{API}/content/{GUID}/deploy", json={"task_id": "t1"})
    responses.get(f"{API}/tasks/t1", json={"finished": True, "code": 0, "error": ""})
    responses.get(LIVE, json={"release_id": "older"})
    with pytest.raises(PublishVerificationError, match="older"):
        deploy(site, tmp_path, monkeypatch)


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
