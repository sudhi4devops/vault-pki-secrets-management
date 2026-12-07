import base64

from conftest import Vault


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def test_app_can_encrypt_and_decrypt(app: Vault):
    ct = app.ok("POST", "transit/encrypt/payments", json={"plaintext": b64("QA58DOHB00001234567890ABCDEFG")})
    ciphertext = ct["data"]["ciphertext"]
    assert ciphertext.startswith("vault:v")
    pt = app.ok("POST", "transit/decrypt/payments", json={"ciphertext": ciphertext})
    assert base64.b64decode(pt["data"]["plaintext"]).decode() == "QA58DOHB00001234567890ABCDEFG"


def test_app_cannot_read_export_or_manage_keys(app: Vault):
    assert app.call("GET", "transit/keys/payments").status_code == 403
    assert app.call("GET", "transit/export/encryption-key/payments").status_code == 403
    assert app.call("POST", "transit/keys/payments/rotate").status_code == 403
    assert app.call("GET", "sys/mounts").status_code == 403


def test_key_is_not_exportable_or_deletable(root: Vault):
    key = root.ok("GET", "transit/keys/payments")["data"]
    assert key["exportable"] is False
    assert key["deletion_allowed"] is False
    assert key["auto_rotate_period"] == 2592000
    assert root.call("DELETE", "transit/keys/payments").status_code == 400


def test_key_admin_rotates_but_cannot_decrypt(app: Vault, key_admin: Vault):
    ct = app.ok("POST", "transit/encrypt/payments", json={"plaintext": b64("secret")})["data"]["ciphertext"]
    key_admin.ok("POST", "transit/keys/payments/rotate")
    assert key_admin.call("POST", "transit/decrypt/payments", json={"ciphertext": ct}).status_code == 403
    # data encrypted before the rotation still decrypts for the app, and can be re-wrapped
    rewrapped = app.ok("POST", "transit/rewrap/payments", json={"ciphertext": ct})["data"]["ciphertext"]
    assert rewrapped != ct and int(rewrapped.split(":")[1][1:]) > int(ct.split(":")[1][1:])


def test_min_decryption_version_retires_old_key_versions(root: Vault):
    root.ok("POST", "transit/keys/retire-test", json={"type": "aes256-gcm96"})
    old = root.ok("POST", "transit/encrypt/retire-test", json={"plaintext": b64("x")})["data"]["ciphertext"]
    root.ok("POST", "transit/keys/retire-test/rotate")
    root.ok("POST", "transit/keys/retire-test/config", json={"min_decryption_version": 2})
    assert root.call("POST", "transit/decrypt/retire-test", json={"ciphertext": old}).status_code == 400
    root.ok("POST", "transit/keys/retire-test/config", json={"deletion_allowed": True})
    root.ok("DELETE", "transit/keys/retire-test")


def test_hmac_fingerprint_is_stable(root: Vault):
    card = b64("4111111111111111")
    a = root.ok("POST", "transit/hmac/card-fingerprint", json={"input": card})["data"]["hmac"]
    b = root.ok("POST", "transit/hmac/card-fingerprint", json={"input": card})["data"]["hmac"]
    assert a == b and "4111" not in a
