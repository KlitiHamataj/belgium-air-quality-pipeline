"""Tests for how the MCP server downloads and caches the warehouse."""

import os

import httpx
import pytest

from src.mcp_server import warehouse


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """Use a temporary cache and a fake local warehouse."""
    path = tmp_path / "cache" / "air_quality.duckdb"
    monkeypatch.setattr(warehouse, "CACHE_PATH", path)
    monkeypatch.setattr(warehouse, "DB_PATH", tmp_path / "local.duckdb")
    return path


def fill_cache(path, age_seconds):
    path.parent.mkdir(parents=True)
    path.write_text("good copy")
    modified = path.stat().st_mtime - age_seconds
    os.utime(path, (modified, modified))


def fail_to_download(*args, **kwargs):
    raise httpx.ConnectError("no internet")


def test_fresh_cache_is_not_downloaded_again(cache, monkeypatch):
    fill_cache(cache, age_seconds=60)

    def unexpected_download():
        pytest.fail("should not download")

    monkeypatch.setattr(warehouse, "_download_warehouse", unexpected_download)

    assert warehouse.get_warehouse_path() == cache


def test_old_cache_is_refreshed(cache, monkeypatch):
    fill_cache(cache, age_seconds=7200)
    monkeypatch.setattr(warehouse, "_download_warehouse", lambda: cache.write_text("new copy"))

    assert warehouse.get_warehouse_path() == cache
    assert cache.read_text() == "new copy"


def test_failed_download_keeps_the_old_copy(cache, monkeypatch):
    fill_cache(cache, age_seconds=7200)
    monkeypatch.setattr(warehouse.httpx, "stream", fail_to_download)

    assert warehouse.get_warehouse_path() == cache
    assert cache.read_text() == "good copy"
    assert list(cache.parent.iterdir()) == [cache]


def test_failed_download_without_cache_uses_the_local_warehouse(cache, monkeypatch):
    monkeypatch.setattr(warehouse.httpx, "stream", fail_to_download)

    assert warehouse.get_warehouse_path() == warehouse.DB_PATH
