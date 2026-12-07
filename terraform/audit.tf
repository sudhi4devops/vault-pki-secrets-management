# Every request and response is logged (secret values HMAC'd, not stored in clear).
resource "vault_audit" "file" {
  type = "file"

  options = {
    file_path = "/vault/logs/audit.log"
    log_raw   = "false"
  }
}
