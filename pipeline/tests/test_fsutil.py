import pandas as pd
import pytest

from lae_pipeline.fsutil import recover_dir, replace_dir, write_parquet_atomic


def test_replace_dir_restores_previous_on_failure(tmp_path, monkeypatch):
    final, staging = tmp_path / "release", tmp_path / "release.staging"
    final.mkdir()
    (final / "old.txt").write_text("old")
    staging.mkdir()
    (staging / "new.txt").write_text("new")
    real = type(tmp_path).rename

    def failing(self, target):
        if self == staging:
            raise PermissionError("denied")
        return real(self, target)

    monkeypatch.setattr(type(tmp_path), "rename", failing)
    with pytest.raises(PermissionError):
        replace_dir(staging, final)
    monkeypatch.undo()
    assert (final / "old.txt").read_text() == "old"


def test_replace_dir_swaps_and_cleans_up(tmp_path):
    final, staging = tmp_path / "release", tmp_path / "release.staging"
    final.mkdir()
    staging.mkdir()
    (staging / "new.txt").write_text("new")
    replace_dir(staging, final)
    assert (final / "new.txt").exists() and not staging.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["release"]


def test_write_parquet_atomic_keeps_original_on_failure(tmp_path, monkeypatch):
    path = tmp_path / "history.parquet"
    pd.DataFrame({"a": [1]}).to_parquet(path)
    real = pd.DataFrame.to_parquet

    def failing(self, target, *args, **kwargs):
        open(target, "wb").close()
        raise OSError("disk full")

    monkeypatch.setattr(pd.DataFrame, "to_parquet", failing)
    with pytest.raises(OSError):
        write_parquet_atomic(pd.DataFrame({"a": [1, 2]}), path)
    monkeypatch.setattr(pd.DataFrame, "to_parquet", real)
    assert pd.read_parquet(path)["a"].tolist() == [1]


def test_interrupted_promotion_is_recovered_on_next_run(tmp_path):
    final, staging = tmp_path / "release", tmp_path / "release.staging"
    backup = tmp_path / "release.previous"
    backup.mkdir()  # a crash left only the backup behind
    (backup / "history.parquet").write_text("records")
    recover_dir(final)
    assert (final / "history.parquet").read_text() == "records" and not backup.exists()
    staging.mkdir()
    (staging / "new.txt").write_text("new")
    backup.mkdir()  # crash again, this time with the final dir present: the backup is stale
    replace_dir(staging, final)
    assert (final / "new.txt").exists() and not backup.exists()
