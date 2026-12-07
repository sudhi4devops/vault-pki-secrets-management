# Internal audit: read configuration and certificates, no secrets, no crypto operations.

path "sys/audit" {
  capabilities = ["read", "sudo"]
}

path "sys/policies/acl/*" {
  capabilities = ["read", "list"]
}

path "pki_int/certs" {
  capabilities = ["list"]
}

path "pki_int/cert/*" {
  capabilities = ["read"]
}

path "transit/keys/*" {
  capabilities = ["read"]
}
