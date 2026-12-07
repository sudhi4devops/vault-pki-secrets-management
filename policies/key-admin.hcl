# Security team: manage key lifecycle (rotate, set minimum decryption version) but cannot
# decrypt customer data: separation of duties between key custodians and data users.

path "transit/keys/*" {
  capabilities = ["read", "update"]
}

path "transit/keys/+/rotate" {
  capabilities = ["update"]
}

path "transit/keys/+/config" {
  capabilities = ["update"]
}

path "transit/decrypt/*" {
  capabilities = ["deny"]
}

path "transit/export/*" {
  capabilities = ["deny"]
}
