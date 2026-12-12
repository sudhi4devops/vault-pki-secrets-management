# Two-tier internal PKI for service-to-service mutual TLS.
# Root CA: long-lived, used only to sign the intermediate (in production the root is offline/HSM).
# Intermediate CA: issues short-lived (24h) leaf certificates, so revocation is rarely needed.

resource "vault_mount" "pki_root" {
  path                      = "pki"
  type                      = "pki"
  description               = "Root CA"
  default_lease_ttl_seconds = 86400
  max_lease_ttl_seconds     = 315360000 # 10 years
}

resource "vault_pki_secret_backend_root_cert" "root" {
  backend      = vault_mount.pki_root.path
  type         = "internal" # private key never leaves Vault
  common_name  = "Bank Internal Root CA"
  ttl          = "87600h"
  key_type     = "ec"
  key_bits     = 384
  ou           = "Platform Security"
  organization = "Example Bank"
  country      = "QA"
}

resource "vault_mount" "pki_int" {
  path                      = "pki_int"
  type                      = "pki"
  description               = "Issuing CA for service mTLS"
  default_lease_ttl_seconds = 86400
  max_lease_ttl_seconds     = 157680000 # 5 years
}

resource "vault_pki_secret_backend_intermediate_cert_request" "int" {
  backend     = vault_mount.pki_int.path
  type        = "internal"
  common_name = "Bank Payments Issuing CA"
  key_type    = "ec"
  key_bits    = 256
}

resource "vault_pki_secret_backend_root_sign_intermediate" "int" {
  backend     = vault_mount.pki_root.path
  csr         = vault_pki_secret_backend_intermediate_cert_request.int.csr
  common_name = "Bank Payments Issuing CA"
  ttl         = "43800h"
  format      = "pem_bundle"
}

resource "vault_pki_secret_backend_intermediate_set_signed" "int" {
  backend     = vault_mount.pki_int.path
  certificate = vault_pki_secret_backend_root_sign_intermediate.int.certificate_bundle
}

# Revocation: every leaf certificate names where to fetch the issuing CA and the CRL, so a compromised
# certificate can be rejected before its 24h expiry. Vault rebuilds the CRL on every revocation.
resource "vault_pki_secret_backend_config_urls" "int" {
  backend                 = vault_mount.pki_int.path
  issuing_certificates    = ["${var.vault_public_url}/v1/${vault_mount.pki_int.path}/ca"]
  crl_distribution_points = ["${var.vault_public_url}/v1/${vault_mount.pki_int.path}/crl"]
}

resource "vault_pki_secret_backend_role" "payments_mtls" {
  backend            = vault_mount.pki_int.path
  name               = "payments-mtls"
  allowed_domains    = [var.pki_domain, "localhost"]
  allow_subdomains   = true
  allow_bare_domains = true
  allow_ip_sans      = true
  key_type           = "ec"
  key_bits           = 256
  max_ttl            = "86400" # 24h leaf certificates
  ttl                = "86400"
  server_flag        = true
  client_flag        = true
  require_cn         = true
  no_store           = false

  # certificates issued before the URLs exist would carry no CRL distribution point
  depends_on = [
    vault_pki_secret_backend_intermediate_set_signed.int,
    vault_pki_secret_backend_config_urls.int,
  ]
}
