# Production server configuration (reference). The CI pipeline uses a dev server instead.

ui            = true
disable_mlock = true
cluster_name  = "bank-vault-qc"

storage "raft" {
  path    = "/vault/data"
  node_id = "vault-0"

  retry_join {
    leader_api_addr = "https://vault-1.vault-internal:8200"
  }
  retry_join {
    leader_api_addr = "https://vault-2.vault-internal:8200"
  }
}

listener "tcp" {
  address            = "0.0.0.0:8200"
  tls_cert_file      = "/vault/tls/tls.crt"
  tls_key_file       = "/vault/tls/tls.key"
  tls_min_version    = "tls12"
  tls_disable_client_certs = false
}

# Auto-unseal with an HSM-backed key in Azure Key Vault (Qatar Central):
# no unseal keys held by people, and Vault cannot start without the bank's HSM key.
seal "azurekeyvault" {
  vault_name = "kv-bank-prod-xxxx"
  key_name   = "vault-unseal"
  # tenant_id / client_id come from the pod's workload identity
}

telemetry {
  prometheus_retention_time = "24h"
  disable_hostname          = true
}

api_addr     = "https://vault.bank.internal:8200"
cluster_addr = "https://vault-0.vault-internal:8201"
