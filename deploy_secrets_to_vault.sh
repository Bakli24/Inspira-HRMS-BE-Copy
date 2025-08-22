#!/bin/bash

# Deploy Secrets to Vault Script
# This script parses a .env file and uploads all variables to HashiCorp Vault

set -e  # Exit on any error

echo "=== Deploy Secrets to Vault ==="
echo

# Function to display usage
usage() {
    echo "Usage: $0 [OPTIONS]"
    echo "Options:"
    echo "  -f, --file <path>     Path to .env file (optional, will prompt if not provided)"
    echo "  -t, --token <token>   Vault token (optional, will prompt if not provided)"
    echo "  -u, --url <url>       Vault URL (optional, will prompt if not provided)"
    echo "  -p, --path <path>     Vault secrets path (optional, will prompt if not provided)"
    echo "  -h, --help           Show this help message"
    echo
    echo "Example:"
    echo "  $0 -f .env.example -t my-token -u http://vault:8200 -p UAT-backend"
    echo "  $0  # Interactive mode"
}

# Parse command line arguments
ENV_FILE=""
VAULT_TOKEN=""
VAULT_URL=""
VAULT_PATH=""

while [[ $# -gt 0 ]]; do
    case $1 in
        -f|--file)
            ENV_FILE="$2"
            shift 2
            ;;
        -t|--token)
            VAULT_TOKEN="$2"
            shift 2
            ;;
        -u|--url)
            VAULT_URL="$2"
            shift 2
            ;;
        -p|--path)
            VAULT_PATH="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            usage
            exit 1
            ;;
    esac
done

# Function to prompt for input if not provided
prompt_if_empty() {
    local var_name=$1
    local prompt_message=$2
    local current_value=${!var_name}
    
    if [[ -z "$current_value" ]]; then
        read -p "$prompt_message: " input_value
        eval "$var_name=\"$input_value\""
    fi
}

# Prompt for missing values
prompt_if_empty "ENV_FILE" "Enter path to .env file"
prompt_if_empty "VAULT_TOKEN" "Enter Vault token"
prompt_if_empty "VAULT_URL" "Enter Vault URL (e.g., http://172.16.10.131:18200)"
prompt_if_empty "VAULT_PATH" "Enter Vault secrets path (e.g., UAT-backend)"

# Validate inputs
if [[ ! -f "$ENV_FILE" ]]; then
    echo "Error: File '$ENV_FILE' does not exist!"
    exit 1
fi

if [[ -z "$VAULT_TOKEN" ]]; then
    echo "Error: Vault token is required!"
    exit 1
fi

if [[ -z "$VAULT_URL" ]]; then
    echo "Error: Vault URL is required!"
    exit 1
fi

if [[ -z "$VAULT_PATH" ]]; then
    echo "Error: Vault secrets path is required!"
    exit 1
fi

# Ensure Vault URL doesn't end with /
VAULT_URL=${VAULT_URL%/}

echo "Configuration:"
echo "  .env file: $ENV_FILE"
echo "  Vault URL: $VAULT_URL"
echo "  Secrets path: $VAULT_PATH"
echo "  Token: ${VAULT_TOKEN:0:10}..."
echo

# Function to parse .env file and create JSON
parse_env_to_json() {
    local env_file=$1
    local json_data="{"
    local first=true
    
    while IFS='=' read -r key value || [[ -n "$key" ]]; do
        # Skip empty lines and comments
        [[ -z "$key" || "$key" =~ ^[[:space:]]*# ]] && continue
        
        # Remove leading/trailing whitespace
        key=$(echo "$key" | xargs)
        value=$(echo "$value" | xargs)
        
        # Skip if key is empty
        [[ -z "$key" ]] && continue
        
        # Remove quotes from value if present
        if [[ "$value" =~ ^\".*\"$ ]] || [[ "$value" =~ ^\'.*\'$ ]]; then
            value="${value:1:-1}"
        fi
        
        # Escape special characters in value for JSON
        value=$(echo "$value" | sed 's/\\/\\\\/g; s/"/\\"/g')
        
        # Add comma if not first entry
        if [[ "$first" == true ]]; then
            first=false
        else
            json_data+=","
        fi
        
        json_data+="\"$key\":\"$value\""
        
    done < "$env_file"
    
    json_data+="}"
    echo "$json_data"
}

echo "Parsing .env file..."
JSON_DATA=$(parse_env_to_json "$ENV_FILE")

# Count variables
VAR_COUNT=$(echo "$JSON_DATA" | grep -o '":' | wc -l)
echo "Found $VAR_COUNT environment variables"
echo

# Create the full JSON payload for Vault KV v2
VAULT_PAYLOAD="{\"data\":$JSON_DATA}"

echo "Uploading secrets to Vault..."

# Upload to Vault
RESPONSE=$(curl -s -w "\n%{http_code}" -X POST \
    -H "X-Vault-Token: $VAULT_TOKEN" \
    -H "Content-Type: application/json" \
    -d "$VAULT_PAYLOAD" \
    "$VAULT_URL/v1/secret/data/$VAULT_PATH")

# Extract HTTP status code
HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
RESPONSE_BODY=$(echo "$RESPONSE" | head -n -1)

if [[ "$HTTP_CODE" -eq 200 ]] || [[ "$HTTP_CODE" -eq 204 ]]; then
    echo "✅ Successfully uploaded $VAR_COUNT secrets to Vault!"
    echo "   Path: secret/data/$VAULT_PATH"
    
    # Parse and display version info if available
    if command -v jq >/dev/null 2>&1; then
        VERSION=$(echo "$RESPONSE_BODY" | jq -r '.data.version // "unknown"' 2>/dev/null)
        CREATED_TIME=$(echo "$RESPONSE_BODY" | jq -r '.data.created_time // "unknown"' 2>/dev/null)
        echo "   Version: $VERSION"
        echo "   Created: $CREATED_TIME"
    fi
else
    echo "❌ Failed to upload secrets to Vault!"
    echo "   HTTP Status: $HTTP_CODE"
    echo "   Response: $RESPONSE_BODY"
    exit 1
fi

echo
echo "To verify the upload, you can run:"
echo "curl -H \"X-Vault-Token: $VAULT_TOKEN\" $VAULT_URL/v1/secret/data/$VAULT_PATH"
echo

echo "✨ Deployment complete!"