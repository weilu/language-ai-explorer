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
