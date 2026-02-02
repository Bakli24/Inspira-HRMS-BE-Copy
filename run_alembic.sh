#!/bin/bash
# Helper script to run Alembic commands with Vault secrets loaded
# Usage: ./run_alembic.sh <alembic-command>
# Example: ./run_alembic.sh "upgrade head"

set -e

ALEMBIC_CMD="${1:-upgrade head}"

echo "Running Alembic with Vault secrets: uv run alembic ${ALEMBIC_CMD}"
echo ""

docker exec oneinspira-backend-prod bash -c '
export VAULT_ADDR=https://vault-server:8200/
export VAULT_SKIP_VERIFY=true
export PATH=/app/bin:$PATH

# Load secrets from Vault
SECRETS_JSON=$(vault kv get -format=json secret/oneinspira/backend-UAT 2>/dev/null)
echo "$SECRETS_JSON" | jq -r ".data.data | to_entries[] | \"export \\(.key)=\\\"\\(.value)\\\"\"" > /tmp/vault_env.sh
source /tmp/vault_env.sh

# Run Alembic command
uv run alembic '"${ALEMBIC_CMD}"'
'
