from datetime import timedelta

import requests
from conftest import VAULT_ADDR, Vault
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import AuthorityInformationAccessOID, ExtendedKeyUsageOID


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


def serial_of(data: dict) -> int:
    return int(data["serial_number"].replace(":", ""), 16)


def fetch_crl(issuing: x509.Certificate) -> x509.CertificateRevocationList:
    # The CRL endpoint is unauthenticated, as relying parties fetch it without a Vault token
    r = requests.get(f"{VAULT_ADDR}/v1/pki_int/crl", timeout=10)
    assert r.status_code == 200, r.text
    crl = x509.load_der_x509_crl(r.content)
    assert crl.is_signature_valid(issuing.public_key())  # signed by the issuing CA, not forged
    return crl


def test_certificate_points_to_crl_and_issuer(app: Vault):
    data = app.ok("POST", "pki_int/issue/payments-mtls", json={"common_name": "api.payments.bank.internal"})["data"]
    leaf = load(data["certificate"])

    cdp = leaf.extensions.get_extension_for_class(x509.CRLDistributionPoints).value
    crl_urls = [n.value for dp in cdp for n in dp.full_name]
    assert any(u.endswith("/v1/pki_int/crl") for u in crl_urls), crl_urls

    aia = leaf.extensions.get_extension_for_class(x509.AuthorityInformationAccess).value
    ca_urls = [d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS]
    assert any(u.endswith("/v1/pki_int/ca") for u in ca_urls), ca_urls


def test_revoked_certificate_is_listed_in_crl(app: Vault, root: Vault):
    revoked = app.ok("POST", "pki_int/issue/payments-mtls",
                     json={"common_name": "compromised.payments.bank.internal"})["data"]
    still_valid = app.ok("POST", "pki_int/issue/payments-mtls",
                         json={"common_name": "healthy.payments.bank.internal"})["data"]
    issuing = load(revoked["issuing_ca"])

    # the workload that holds the certificate can't revoke certificates itself
    assert app.call("POST", "pki_int/revoke", json={"serial_number": revoked["serial_number"]}).status_code == 403

    out = root.ok("POST", "pki_int/revoke", json={"serial_number": revoked["serial_number"]})["data"]
    assert out["revocation_time"] > 0

    crl = fetch_crl(issuing)
    entry = crl.get_revoked_certificate_by_serial_number(serial_of(revoked))
    assert entry is not None, "revoked serial missing from CRL"
    assert crl.get_revoked_certificate_by_serial_number(serial_of(still_valid)) is None
