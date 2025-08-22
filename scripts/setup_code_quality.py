#!/usr/bin/env python3
"""Setup script for code quality tools and pre-commit hooks"""

import subprocess
import sys
from pathlib import Path
import json

def run_command(cmd, description="", check=True):
    """Run a command and handle errors"""
    print(f"🔧 {description}")
    try:
        result = subprocess.run(cmd, shell=True, check=check, capture_output=True, text=True)
        if result.stdout:
            print(f"   ✅ {result.stdout.strip()}")
        return result.returncode == 0
    except subprocess.CalledProcessError as e:
        print(f"   ❌ Error: {e}")
        if e.stderr:
            print(f"   stderr: {e.stderr.strip()}")
        return False

def install_pre_commit():
    """Install and setup pre-commit"""
    print("📦 Installing pre-commit...")
    
    # Install pre-commit
    if not run_command("pip install pre-commit", "Installing pre-commit package"):
        return False
    
    # Install git hooks
    if not run_command("pre-commit install", "Installing pre-commit git hooks"):
        return False
    
    # Install commit-msg hook for conventional commits
    if not run_command("pre-commit install --hook-type commit-msg", "Installing commit-msg hook"):
        print("   ⚠️  Warning: commit-msg hook installation failed")
    
    return True

def setup_secrets_baseline():
    """Setup secrets detection baseline"""
    print("🔒 Setting up secrets detection...")
    
    # Install detect-secrets if not present
    run_command("pip install detect-secrets", "Installing detect-secrets")
    
    # Create secrets baseline
    baseline_file = Path('.secrets.baseline')
    if not baseline_file.exists():
        if run_command("detect-secrets scan --baseline .secrets.baseline", "Creating secrets baseline"):
            print("   ✅ Secrets baseline created")
        else:
            # Create empty baseline if scan fails
            baseline_content = {
                "version": "1.4.0",
                "plugins_used": [
                    {
                        "name": "ArtifactoryDetector"
                    },
                    {
                        "name": "AWSKeyDetector"
                    },
                    {
                        "name": "Base64HighEntropyString",
                        "limit": 4.5
                    },
                    {
                        "name": "BasicAuthDetector"
                    },
                    {
                        "name": "CloudantDetector"
                    },
                    {
                        "name": "HexHighEntropyString",
                        "limit": 3.0
                    },
                    {
                        "name": "IbmCloudIamDetector"
                    },
                    {
                        "name": "IbmCosHmacDetector"
                    },
                    {
                        "name": "JwtTokenDetector"
                    },
                    {
                        "name": "KeywordDetector",
                        "keyword_exclude": ""
                    },
                    {
                        "name": "MailchimpDetector"
                    },
                    {
                        "name": "PrivateKeyDetector"
                    },
                    {
                        "name": "SlackDetector"
                    },
                    {
                        "name": "SoftlayerDetector"
                    },
                    {
                        "name": "SquareOAuthDetector"
                    },
                    {
                        "name": "StripeDetector"
                    },
                    {
                        "name": "TwilioKeyDetector"
                    }
                ],
                "filters_used": [
                    {
                        "path": "detect_secrets.filters.allowlist.is_line_allowlisted"
                    },
                    {
                        "path": "detect_secrets.filters.common.is_baseline_file"
                    },
                    {
                        "path": "detect_secrets.filters.common.is_ignored_due_to_verification_policies",
                        "min_level": 2
                    },
                    {
                        "path": "detect_secrets.filters.heuristic.is_indirect_reference"
                    },
                    {
                        "path": "detect_secrets.filters.heuristic.is_likely_id_string"
                    },
                    {
                        "path": "detect_secrets.filters.heuristic.is_templated_secret"
                    }
                ],
                "results": {},
                "generated_at": "2024-01-01T00:00:00Z"
            }
            
            with open('.secrets.baseline', 'w') as f:
                json.dump(baseline_content, f, indent=2)
            print("   ✅ Empty secrets baseline created")
    else:
        print("   ✅ Secrets baseline already exists")

