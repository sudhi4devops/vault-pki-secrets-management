import os

import pytest
import requests

VAULT_ADDR = os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200")
ROOT_TOKEN = os.environ.get("VAULT_TOKEN", "root")


class Vault:
    def __init__(self, token: str) -> None:
        self.token = token

    def call(self, method: str, path: str, **kwargs) -> requests.Response:
        return requests.request(method, f"{VAULT_ADDR}/v1/{path}", headers={"X-Vault-Token": self.token},
                                timeout=10, **kwargs)

    def ok(self, method: str, path: str, **kwargs) -> dict:
        r = self.call(method, path, **kwargs)
        assert r.status_code in (200, 204), f"{method} {path}: {r.status_code} {r.text}"
        return r.json() if r.content else {}


@pytest.fixture(scope="session")
def root() -> Vault:
    return Vault(ROOT_TOKEN)


def token_with_policy(root: Vault, policy: str) -> Vault:
    data = root.ok("POST", "auth/token/create", json={"policies": [policy], "ttl": "10m", "no_default_policy": True})
    return Vault(data["auth"]["client_token"])


@pytest.fixture(scope="session")
def app(root: Vault) -> Vault:
    """Log in exactly like the application does: AppRole with a single-use secret ID."""
    role_id = root.ok("GET", "auth/approle/role/payments-app/role-id")["data"]["role_id"]
    secret_id = root.ok("POST", "auth/approle/role/payments-app/secret-id")["data"]["secret_id"]
    login = requests.post(f"{VAULT_ADDR}/v1/auth/approle/login",
                          json={"role_id": role_id, "secret_id": secret_id}, timeout=10).json()
    # the secret ID is single use
    again = requests.post(f"{VAULT_ADDR}/v1/auth/approle/login",
                          json={"role_id": role_id, "secret_id": secret_id}, timeout=10)
    assert again.status_code == 400
    return Vault(login["auth"]["client_token"])


@pytest.fixture(scope="session")
def key_admin(root: Vault) -> Vault:
    return token_with_policy(root, "key-admin")
