#!/usr/bin/env bash
# After bootstrap, rotate the database admin password so that only Vault knows it.
set -euo pipefail
vault write -f database/rotate-root/payments
echo "Root credential for 'payments' rotated; the bootstrap password no longer works."