def create_helper_scripts():
    """Create helper scripts for code quality checks"""
    print("📝 Creating helper scripts...")
    
    # Create check_service_tests.py
    check_service_tests = """#!/usr/bin/env python3
import sys
from pathlib import Path

def main():
    # Check if service files have corresponding tests
    src_services = Path('src/services')
    tests_dir = Path('tests')
    
    missing_tests = []
    for service_file in src_services.glob('*.py'):
        if service_file.name == '__init__.py':
            continue
            
        test_file = tests_dir / 'unit' / f'test_{service_file.name}'
        integration_test = tests_dir / 'integration' / f'test_{service_file.name}'
        
        if not test_file.exists() and not integration_test.exists():
            missing_tests.append(str(service_file))
    
    if missing_tests:
        print("❌ Service files without tests:")
        for file in missing_tests:
            print(f"  - {file}")
        sys.exit(1)
    else:
        print("✅ All service files have tests")

if __name__ == "__main__":
    main()
"""
    
    with open('scripts/check_service_tests.py', 'w') as f:
        f.write(check_service_tests)
    
    # Create check_credentials.py
    check_credentials = """#!/usr/bin/env python3
import re
import sys
from pathlib import Path

def main():
    # Check for hardcoded credentials
    credential_patterns = [
        r'password\s*=\s*["\'][^"\']+["\']',
        r'api_key\s*=\s*["\'][^"\']+["\']',
        r'secret\s*=\s*["\'][^"\']+["\']',
        r'token\s*=\s*["\'][^"\']+["\']',
    ]
    
    issues = []
    for py_file in Path('src').rglob('*.py'):
        content = py_file.read_text(encoding='utf-8')
        
        for pattern in credential_patterns:
            matches = re.finditer(pattern, content, re.IGNORECASE)
            for match in matches:
                if 'example' not in match.group().lower() and 'placeholder' not in match.group().lower():
                    issues.append(f"{py_file}:{content[:match.start()].count('\n') + 1}: {match.group()}")
    
    if issues:
        print("❌ Potential hardcoded credentials found:")
        for issue in issues:
            print(f"  - {issue}")
        sys.exit(1)
    else:
        print("✅ No hardcoded credentials detected")

if __name__ == "__main__":
    main()
"""
    
    with open('scripts/check_credentials.py', 'w') as f:
        f.write(check_credentials)
    
    # Create validate_migrations.py
    validate_migrations = """#!/usr/bin/env python3
import sys
from pathlib import Path

def main():
    # Basic migration validation
    migrations_dir = Path('alembic/versions')
    if not migrations_dir.exists():
        print("✅ No migrations directory found")
        return
    
    issues = []
    for migration in migrations_dir.glob('*.py'):
        content = migration.read_text(encoding='utf-8')
        
        # Check for required functions
        if 'def upgrade():' not in content:
            issues.append(f"{migration}: Missing upgrade() function")
        if 'def downgrade():' not in content:
            issues.append(f"{migration}: Missing downgrade() function")
        
        # Check for dangerous operations
        dangerous_ops = ['DROP TABLE', 'DROP COLUMN', 'ALTER COLUMN DROP']
        for op in dangerous_ops:
            if op in content.upper():
                issues.append(f"{migration}: Contains potentially dangerous operation: {op}")
    
    if issues:
        print("❌ Migration validation issues:")
        for issue in issues:
            print(f"  - {issue}")
        sys.exit(1)
    else:
        print("✅ All migrations validated successfully")

if __name__ == "__main__":
    main()
"""
    
    with open('scripts/validate_migrations.py', 'w') as f:
        f.write(validate_migrations)
    
    # Create check_api_docs.py
    check_api_docs = """#!/usr/bin/env python3
import ast
import sys
from pathlib import Path

def main():
    # Check API endpoints for documentation
    api_files = Path('src/api').rglob('*.py')
    undocumented = []
    
    for api_file in api_files:
        try:
            content = api_file.read_text(encoding='utf-8')
            tree = ast.parse(content)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # Check if it's an API endpoint (has decorator)
                    for decorator in node.decorator_list:
                        if (isinstance(decorator, ast.Attribute) and 
                            decorator.attr in ['get', 'post', 'put', 'delete', 'patch']):
                            
                            # Check if function has docstring
                            if (not node.body or 
                                not isinstance(node.body[0], ast.Expr) or
                                not isinstance(node.body[0].value, ast.Constant)):
                                undocumented.append(f"{api_file}:{node.lineno}: {node.name}")
                            break
        except Exception as e:
            print(f"Warning: Could not parse {api_file}: {e}")
    
    if undocumented:
        print("❌ API endpoints without documentation:")
        for endpoint in undocumented:
            print(f"  - {endpoint}")
        # Don't fail for now, just warn
        print("⚠️  Consider adding docstrings to API endpoints")
    else:
        print("✅ All API endpoints are documented")

if __name__ == "__main__":
    main()
"""
    
    with open('scripts/check_api_docs.py', 'w') as f:
        f.write(check_api_docs)
    
    # Make scripts executable
    for script in ['check_service_tests.py', 'check_credentials.py', 'validate_migrations.py', 'check_api_docs.py']:
        script_path = Path(f'scripts/{script}')
        script_path.chmod(0o755)
    
    print("   ✅ Helper scripts created")

