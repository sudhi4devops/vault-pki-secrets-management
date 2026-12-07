#!/usr/bin/env bash
# Walk-through of the three use cases against a running Vault (VAULT_ADDR / VAULT_TOKEN set).
set -euo pipefail

echo "== 1. Encryption as a service (transit)"
ct=$(vault write -field=ciphertext transit/encrypt/payments plaintext="$(printf 'QA58DOHB00001234567890ABCDEFG' | base64)")
echo "ciphertext: $ct"
vault write -field=plaintext transit/decrypt/payments ciphertext="$ct" | base64 -d; echo
vault write -f transit/keys/payments/rotate >/dev/null
new=$(vault write -field=ciphertext transit/rewrap/payments ciphertext="$ct")
echo "after rotation + rewrap: $new"

echo "== 2. Short-lived mTLS certificate (24h)"
vault write -format=json pki_int/issue/payments-mtls common_name=api.payments.bank.internal ttl=24h \
  | jq -r '.data | "serial: \(.serial_number)\nexpires: \(.expiration | todate)"'

echo "== 3. Dynamic database credentials (1h)"
vault read -format=json database/creds/payments-rw | jq -r '"user: \(.data.username)\nlease: \(.lease_duration)s"'
