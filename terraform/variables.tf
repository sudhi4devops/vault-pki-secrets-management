variable "pki_domain" {
  description = "Domain the internal CA issues service certificates for"
  type        = string
  default     = "payments.bank.internal"
}

variable "vault_public_url" {
  description = "Address clients use to reach Vault; embedded in certificates as the CRL and issuing-CA URLs"
  type        = string
  default     = "https://vault.bank.internal:8200"
}

variable "db_connection_url" {
  description = "PostgreSQL connection template for the database secrets engine"
  type        = string
  default     = "postgresql://{{username}}:{{password}}@postgres:5432/payments?sslmode=disable"
}

variable "db_admin_username" {
  description = "Bootstrap DB user Vault uses to create short-lived users (rotated by Vault after setup)"
  type        = string
  default     = "vault_admin"
}

variable "db_admin_password" {
  description = "Bootstrap DB password; run scripts/rotate-db-root.sh afterwards so only Vault knows it"
  type        = string
  sensitive   = true
}