def setup_code_quality_config():
    """Create additional configuration files"""
    print("⚙️  Setting up configuration files...")
    
    # Create .flake8 config
    flake8_config = """[flake8]
max-line-length = 100
ignore = E203, W503, E501
exclude = 
    migrations,
    alembic/versions,
    __pycache__,
    .git,
    build,
    dist,
    .venv,
    .tox
per-file-ignores =
    __init__.py:F401
    tests/*:S101,D
    scripts/*:D
"""
    
    with open('.flake8', 'w') as f:
        f.write(flake8_config)
    
    # Create mypy.ini config
    mypy_config = """[mypy]
python_version = 3.11
warn_return_any = True
warn_unused_configs = True
disallow_untyped_defs = True
no_implicit_optional = True
warn_unused_ignores = True
show_error_codes = True
ignore_missing_imports = True

[mypy-tests.*]
disallow_untyped_defs = False

[mypy-scripts.*]
disallow_untyped_defs = False

[mypy-alembic.*]
ignore_errors = True

[mypy-migrations.*]
ignore_errors = True
"""
    
    with open('mypy.ini', 'w') as f:
        f.write(mypy_config)
    
    # Create bandit.yaml config
    bandit_config = """exclude_dirs:
  - tests
  - migrations
  - alembic
  - scripts

skips:
  - B101  # assert_used
  - B601  # shell_injection_possible

tests:
  - B102
  - B103
  - B104
  - B105
  - B106
  - B107
  - B108
  - B110
  - B112
  - B201
  - B301
  - B302
  - B303
  - B304
  - B305
  - B306
  - B307
  - B308
  - B309
  - B310
  - B311
  - B312
  - B313
  - B314
  - B315
  - B316
  - B317
  - B318
  - B319
  - B320
  - B321
  - B322
  - B323
  - B324
  - B325
  - B401
  - B402
  - B403
  - B404
  - B405
  - B406
  - B407
  - B408
  - B409
  - B410
  - B411
  - B412
  - B413
  - B501
  - B502
  - B503
  - B504
  - B505
  - B506
  - B507
  - B601
  - B602
  - B603
  - B604
  - B605
  - B606
  - B607
  - B608
  - B609
  - B610
  - B611
  - B701
  - B702
  - B703
"""
    
    with open('.bandit', 'w') as f:
        f.write(bandit_config)
    
    print("   ✅ Configuration files created")

def run_initial_checks():
    """Run initial code quality checks"""
    print("🧪 Running initial code quality checks...")
    
    # Run pre-commit on all files
    if run_command("pre-commit run --all-files", "Running pre-commit on all files", check=False):
        print("   ✅ Pre-commit checks passed")
    else:
        print("   ⚠️  Some pre-commit checks failed (this is normal for initial setup)")
    
    # Run duplicate code check
    if Path('scripts/find_duplicates.py').exists():
        run_command("python scripts/find_duplicates.py", "Checking for duplicate code", check=False)
    
    # Run test coverage analysis
    if Path('scripts/test_coverage.py').exists():
        run_command("python scripts/test_coverage.py", "Analyzing test coverage", check=False)

def main():
    """Main setup function"""
    print("🚀 Setting up code quality tools for Inspira HRMS")
    print("=" * 60)
    
    # Ensure we're in the right directory
    if not Path('src').exists():
        print("❌ Error: This script must be run from the project root directory")
        sys.exit(1)
    
    # Create scripts directory if it doesn't exist
    Path('scripts').mkdir(exist_ok=True)
    
    steps = [
        ("Installing pre-commit", install_pre_commit),
        ("Setting up secrets detection", setup_secrets_baseline),
        ("Creating helper scripts", create_helper_scripts),
        ("Setting up configuration files", setup_code_quality_config),
        ("Running initial checks", run_initial_checks),
    ]
    
    for step_name, step_func in steps:
        print(f"\n📋 {step_name}...")
        try:
            if not step_func():
                print(f"   ❌ {step_name} failed")
            else:
                print(f"   ✅ {step_name} completed")
        except Exception as e:
            print(f"   ❌ {step_name} failed: {e}")
    
    print("\n" + "=" * 60)
    print("🎉 Code quality setup completed!")
    print("\n📋 Next steps:")
    print("1. Review and commit the new configuration files")
    print("2. Run 'pre-commit run --all-files' to check existing code")
    print("3. Run 'python scripts/find_duplicates.py' to identify code duplication")
    print("4. Run 'python scripts/test_coverage.py' to analyze test coverage")
    print("5. Set up CI/CD pipeline to run these checks automatically")
    print("\n💡 Tips:")
    print("- Pre-commit hooks will run automatically before each commit")
    print("- Use 'pre-commit run <hook-name>' to run specific hooks")
    print("- Use 'SKIP=<hook-name> git commit' to skip hooks temporarily")

if __name__ == "__main__":
    main()