# payments-api: encrypt/decrypt with its own transit key, get its own mTLS certificate,
# read short-lived database credentials. Nothing else.

path "transit/encrypt/payments" {
  capabilities = ["update"]
}

path "transit/decrypt/payments" {
  capabilities = ["update"]
}

path "transit/rewrap/payments" {
  capabilities = ["update"]
}

path "pki_int/issue/payments-mtls" {
  capabilities = ["update"]
}

path "database/creds/payments-rw" {
  capabilities = ["read"]
}

# Explicitly forbidden even if a broader policy is attached later
path "transit/keys/*" {
  capabilities = ["deny"]
}

path "transit/export/*" {
  capabilities = ["deny"]
}

path "sys/*" {
  capabilities = ["deny"]
}
