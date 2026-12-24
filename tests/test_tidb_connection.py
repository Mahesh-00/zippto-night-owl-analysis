"""Mocked unit tests for TiDB Cloud & local MySQL connection, TLS, and data-loading logic."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from app.components import data_loader
from src.database import build_mysql_connect_args, resolve_tls_ca_file, validate_mysql_connection


SAMPLE_PEM = "-----BEGIN CERTIFICATE-----\nMIIFazCCA1OgAwIBAgIRAIIQz7DSQONZRGPgu2OCiwAwDQYJKoZIhvcNAQELBQAw\n-----END CERTIFICATE-----"


def _clear_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in [
        "TIDB_HOST",
        "TIDB_PORT",
        "TIDB_USER",
        "TIDB_PASSWORD",
        "TIDB_DB",
        "TIDB_SSL_CA",
        "TIDB_SSL_CA_PEM",
        "MYSQL_HOST",
        "MYSQL_PORT",
        "MYSQL_USER",
        "MYSQL_PASSWORD",
        "MYSQL_DB",
        "MYSQL_SSL_CA",
        "MYSQL_SSL_CA_PEM",
        "ZIPPTO_CLOUD_DEMO",
    ]:
        monkeypatch.delenv(var, raising=False)


def test_tidb_has_priority_over_local_mysql(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("MYSQL_HOST", "localhost")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    monkeypatch.setenv("MYSQL_USER", "root")
    monkeypatch.setenv("MYSQL_PASSWORD", "local-secret")

    monkeypatch.setenv("TIDB_HOST", "gateway01.ap-southeast-1.prod.aws.tidbcloud.com")
    monkeypatch.setenv("TIDB_PORT", "4000")
    monkeypatch.setenv("TIDB_USER", "2GnEsjaDXuM82oX.root")
    monkeypatch.setenv("TIDB_PASSWORD", "tidb-secret")
    monkeypatch.setenv("TIDB_DB", "zippto_night_owl")
    monkeypatch.setenv("TIDB_SSL_CA_PEM", SAMPLE_PEM)

    with patch.object(data_loader, "_read_secret_section", return_value=None):
        creds = data_loader._get_mysql_creds()

    assert creds is not None
    assert creds["provider"] == "TiDB Cloud"
    assert creds["host"] == "gateway01.ap-southeast-1.prod.aws.tidbcloud.com"
    assert creds["port"] == "4000"
    assert creds["user"] == "2GnEsjaDXuM82oX.root"
    assert creds["require_tls"] is True


def test_tidb_reads_from_st_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)

    fake_tidb_secret = {
        "host": "gateway01.ap-southeast-1.prod.aws.tidbcloud.com",
        "port": 4000,
        "user": "2GnEsjaDXuM82oX.root",
        "password": "secret-from-st-secrets",
        "database": "zippto_night_owl",
        "ssl_ca_pem": SAMPLE_PEM,
    }

    with patch.object(
        data_loader,
        "_read_secret_section",
        side_effect=lambda name: fake_tidb_secret if name == "tidb" else None,
    ):
        creds = data_loader._get_mysql_creds()

    assert creds is not None
    assert creds["provider"] == "TiDB Cloud"
    assert creds["db"] == "zippto_night_owl"
    assert creds["ssl_ca_pem"] == SAMPLE_PEM
    assert creds["require_tls"] is True


def test_local_mysql_preserved_when_tidb_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("MYSQL_HOST", "localhost")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    monkeypatch.setenv("MYSQL_USER", "root")
    monkeypatch.setenv("MYSQL_PASSWORD", "local-secret")

    with patch.object(data_loader, "_read_secret_section", return_value=None):
        creds = data_loader._get_mysql_creds()

    assert creds is not None
    assert creds["provider"] == "MySQL"
    assert creds["host"] == "localhost"
    assert creds["port"] == "3307"
    assert creds["require_tls"] is False


def test_build_mysql_connect_args_enforces_tls() -> None:
    args = build_mysql_connect_args("C:/path/to/isrgrootx1.pem")
    assert args == {
        "ssl_ca": "C:/path/to/isrgrootx1.pem",
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }
    assert build_mysql_connect_args(None) == {}


def test_resolve_tls_ca_file_missing_path_raises() -> None:
    with pytest.raises(FileNotFoundError):
        resolve_tls_ca_file(ssl_ca="nonexistent_ca_file_12345.pem")


def test_load_from_mysql_uses_tls_and_cleans_up_temp_ca() -> None:
    data_loader._load_from_mysql.clear()
    created_ca_paths: list[str] = []

    mock_engine = MagicMock()
    mock_conn = MagicMock()
    mock_conn.execute.side_effect = [
        MagicMock(fetchone=lambda: ("8.0.11-TiDB-v8.5.3-serverless", "zippto_night_owl")),
        MagicMock(
            fetchall=lambda: [
                ("orders",),
                ("stores",),
                ("experiment_assignments",),
                ("cost_rider_by_hour",),
                ("cost_sheet",),
            ]
        ),
    ]
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    def fake_create_engine(_url, **kwargs):
        ca = kwargs.get("connect_args", {}).get("ssl_ca")
        assert ca is not None
        assert Path(ca).is_file()
        assert kwargs["connect_args"]["ssl_verify_cert"] is True
        assert kwargs["connect_args"]["ssl_verify_identity"] is True
        created_ca_paths.append(ca)
        return mock_engine

    fake_tables = {
        "SELECT * FROM orders": pd.DataFrame({"order_id": ["O1"]}),
        "SELECT * FROM stores": pd.DataFrame({"store_id": ["S1"]}),
        "SELECT * FROM experiment_assignments": pd.DataFrame({"customer_id": ["C1"]}),
        "SELECT * FROM cost_rider_by_hour": pd.DataFrame({"hour_ist": [0], "rider_cost_per_order": [58.0]}),
        "SELECT * FROM cost_sheet LIMIT 1": pd.DataFrame(
            {"gross_margin_on_goods": [0.22], "packaging_cost_per_order": [7.0]}
        ),
    }

    with (
        patch.object(data_loader, "create_engine", side_effect=fake_create_engine),
        patch.object(data_loader.pd, "read_sql", side_effect=lambda q, _eng: fake_tables[q]),
    ):
        res = data_loader._load_from_mysql(
            "gateway01.ap-southeast-1.prod.aws.tidbcloud.com",
            "4000",
            "2GnEsjaDXuM82oX.root",
            "zippto_night_owl",
            "super-secret-password",
            _ssl_ca_pem=SAMPLE_PEM,
            provider="TiDB Cloud",
            require_tls=True,
        )

    assert res["active_source"] == "TiDB Cloud (gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/zippto_night_owl) [TLS]"
    assert "order_hour_ist" in res["rider_cost"].columns
    assert len(created_ca_paths) == 1
    assert not Path(created_ca_paths[0]).exists(), "Temporary CA file was not cleaned up"
    mock_engine.dispose.assert_called_once()


def test_tidb_requires_tls_and_cleans_temp_on_failure() -> None:
    data_loader._load_from_mysql.clear()
    with pytest.raises(ValueError, match="TLS CA certificate"):
        data_loader._load_from_mysql(
            "gateway01.ap-southeast-1.prod.aws.tidbcloud.com",
            "4000",
            "2GnEsjaDXuM82oX.root",
            "zippto_night_owl",
            "super-secret-password",
            provider="TiDB Cloud",
            require_tls=True,
        )


def test_load_core_data_no_silent_fallback_when_tidb_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("ZIPPTO_CLOUD_DEMO", "1")
    monkeypatch.setenv("TIDB_HOST", "gateway01.ap-southeast-1.prod.aws.tidbcloud.com")
    monkeypatch.setenv("TIDB_USER", "2GnEsjaDXuM82oX.root")
    monkeypatch.setenv("TIDB_PASSWORD", "super-secret-password")
    monkeypatch.setenv("TIDB_SSL_CA_PEM", SAMPLE_PEM)

    errors: list[str] = []

    class _StopCalled(Exception):
        pass

    with (
        patch.object(data_loader, "_read_secret_section", return_value=None),
        patch.object(data_loader, "_load_from_mysql", side_effect=RuntimeError("network unreachable")),
        patch.object(data_loader, "_load_from_cloud_csv") as mock_csv,
        patch.object(data_loader.st, "error", side_effect=lambda msg: errors.append(msg)),
        patch.object(data_loader.st, "stop", side_effect=_StopCalled),
    ):
        with pytest.raises(_StopCalled):
            data_loader.load_core_data()

    mock_csv.assert_not_called()
    assert len(errors) == 1
    assert "TiDB Cloud" in errors[0]
    assert "super-secret-password" not in errors[0]
    assert "BEGIN CERTIFICATE" not in errors[0]


def test_validate_mysql_connection_missing_tables_raises() -> None:
    mock_engine = MagicMock()
    mock_conn = MagicMock()
    mock_conn.execute.side_effect = [
        MagicMock(fetchone=lambda: ("8.0.11-TiDB-v8.5.3-serverless", "zippto_night_owl")),
        MagicMock(fetchall=lambda: [("orders",)]),
    ]
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    with pytest.raises(RuntimeError, match="missing required tables"):
        validate_mysql_connection(mock_engine, required_tables=("orders", "stores"))
