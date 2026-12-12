# Vault: Encryption as a Service, Internal PKI and Dynamic Secrets for Banking

![ci](https://github.com/sudhi4devops/vault-pki-secrets-management/actions/workflows/ci.yml/badge.svg)
![Vault](https://img.shields.io/badge/HashiCorp%20Vault-as%20code-FFEC6E?logo=vault&logoColor=black)
![Terraform](https://img.shields.io/badge/Terraform-vault%20provider-7B42BC?logo=terraform)

HashiCorp Vault configured **entirely as code** (Terraform) for the three secrets problems every bank has:

1. **Encryption as a service**: applications encrypt customer data through Vault's transit engine. Keys never
   leave Vault, rotate every 30 days, and can't be exported or deleted.
2. **Internal PKI for mutual TLS**: a two-tier CA issues **24-hour** service certificates, renewed
   automatically by cert-manager, so a leaked certificate expires within a day.
3. **Dynamic database credentials**: every app instance gets its own PostgreSQL user that **expires after
   an hour**. Nobody holds a standing database password.

CI applies the configuration to a **real Vault and PostgreSQL** and runs integration tests that prove each
control, including the ones that must *fail*.

## Architecture

```mermaid
flowchart LR
  subgraph AKS
    APP[payments-api pod] -->|SA token| KA[Vault k8s auth]
    CM[cert-manager] -->|sign 24h cert| PKI
    ESO[External Secrets] -->|refresh before expiry| DB
  end
  KA --> POL{{payments-app policy}}
  POL --> TR[transit/payments<br/>AES-256-GCM, auto-rotate 30d<br/>non-exportable]
  POL --> PKI[pki_int: issuing CA<br/>EC P-256, 24h leaf certs]
  POL --> DB[database/creds/payments-rw<br/>1h PostgreSQL users]
  ROOT[pki: root CA<br/>EC P-384, signs intermediate only] --> PKI
  DB --> PG[(PostgreSQL)]
  V[(Vault cluster · Raft)] -.auto-unseal.-> HSM[(Azure Key Vault HSM key)]
  V --> AUD[audit device → SIEM]
```

## Separation of duties

| Role (policy) | Can | Cannot |
|---|---|---|
| `payments-app` | encrypt/decrypt/rewrap with **its** key, get its mTLS cert, get 1h DB creds | read or export keys, rotate keys, touch the root CA, read-only DB role, any `sys/` path |
| `key-admin` | rotate keys, set minimum decryption version | **decrypt customer data**, export keys |
| `readonly-auditor` | read policies, audit config, issued certificates | any crypto operation or secret |

Key custodians can't read data, and data users can't manage keys. Auditors and PCI QSAs look for this split.

## What the integration tests prove

| Test | Shows |
|---|---|
| AppRole login with a **single-use** secret ID; the second login fails | Bootstrap secrets can't be replayed |
| Encrypt/decrypt round trip; the app gets **403** on reading, exporting or rotating keys | Least privilege |
| Root can't delete the payments key | `deletion_allowed = false` |
| Key admin rotates the key but gets **403** on decrypt; old ciphertext re-wraps to the new version | Separation of duties, zero-downtime rotation |
| `min_decryption_version` makes old ciphertext undecryptable | Retiring compromised key versions |
| Leaf certificate lifetime ≤ 24h, client+server EKU, chain verifies leaf → intermediate → root | PKI is correct and short-lived |
| A certificate for `evil.example.com` is refused; a 720h request is capped | Name constraints, TTL caps |
| Leaf certificates carry CRL and issuing-CA URLs; a revoked serial appears in the CA-signed CRL, a healthy one doesn't; the app gets **403** on revoke | Immediate revocation of a compromised certificate |
| Dynamic DB user can write; after **lease revocation** the login fails immediately | Instant credential revocation |
| A Terraform re-plan shows **no drift** | Configuration fully codified |

## Runbook: revoking a compromised certificate

Short TTLs mean most certificates simply expire, but a leaked key can't wait up to 24 hours. Every leaf
certificate names its CRL (`https://vault.bank.internal:8200/v1/pki_int/crl`, set by `var.vault_public_url`),
and Vault rebuilds the CRL as soon as a certificate is revoked.

1. **Find the serial.** From the certificate: `openssl x509 -in cert.pem -noout -serial`, or list what the
   CA issued: `vault list pki_int/certs` (the `readonly-auditor` policy can read these).
2. **Revoke** with a security-operations token (applications can't revoke; their policy has no
   `pki_int/revoke`):
   `vault write pki_int/revoke serial_number=<aa:bb:...>`
3. **Confirm it is in the CRL:**
   `curl -s $VAULT_ADDR/v1/pki_int/crl/pem | openssl crl -noout -text | grep -i <serial without colons>`
4. **Replace the workload's certificate.** `cmctl renew <certificate>` makes cert-manager issue a new
   certificate (with a new key, `rotationPolicy: Always`); then roll the pods so they load it.
5. **Make sure peers check the CRL.** mTLS clients and proxies must load the CRL from the distribution point
   (and refresh it within its validity period); revocation only protects services that check it.
6. Record the incident, serial and revocation time; run `vault write pki_int/tidy tidy_revoked_certs=true`
   later to drop expired entries.

## Production notes

- **Auto-unseal with an HSM-backed key in Azure Key Vault** (`config/vault-prod.hcl`): no unseal keys held by
  people, Raft storage with 3 nodes, TLS 1.2+ listener.
- After bootstrap, `scripts/rotate-db-root.sh` rotates the DB admin password so **only Vault knows it**.
- Kubernetes integration: `k8s/external-secrets.yaml` (DB creds) and `k8s/cert-manager-issuer.yaml`
  (24h mTLS certs, renewed 8h before expiry, key rotated on renewal).
- Used by [payments-api-encryption](https://github.com/sudhi4devops/payments-api-encryption) for transit
  encryption and mTLS certificates.

## Run locally

```bash
docker network create bank
docker run -d --name vault --network bank --cap-add IPC_LOCK -p 8200:8200 -e VAULT_DEV_ROOT_TOKEN_ID=root hashicorp/vault:1.18
docker run -d --name postgres --network bank -p 5432:5432 -e POSTGRES_USER=vault_admin -e POSTGRES_PASSWORD=bootstrap-only \
  -e POSTGRES_DB=payments postgres:16
PGPASSWORD=bootstrap-only psql -h 127.0.0.1 -U vault_admin -d payments -c "CREATE TABLE payments (id serial PRIMARY KEY, reference text NOT NULL);"
export VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=root TF_VAR_db_admin_password=bootstrap-only
(cd terraform && terraform init && terraform apply)
./scripts/demo.sh
pip install -r requirements-test.txt && pytest -v tests
```

## License

MIT
