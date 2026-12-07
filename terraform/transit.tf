# Encryption as a service: applications send plaintext, get ciphertext back.
# Keys never leave Vault (exportable = false) and cannot be deleted by accident.

resource "vault_mount" "transit" {
  path        = "transit"
  type        = "transit"
  description = "Encryption as a service for application data"
}

resource "vault_transit_secret_backend_key" "payments" {
  backend                = vault_mount.transit.path
  name                   = "payments"
  type                   = "aes256-gcm96"
  deletion_allowed       = false
  exportable             = false
  allow_plaintext_backup = false
  auto_rotate_period     = 2592000 # 30 days
}

resource "vault_transit_secret_backend_key" "card_fingerprint" {
  backend          = vault_mount.transit.path
  name             = "card-fingerprint"
  type             = "hmac"
  key_size         = 32
  deletion_allowed = false
  exportable       = false
}
