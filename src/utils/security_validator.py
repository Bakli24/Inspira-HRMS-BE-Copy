"""
Security validation utilities for HRMS application.
Provides security checks, PII detection, and compliance validation.
"""

import re
import os
import secrets
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import logging
from datetime import datetime

from src.utils.pii_masker import get_pii_masker
from src.services.encryption_service import get_encryption_service

logger = logging.getLogger(__name__)


class SecurityValidator:
    """Comprehensive security validation service"""
    
    def __init__(self):
        self.pii_masker = get_pii_masker()
        self.encryption_service = get_encryption_service()
        
        # Security patterns to detect
        self.security_patterns = {
            'hardcoded_password': [
                r'password\s*[=:]\s*["\'][^"\']{6,}["\']',
                r'pwd\s*[=:]\s*["\'][^"\']{6,}["\']',
                r'secret\s*[=:]\s*["\'][^"\']{8,}["\']',
                r'api_key\s*[=:]\s*["\'][^"\']{16,}["\']',
            ],
            'connection_string': [
                r'postgresql://[^:]+:[^@]+@[^/]+/',
                r'mysql://[^:]+:[^@]+@[^/]+/',
                r'mongodb://[^:]+:[^@]+@[^/]+/',
            ],
            'private_key': [
                r'-----BEGIN [A-Z ]+ PRIVATE KEY-----',
                r'-----BEGIN RSA PRIVATE KEY-----',
                r'-----BEGIN OPENSSH PRIVATE KEY-----',
            ],
            'jwt_secret': [
                r'jwt[_-]?secret\s*[=:]\s*["\'][^"\']{32,}["\']',
                r'secret[_-]?key\s*[=:]\s*["\'][^"\']{32,}["\']',
            ],
            'aws_credentials': [
                r'AKIA[0-9A-Z]{16}',  # AWS Access Key ID
                r'aws[_-]?secret[_-]?access[_-]?key',
            ],
        }
        
        # Compile patterns for performance
        self.compiled_patterns = {}
        for category, patterns in self.security_patterns.items():
            self.compiled_patterns[category] = [
                re.compile(pattern, re.IGNORECASE) for pattern in patterns
            ]
    
    def validate_password_policy(self, password: str) -> Dict[str, Any]:
        """Validate password against security policy"""
        
        checks = {
            'length': len(password) >= 12,
            'uppercase': bool(re.search(r'[A-Z]', password)),
            'lowercase': bool(re.search(r'[a-z]', password)),
            'digits': bool(re.search(r'\d', password)),
            'special_chars': bool(re.search(r'[!@#$%^&*(),.?":{}|<>]', password)),
            'no_common_patterns': not self._contains_common_patterns(password),
            'no_personal_info': not self._contains_personal_info(password),
        }
        
        strength_score = sum(checks.values())
        max_score = len(checks)
        
        return {
            'is_valid': strength_score >= 6,  # Require at least 6/7 checks
            'strength_score': strength_score,
            'max_score': max_score,
            'strength_percentage': (strength_score / max_score) * 100,
            'checks': checks,
            'recommendations': self._get_password_recommendations(checks)
        }
    
    def _contains_common_patterns(self, password: str) -> bool:
        """Check for common weak password patterns"""
        password_lower = password.lower()
        
        common_patterns = [
            r'123456', r'password', r'admin', r'user', r'login',
            r'qwerty', r'abc123', r'letmein', r'welcome',
            r'11111', r'000000', r'123123'
        ]
        
        for pattern in common_patterns:
            if pattern in password_lower:
                return True
        
        # Check for keyboard patterns
        keyboard_patterns = [
            'qwertyuiop', 'asdfghjkl', 'zxcvbnm',
            '1234567890', 'abcdefghijklmnopqrstuvwxyz'
        ]
        
        for pattern in keyboard_patterns:
            if pattern in password_lower or pattern[::-1] in password_lower:
                return True
        
        return False
    
    def _contains_personal_info(self, password: str) -> bool:
        """Check if password contains obvious personal information"""
        password_lower = password.lower()
        
        # Basic check for common personal info patterns
        personal_patterns = [
            r'name', r'birth', r'date', r'year', r'month',
            r'company', r'work', r'office', r'email'
        ]
        
        for pattern in personal_patterns:
            if re.search(pattern, password_lower):
                return True
        
        return False
    
    def _get_password_recommendations(self, checks: Dict[str, bool]) -> List[str]:
        """Generate password improvement recommendations"""
        recommendations = []
        
        if not checks['length']:
            recommendations.append("Use at least 12 characters")
        if not checks['uppercase']:
            recommendations.append("Add uppercase letters")
        if not checks['lowercase']:
            recommendations.append("Add lowercase letters")
        if not checks['digits']:
            recommendations.append("Add numbers")
        if not checks['special_chars']:
            recommendations.append("Add special characters (!@#$%^&*)")
        if not checks['no_common_patterns']:
            recommendations.append("Avoid common patterns and sequences")
        if not checks['no_personal_info']:
            recommendations.append("Avoid personal information")
        
        return recommendations
    
    def generate_secure_password(self, length: int = 16) -> str:
        """Generate a cryptographically secure password"""
        
        # Character sets
        uppercase = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
        lowercase = 'abcdefghijklmnopqrstuvwxyz'
        digits = '0123456789'
        special_chars = '!@#$%^&*()_+-=[]{}|;:,.<>?'
        
        # Ensure at least one character from each set
        password = [
            secrets.choice(uppercase),
            secrets.choice(lowercase),
            secrets.choice(digits),
            secrets.choice(special_chars)
        ]
        
        # Fill remaining length with random characters
        all_chars = uppercase + lowercase + digits + special_chars
        for _ in range(length - 4):
            password.append(secrets.choice(all_chars))
        
        # Shuffle the password
        secrets.SystemRandom().shuffle(password)
        
        return ''.join(password)
    
    def scan_file_for_secrets(self, file_path: Path) -> Dict[str, Any]:
        """Scan file for hardcoded secrets and security issues"""
        
        results = {
            'file_path': str(file_path),
            'is_safe': True,
            'issues': [],
            'scan_timestamp': datetime.utcnow().isoformat()
        }
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            line_number = 0
            for line in content.split('\n'):
                line_number += 1
                
                # Skip comments and documentation
                if line.strip().startswith('#') or line.strip().startswith('//'):
                    continue
                
                # Check each security pattern category
                for category, patterns in self.compiled_patterns.items():
                    for pattern in patterns:
                        matches = pattern.finditer(line)
                        for match in matches:
                            results['is_safe'] = False
                            results['issues'].append({
                                'category': category,
                                'line_number': line_number,
                                'line_content': line.strip(),
                                'match': match.group(),
                                'severity': self._get_severity(category),
                                'recommendation': self._get_security_recommendation(category)
                            })
                
                # Check for PII patterns
                if not self.pii_masker.is_safe_for_logging(line):
                    results['issues'].append({
                        'category': 'potential_pii',
                        'line_number': line_number,
                        'line_content': line.strip(),
                        'severity': 'medium',
                        'recommendation': 'Review for potential PII and ensure proper masking'
                    })
        
        except Exception as e:
            results['error'] = f"Failed to scan file: {str(e)}"
        
        return results
    
    def _get_severity(self, category: str) -> str:
        """Get severity level for security issue category"""
        severity_map = {
            'hardcoded_password': 'critical',
            'connection_string': 'high',
            'private_key': 'critical',
            'jwt_secret': 'high',
            'aws_credentials': 'critical',
            'potential_pii': 'medium'
        }
        return severity_map.get(category, 'medium')
    
    def _get_security_recommendation(self, category: str) -> str:
        """Get security recommendation for issue category"""
        recommendations = {
            'hardcoded_password': 'Move passwords to environment variables or secure vault',
            'connection_string': 'Use environment variables for database credentials',
            'private_key': 'Store private keys in secure key management system',
            'jwt_secret': 'Use environment variables for JWT secrets',
            'aws_credentials': 'Use IAM roles or environment variables for AWS credentials',
            'potential_pii': 'Ensure PII is properly encrypted and masked in logs'
        }
        return recommendations.get(category, 'Review security implications')
    
    def scan_project_security(self, project_root: Path) -> Dict[str, Any]:
        """Scan entire project for security issues"""
        
        results = {
            'project_root': str(project_root),
            'scan_timestamp': datetime.utcnow().isoformat(),
            'files_scanned': 0,
            'issues_found': 0,
            'critical_issues': 0,
            'high_issues': 0,
            'medium_issues': 0,
            'files_with_issues': [],
            'summary': {}
        }
        
        # File patterns to scan
        scan_patterns = ['*.py', '*.js', '*.ts', '*.sql', '*.yml', '*.yaml', '*.json', '*.env*']
        
        # Directories to exclude
        exclude_dirs = {'.venv', 'venv', 'node_modules', '.git', '__pycache__', '.pytest_cache'}
        
        for pattern in scan_patterns:
            for file_path in project_root.rglob(pattern):
                # Skip excluded directories
                if any(excluded in file_path.parts for excluded in exclude_dirs):
                    continue
                
                # Skip binary files and large files
                if file_path.stat().st_size > 1024 * 1024:  # Skip files > 1MB
                    continue
                
                file_results = self.scan_file_for_secrets(file_path)
                results['files_scanned'] += 1
                
                if not file_results['is_safe']:
                    results['files_with_issues'].append(file_results)
                    results['issues_found'] += len(file_results['issues'])
                    
                    # Count by severity
                    for issue in file_results['issues']:
                        severity = issue['severity']
                        if severity == 'critical':
                            results['critical_issues'] += 1
                        elif severity == 'high':
                            results['high_issues'] += 1
                        elif severity == 'medium':
                            results['medium_issues'] += 1
        
        # Generate summary
        results['summary'] = {
            'overall_security_score': self._calculate_security_score(results),
            'recommendations': self._generate_project_recommendations(results)
        }
        
        return results
    
    def _calculate_security_score(self, scan_results: Dict[str, Any]) -> float:
        """Calculate overall security score (0-100)"""
        
        if scan_results['files_scanned'] == 0:
            return 100.0
        
        # Weight different severities
        critical_weight = 10
        high_weight = 5
        medium_weight = 2
        
        total_penalty = (
            scan_results['critical_issues'] * critical_weight +
            scan_results['high_issues'] * high_weight +
            scan_results['medium_issues'] * medium_weight
        )
        
        # Calculate score (100 - penalty, minimum 0)
        max_possible_penalty = scan_results['files_scanned'] * 5  # Arbitrary scaling
        penalty_ratio = min(total_penalty / max_possible_penalty, 1.0) if max_possible_penalty > 0 else 0
        
        return max(0, 100 - (penalty_ratio * 100))
    
    def _generate_project_recommendations(self, scan_results: Dict[str, Any]) -> List[str]:
        """Generate project-wide security recommendations"""
        recommendations = []
        
        if scan_results['critical_issues'] > 0:
            recommendations.append("URGENT: Fix critical security issues immediately")
        
        if scan_results['high_issues'] > 0:
            recommendations.append("Address high-severity security issues")
        
        if scan_results['medium_issues'] > 0:
            recommendations.append("Review and address medium-severity issues")
        
        # Specific recommendations based on issue patterns
        issue_categories = set()
        for file_result in scan_results['files_with_issues']:
            for issue in file_result['issues']:
                issue_categories.add(issue['category'])
        
        if 'hardcoded_password' in issue_categories:
            recommendations.append("Implement proper secrets management system")
        
        if 'potential_pii' in issue_categories:
            recommendations.append("Review PII handling and implement proper masking")
        
        if 'connection_string' in issue_categories:
            recommendations.append("Move database credentials to environment variables")
        
        if not recommendations:
            recommendations.append("Security scan passed - maintain good security practices")
        
        return recommendations
    
    def validate_encryption_setup(self) -> Dict[str, Any]:
        """Validate encryption service setup"""
        
        results = {
            'encryption_available': False,
            'key_management': 'not_configured',
            'test_encryption': False,
            'recommendations': []
        }
        
        try:
            # Test basic encryption functionality
            test_data = "test_encryption_data_12345"
            encrypted = self.encryption_service.encrypt(test_data)
            decrypted = self.encryption_service.decrypt(encrypted)
            
            results['encryption_available'] = True
            results['test_encryption'] = decrypted == test_data
            
            # Check key management setup
            if os.environ.get('ENCRYPTION_KEY'):
                results['key_management'] = 'environment_variable'
            elif os.path.exists('.keys/master.key'):
                results['key_management'] = 'file_based'
                results['recommendations'].append("Consider using environment variables or key management service")
            else:
                results['key_management'] = 'not_found'
                results['recommendations'].append("CRITICAL: No encryption key found")
            
        except Exception as e:
            results['error'] = str(e)
            results['recommendations'].append(f"Encryption setup failed: {e}")
        
        if results['test_encryption']:
            results['recommendations'].append("Encryption is working correctly")
        else:
            results['recommendations'].append("CRITICAL: Encryption test failed")
        
        return results


# Convenience functions
def validate_password(password: str) -> Dict[str, Any]:
    """Validate password strength"""
    validator = SecurityValidator()
    return validator.validate_password_policy(password)


def generate_password(length: int = 16) -> str:
    """Generate secure password"""
    validator = SecurityValidator()
    return validator.generate_secure_password(length)


def scan_project_security(project_path: str = ".") -> Dict[str, Any]:
    """Scan project for security issues"""
    validator = SecurityValidator()
    return validator.scan_project_security(Path(project_path))


def check_encryption_health() -> Dict[str, Any]:
    """Check encryption service health"""
    validator = SecurityValidator()
    return validator.validate_encryption_setup()


# Global validator instance
_security_validator = None

def get_security_validator() -> SecurityValidator:
    """Get global security validator instance"""
    global _security_validator
    if _security_validator is None:
        _security_validator = SecurityValidator()
    return _security_validator