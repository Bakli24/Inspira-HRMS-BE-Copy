#!/usr/bin/env python3
"""
Script to set up Vault secret engines and sync environment variables for HRMS application.
Usage:
    python setup_vault_variables.py --vault-token
    python setup_vault_variables.py --userpass
"""

import hvac
import sys
import urllib3

# Suppress SSL warnings for localhost development
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def authenticate_vault(client, auth_method):
    """Authenticate with Vault using specified method"""
    
    if auth_method == "token":
        token = input("Enter Vault token: ")
        client.token = token
        
    elif auth_method == "userpass":
        username = input("Enter username: ")
        password = input("Enter password: ")
        client.auth.userpass.login(username=username, password=password)
    
    # Test authentication by trying to list secret engines
    try:
        client.sys.list_mounted_secrets_engines()
        print("✅ Authentication successful")
        return True
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        return False


def check_secret_engines(client):
    """Check available secret engines in Vault"""
    
    try:
        engines = client.sys.list_mounted_secrets_engines()
        print("\n📋 Available Secret Engines:")
        
        for path, info in engines['data'].items():
            print(f"  {path.ljust(15)} -> Type: {info['type']}")
            
        return engines['data']
        
    except Exception as e:
        print(f"❌ Error listing secret engines: {e}")
        return {}


def list_secrets_in_engine(client, mount_point, path=""):
    """List secrets in a KV engine"""
    
    try:
        secrets_list = client.secrets.kv.v2.list_secrets(path=path, mount_point=mount_point)
        if secrets_list and 'data' in secrets_list and 'keys' in secrets_list['data']:
            print(f"\n🗂️  Secrets in '{mount_point}' engine:")
            for secret in secrets_list['data']['keys']:
                print(f"    {secret}")
            return secrets_list['data']['keys']
        else:
            print(f"    No secrets found in {mount_point}")
            return []
            
    except Exception as e:
        print(f"    Error listing secrets: {e}")
        return []


def fetch_secret(client, mount_point, secret_path):
    """Fetch a specific secret"""
    
    try:
        response = client.secrets.kv.v2.read_secret_version(
            path=secret_path,
            mount_point=mount_point
        )
        
        if response and 'data' in response and 'data' in response['data']:
            return response['data']['data']
        else:
            return None
            
    except Exception as e:
        print(f"❌ Error fetching secret {secret_path}: {e}")
        return None


def ensure_secret_engine(client, engine_name):
    """Ensure a KV secret engine exists, create if not"""
    
    try:
        engines = client.sys.list_mounted_secrets_engines()
        engine_path = f"{engine_name}/"
        
        if engine_path in engines['data']:
            print(f"✅ Secret engine '{engine_name}' already exists")
            return True
        else:
            print(f"⚠️  Secret engine '{engine_name}' not found, creating...")
            client.sys.enable_secrets_engine(
                backend_type='kv',
                path=engine_name,
                options={'version': '2'}
            )
            print(f"✅ Created KV v2 secret engine '{engine_name}'")
            return True
            
    except Exception as e:
        print(f"❌ Error with secret engine '{engine_name}': {e}")
        return False


def parse_env_file(file_path):
    """Parse .env file and return dict of environment variables"""
    
    env_vars = {}
    
    try:
        with open(file_path, 'r') as f:
            for line in f:
                line = line.strip()
                
                # Skip comments and empty lines
                if not line or line.startswith('#'):
                    continue
                
                # Parse KEY=VALUE format
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    # Remove quotes if present
                    if value.startswith('"') and value.endswith('"'):
                        value = value[1:-1]
                    elif value.startswith("'") and value.endswith("'"):
                        value = value[1:-1]
                    
                    env_vars[key] = value
                    
        print(f"✅ Parsed {len(env_vars)} environment variables from {file_path}")
        return env_vars
        
    except FileNotFoundError:
        print(f"❌ File not found: {file_path}")
        return {}
    except Exception as e:
        print(f"❌ Error parsing {file_path}: {e}")
        return {}


