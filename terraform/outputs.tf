output "root_ca_pem" {
  description = "Distribute to clients that must trust service certificates"
  value       = vault_pki_secret_backend_root_cert.root.certificate
}

output "approle_role_id" {
  description = "Role ID for the payments-app AppRole"
  value       = vault_approle_auth_backend_role.payments_app.role_id
}

output "pki_int_crl_url" {
  description = "CRL distribution point embedded in service certificates"
  value       = one(vault_pki_secret_backend_config_urls.int.crl_distribution_points)
}
