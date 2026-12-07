from datetime import timedelta

from conftest import Vault
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID


def load(pem: str) -> x509.Certificate:
    return x509.load_pem_x509_certificate(pem.encode())


def verify_signed_by(cert: x509.Certificate, issuer: x509.Certificate) -> None:
    issuer.public_key().verify(cert.signature, cert.tbs_certificate_bytes, ec.ECDSA(cert.signature_hash_algorithm))


def test_issues_short_lived_mtls_certificate(app: Vault, root: Vault):
    data = app.ok("POST", "pki_int/issue/payments-mtls",
                  json={"common_name": "api.payments.bank.internal", "ttl": "24h"})["data"]
    leaf, issuing = load(data["certificate"]), load(data["issuing_ca"])
    root_ca = load(root.ok("GET", "pki/cert/ca")["data"]["certificate"])

    lifetime = leaf.not_valid_after_utc - leaf.not_valid_before_utc
    assert lifetime <= timedelta(hours=24, minutes=1)

    eku = leaf.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    assert ExtendedKeyUsageOID.CLIENT_AUTH in eku and ExtendedKeyUsageOID.SERVER_AUTH in eku
    assert isinstance(leaf.public_key(), ec.EllipticCurvePublicKey)

    verify_signed_by(leaf, issuing)        # leaf <- intermediate
    verify_signed_by(issuing, root_ca)     # intermediate <- root


def test_rejects_names_outside_allowed_domain(app: Vault):
    r = app.call("POST", "pki_int/issue/payments-mtls", json={"common_name": "evil.example.com"})
    assert r.status_code == 400


def test_ttl_is_capped(app: Vault):
    data = app.ok("POST", "pki_int/issue/payments-mtls",
                  json={"common_name": "api.payments.bank.internal", "ttl": "720h"})["data"]
    leaf = load(data["certificate"])
    assert leaf.not_valid_after_utc - leaf.not_valid_before_utc <= timedelta(hours=24, minutes=1)


def test_app_cannot_touch_root_ca(app: Vault):
    assert app.call("POST", "pki/root/sign-intermediate", json={"csr": "x"}).status_code == 403