def get_existing_secrets(client, engine_name, secret_path):
    """Get existing secrets from Vault"""
    
    try:
        response = client.secrets.kv.v2.read_secret_version(
            path=secret_path,
            mount_point=engine_name,
            raise_on_deleted_version=False
        )
        
        if response and 'data' in response and 'data' in response['data']:
            return response['data']['data']
        else:
            return {}
            
    except hvac.exceptions.InvalidPath:
        # Secret doesn't exist yet
        return {}
    except Exception as e:
        print(f"⚠️  Error reading existing secrets: {e}")
        return {}


def sync_secrets_to_vault(client, engine_name, secret_path, env_vars):
    """Sync environment variables to Vault, showing what was added/updated"""
    
    # Get existing secrets
    existing_secrets = get_existing_secrets(client, engine_name, secret_path)
    
    # Track changes
    added_secrets = {}
    updated_secrets = {}
    unchanged_secrets = {}
    
    # Compare and categorize
    for key, value in env_vars.items():
        if key not in existing_secrets:
            added_secrets[key] = value
        elif existing_secrets[key] != value:
            updated_secrets[key] = {'old': existing_secrets[key], 'new': value}
        else:
            unchanged_secrets[key] = value
    
    # Merge all secrets
    all_secrets = {**existing_secrets, **env_vars}
    
    try:
        # Write to Vault
        client.secrets.kv.v2.create_or_update_secret(
            path=secret_path,
            secret=all_secrets,
            mount_point=engine_name
        )
        
        # Report results
        print(f"\n🔄 Sync results for {engine_name}/{secret_path}:")
        
        if added_secrets:
            print(f"  ➕ Added {len(added_secrets)} new secrets:")
            for key, value in added_secrets.items():
                print(f"    {key} = {value}")
        
        if updated_secrets:
            print(f"  🔄 Updated {len(updated_secrets)} secrets:")
            for key, changes in updated_secrets.items():
                print(f"    {key}: '{changes['old']}' → '{changes['new']}'")
        
        if unchanged_secrets:
            print(f"  ✅ {len(unchanged_secrets)} secrets unchanged")
        
        return True
        
    except Exception as e:
        print(f"❌ Error syncing secrets: {e}")
        return False


def main():
    # Parse command line arguments
    if len(sys.argv) != 2 or sys.argv[1] not in ['--vault-token', '--userpass']:
        print("Usage:")
        print("  python setup_vault_variables.py --vault-token")
        print("  python setup_vault_variables.py --userpass")
        sys.exit(1)
    
    auth_method = "token" if sys.argv[1] == "--vault-token" else "userpass"
    
    print("🔐 HRMS Vault Setup Tool")
    print("=" * 40)
    
    # Connect to Vault
    vault_url = "https://localhost:8200"
    print(f"Connecting to Vault: {vault_url}")
    
    client = hvac.Client(url=vault_url, verify=False)
    
    # Authenticate
    print(f"\n1. Authenticating using {auth_method}...")
    if not authenticate_vault(client, auth_method):
        sys.exit(1)
    
    # Step 1: Ensure 'oneinspira' secret engine exists (using existing 'secret' engine)
    print("\n2. Checking for 'secret' engine...")
    engines = client.sys.list_mounted_secrets_engines()
    if "secret/" not in engines['data']:
        print("❌ Default 'secret' engine not found. Creating...")
        if not ensure_secret_engine(client, "secret"):
            sys.exit(1)
    else:
        print("✅ Secret engine 'secret' already exists")
    
    # Step 2: Parse .env.example file
    print("\n3. Parsing environment configuration...")
    env_file_path = "config/examples/.env.example"
    env_vars = parse_env_file(env_file_path)
    
    if not env_vars:
        print("❌ No environment variables found to sync")
        sys.exit(1)
    
    # Step 3: Sync secrets to the nested structure: secret/oneinspira/backend-UAT
    print(f"\n4. Syncing {len(env_vars)} environment variables to Vault...")
    print("Target path: secret/oneinspira/backend-UAT")
    
    # Sync to oneinspira/backend-UAT path under the secret engine
    success = sync_secrets_to_vault(client, "secret", "oneinspira/backend-UAT", env_vars)
    
    if success:
        print("\n🎉 All secrets successfully synced to Vault!")
        print("Available secret path:")
        print("  - secret/oneinspira/backend-UAT")
    else:
        print("\n⚠️  Operation failed. Check the output above.")


if __name__ == "__main__":
    main()