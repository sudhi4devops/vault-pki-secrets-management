resource "vault_policy" "this" {
  for_each = fileset("${path.module}/../policies", "*.hcl")

  name   = trimsuffix(each.value, ".hcl")
  policy = file("${path.module}/../policies/${each.value}")
}

# Kubernetes workloads authenticate with their service-account token (no static secrets)
resource "vault_auth_backend" "kubernetes" {
  type = "kubernetes"
  path = "kubernetes"
}

# AppRole for the CI pipeline and the integration tests
resource "vault_auth_backend" "approle" {
  type = "approle"
}

resource "vault_approle_auth_backend_role" "payments_app" {
  backend            = vault_auth_backend.approle.path
  role_name          = "payments-app"
  token_policies     = ["payments-app"]
  token_ttl          = 900
  token_max_ttl      = 3600
  secret_id_ttl      = 3600
  secret_id_num_uses = 1
  token_bound_cidrs  = []
}
