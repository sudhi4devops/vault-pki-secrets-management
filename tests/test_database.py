import os

import psycopg
import pytest
from conftest import Vault

PG_HOST = os.environ.get("PG_HOST", "127.0.0.1")


def connect(user: str, password: str):
    return psycopg.connect(host=PG_HOST, port=5432, dbname="payments", user=user, password=password,
                           connect_timeout=5)


def test_dynamic_credentials_lifecycle(app: Vault, root: Vault):
    creds = app.ok("GET", "database/creds/payments-rw")
    user, password, lease = creds["data"]["username"], creds["data"]["password"], creds["lease_id"]
    assert creds["lease_duration"] == 3600
    assert user.startswith("v-")  # generated, unique per request

    with connect(user, password) as conn:
        conn.execute("INSERT INTO payments (reference) VALUES ('vault-test')")
        assert conn.execute("SELECT count(*) FROM payments").fetchone()[0] >= 1

    # Revoking the lease drops the database user immediately
    root.ok("PUT", "sys/leases/revoke", json={"lease_id": lease})
    with pytest.raises(psycopg.OperationalError):
        connect(user, password)


def test_each_request_gets_a_different_user(app: Vault):
    a = app.ok("GET", "database/creds/payments-rw")["data"]["username"]
    b = app.ok("GET", "database/creds/payments-rw")["data"]["username"]
    assert a != b


def test_app_cannot_use_readonly_role_it_was_not_granted(app: Vault):
    assert app.call("GET", "database/creds/payments-ro").status_code == 403


def test_audit_device_enabled(root: Vault):
    audits = root.ok("GET", "sys/audit")
    devices = audits.get("data", audits)
    assert any(v.get("type") == "file" for k, v in devices.items() if isinstance(v, dict))
