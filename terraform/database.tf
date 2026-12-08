# Dynamic database credentials: each application instance gets its own user that expires
# after one hour. Nobody, including the platform team, holds a long-lived DB password.

resource "vault_mount" "database" {
  path = "database"
  type = "database"
}

resource "vault_database_secret_backend_connection" "payments" {
  backend           = vault_mount.database.path
  name              = "payments"
  allowed_roles     = ["payments-rw", "payments-ro"]
  verify_connection = true

  postgresql {
    connection_url = var.db_connection_url
    username       = var.db_admin_username
    password       = var.db_admin_password
  }
}

resource "vault_database_secret_backend_role" "rw" {
  backend = vault_mount.database.path
  name    = "payments-rw"
  db_name = vault_database_secret_backend_connection.payments.name
  creation_statements = [
    "CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}';",
    "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO \"{{name}}\";",
    "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO \"{{name}}\";", # serial / identity columns
  ]
  revocation_statements = [
    "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM \"{{name}}\";",
    "REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM \"{{name}}\";",
    "DROP ROLE IF EXISTS \"{{name}}\";",
  ]
  default_ttl = 3600
  max_ttl     = 14400
}

resource "vault_database_secret_backend_role" "ro" {
  backend = vault_mount.database.path
  name    = "payments-ro"
  db_name = vault_database_secret_backend_connection.payments.name
  creation_statements = [
    "CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}';",
    "GRANT SELECT ON ALL TABLES IN SCHEMA public TO \"{{name}}\";",
  ]
  default_ttl = 3600
  max_ttl     = 14400
}
