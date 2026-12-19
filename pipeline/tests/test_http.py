import hashlib

import pytest
import requests
import responses

from lae_pipeline.http import FetchError, download

URL = "https://example.org/data.csv"


@pytest.fixture
def session():
    return requests.Session()


@responses.activate
def test_download_writes_file_and_sha256(tmp_path, session):
    responses.get(URL, body=b"abc")
    meta = download(session, URL, tmp_path / "data.csv", "src")
    assert (tmp_path / "data.csv").read_bytes() == b"abc"
    assert meta.sha256 == hashlib.sha256(b"abc").hexdigest()
    assert meta.http_status == 200
    assert meta.source_id == "src"


@responses.activate
def test_download_retries_then_succeeds(tmp_path, session):
    responses.get(URL, status=500)
    responses.get(URL, status=500)
    responses.get(URL, body=b"ok")
    download(session, URL, tmp_path / "data.csv", "src", backoff_s=0)
    assert len(responses.calls) == 3


@responses.activate
def test_download_raises_on_404(tmp_path, session):
    responses.get(URL, status=404)
    with pytest.raises(FetchError):
        download(session, URL, tmp_path / "data.csv", "src", backoff_s=0)
    assert not (tmp_path / "data.csv").exists()


@responses.activate
def test_download_is_idempotent(tmp_path, session):
    responses.get(URL, body=b"abc")
    first = download(session, URL, tmp_path / "data.csv", "src")
    second = download(session, URL, tmp_path / "data.csv", "src")
    assert len(responses.calls) == 1
    assert first == second


@responses.activate
def test_download_rejects_partial_content(tmp_path, session):
    responses.get(URL, body=b"ab", status=206)
    with pytest.raises(FetchError):
        download(session, URL, tmp_path / "data.csv", "src", backoff_s=0, max_retries=1)
    assert not (tmp_path / "data.csv").exists()


@responses.activate
def test_download_rejects_body_shorter_than_content_length(tmp_path, session):
    responses.get(URL, body=b"abc", headers={"Content-Length": "10"}, auto_calculate_content_length=False)
    with pytest.raises(FetchError):
        download(session, URL, tmp_path / "data.csv", "src", backoff_s=0, max_retries=2)
    assert len(responses.calls) == 2
    assert not (tmp_path / "data.csv").exists()


@responses.activate
def test_manifest_written_atomically(tmp_path, session, monkeypatch):
    responses.get(URL, body=b"abc")
    download(session, URL, tmp_path / "data.csv", "src")
    original = (tmp_path / "_fetch.json").read_text()
    other = "https://example.org/other.csv"
    responses.get(other, body=b"xyz")

    def fail_midway(self, data, *args, **kwargs):
        # Mirrors a crash mid-write: the file is truncated before any data lands.
        self.open("w").close()
        raise OSError("disk full")

    monkeypatch.setattr("pathlib.Path.write_text", fail_midway)
    with pytest.raises(OSError):
        download(session, other, tmp_path / "other.csv", "src")
    monkeypatch.undo()
    assert (tmp_path / "_fetch.json").read_text() == original


@responses.activate
def test_cache_not_reused_for_different_url(tmp_path, session):
    other = "https://example.org/v2/data.csv"
    responses.get(URL, body=b"old")
    responses.get(other, body=b"new")
    download(session, URL, tmp_path / "data.csv", "src")
    meta = download(session, other, tmp_path / "data.csv", "src")
    assert (tmp_path / "data.csv").read_bytes() == b"new"
    assert meta.url == other
    assert len(responses.calls) == 2
