#!/usr/bin/env python3
"""Generate comprehensive test coverage report and identify missing tests"""

import os
import sys
import subprocess
from pathlib import Path
import json
import argparse
from typing import Dict, List, Tuple
import xml.etree.ElementTree as ET

class TestCoverageAnalyzer:
    def __init__(self, source_dir: str = "src", tests_dir: str = "tests"):
        self.source_dir = Path(source_dir)
        self.tests_dir = Path(tests_dir)
        self.coverage_data = {}
        self.missing_tests = []
        self.low_coverage_files = []
        
    def run_pytest_with_coverage(self) -> Tuple[bool, str]:
        """Run pytest with coverage reporting"""
        print("🧪 Running tests with coverage analysis...")
        
        try:
            # Run pytest with coverage
            cmd = [
                sys.executable, '-m', 'pytest',
                str(self.tests_dir),
                '--cov=' + str(self.source_dir),
                '--cov-report=xml:reports/coverage.xml',
                '--cov-report=html:reports/coverage_html',
                '--cov-report=term-missing',
                '--cov-report=json:reports/coverage.json',
                '-v',
                '--tb=short',
                '--strict-markers'
            ]
            
            # Create reports directory
            reports_dir = Path('reports')
            reports_dir.mkdir(exist_ok=True)
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            return result.returncode == 0, result.stdout + result.stderr
            
        except subprocess.TimeoutExpired:
            return False, "Tests timed out after 5 minutes"
        except Exception as e:
            return False, f"Error running tests: {e}"
    
    def parse_coverage_json(self) -> Dict:
        """Parse coverage JSON report"""
        coverage_file = Path('reports/coverage.json')
        if not coverage_file.exists():
            return {}
        
        try:
            with open(coverage_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error parsing coverage JSON: {e}")
            return {}
    
    def parse_coverage_xml(self) -> Dict:
        """Parse coverage XML report for detailed information"""
        coverage_file = Path('reports/coverage.xml')
        if not coverage_file.exists():
            return {}
        
        try:
            tree = ET.parse(coverage_file)
            root = tree.getroot()
            
            files_data = {}
            for package in root.findall('.//package'):
                for cls in package.findall('.//class'):
                    filename = cls.get('filename')
                    if filename:
                        lines = []
                        for line in cls.findall('.//line'):
                            lines.append({
                                'number': int(line.get('number')),
                                'hits': int(line.get('hits')),
                                'covered': int(line.get('hits')) > 0
                            })
                        files_data[filename] = lines
            
            return files_data
        except Exception as e:
            print(f"Error parsing coverage XML: {e}")
            return {}
    
    def find_untested_files(self) -> List[Dict]:
        """Find source files without corresponding test files"""
        untested_files = []
        
        for py_file in self.source_dir.rglob('*.py'):
            # Skip __init__.py and __pycache__
            if py_file.name in ['__init__.py'] or '__pycache__' in str(py_file):
                continue
            
            # Look for corresponding test file
            relative_path = py_file.relative_to(self.source_dir)
            potential_test_files = [
                self.tests_dir / f"test_{relative_path}",
                self.tests_dir / relative_path.parent / f"test_{relative_path.name}",
                self.tests_dir / "unit" / f"test_{relative_path.name}",
                self.tests_dir / "integration" / f"test_{relative_path.name}",
            ]
            
            has_test = any(test_file.exists() for test_file in potential_test_files)
            
            if not has_test:
                # Count functions and classes to estimate test importance
                try:
                    with open(py_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    import ast
                    tree = ast.parse(content)
                    
                    functions = []
                    classes = []
                    for node in ast.walk(tree):
                        if isinstance(node, ast.FunctionDef) and not node.name.startswith('_'):
                            functions.append(node.name)
                        elif isinstance(node, ast.ClassDef):
                            classes.append(node.name)
                    
                    untested_files.append({
                        'file': str(py_file.relative_to(Path.cwd())),
                        'functions': functions,
                        'classes': classes,
                        'function_count': len(functions),
                        'class_count': len(classes),
                        'priority': len(functions) + len(classes) * 2  # Classes weighted higher
                    })
                    
                except Exception as e:
                    print(f"Error analyzing {py_file}: {e}")
        
        # Sort by priority (most functions/classes first)
        untested_files.sort(key=lambda x: x['priority'], reverse=True)
        return untested_files
    
    def analyze_coverage_gaps(self, coverage_data: Dict) -> List[Dict]:
        """Analyze coverage gaps and identify improvement opportunities"""
        gaps = []
        
        if 'files' not in coverage_data:
            return gaps
        
        for filepath, file_data in coverage_data['files'].items():
            coverage_percent = file_data.get('summary', {}).get('percent_covered', 0)
            
            if coverage_percent < 80:  # Less than 80% coverage
                missing_lines = file_data.get('missing_lines', [])
                executed_lines = file_data.get('executed_lines', [])
                
                gaps.append({
                    'file': filepath,
                    'coverage_percent': round(coverage_percent, 1),
                    'missing_lines': missing_lines[:20],  # First 20 missing lines
                    'total_missing': len(missing_lines),
                    'executed_lines': len(executed_lines),
                    'priority': 'HIGH' if coverage_percent < 50 else 'MEDIUM' if coverage_percent < 70 else 'LOW'
                })
        
        # Sort by coverage percentage (lowest first)
        gaps.sort(key=lambda x: x['coverage_percent'])
        return gaps
    
    def generate_test_suggestions(self, untested_files: List[Dict]) -> List[str]:
        """Generate specific test file creation suggestions"""
        suggestions = []
        
        for file_info in untested_files[:10]:  # Top 10 priority files
            file_path = file_info['file']
            functions = file_info['functions']
            classes = file_info['classes']
            
            # Determine test file location
            if 'service' in file_path.lower():
                test_dir = "tests/unit"
                template = "service_template"
            elif 'api' in file_path.lower() or 'router' in file_path.lower():
                test_dir = "tests/integration"
                template = "api_template"
            elif 'model' in file_path.lower():
                test_dir = "tests/unit"
                template = "model_template"
            else:
                test_dir = "tests/unit"
                template = "basic_template"
            
            test_filename = f"test_{Path(file_path).name}"
            test_path = f"{test_dir}/{test_filename}"
            
            suggestion = f"""
📝 Create: {test_path}
   Template: Use {template}
   Functions to test: {len(functions)} ({', '.join(functions[:5])}{'...' if len(functions) > 5 else ''})
   Classes to test: {len(classes)} ({', '.join(classes[:3])}{'...' if len(classes) > 3 else ''})
   Priority: {'HIGH' if file_info['priority'] > 10 else 'MEDIUM' if file_info['priority'] > 5 else 'LOW'}
"""
            suggestions.append(suggestion.strip())
        
        return suggestions
    
    def generate_comprehensive_report(self):
        """Generate comprehensive test coverage report"""
        print("\n" + "="*80)
        print("🧪 COMPREHENSIVE TEST COVERAGE ANALYSIS")
        print("="*80)
        
        # Run tests and coverage
        success, output = self.run_pytest_with_coverage()
        
        if not success:
            print("❌ Tests failed or coverage collection failed:")
            print(output)
            return False
        
        # Parse coverage data
        coverage_data = self.parse_coverage_json()
        xml_data = self.parse_coverage_xml()
        
        # Find untested files
        untested_files = self.find_untested_files()
        
        # Analyze coverage gaps
        coverage_gaps = self.analyze_coverage_gaps(coverage_data)
        
        # Overall statistics
        if coverage_data and 'totals' in coverage_data:
            totals = coverage_data['totals']
            total_coverage = round(totals.get('percent_covered', 0), 1)
            
            print(f"\n📊 OVERALL COVERAGE: {total_coverage}%")
            print(f"Lines covered: {totals.get('covered_lines', 0)}")
            print(f"Lines missing: {totals.get('missing_lines', 0)}")
            print(f"Total lines: {totals.get('num_statements', 0)}")
        else:
            print("\n📊 OVERALL COVERAGE: Unable to determine")
        
        # Files without tests
        print(f"\n📋 FILES WITHOUT TESTS: {len(untested_files)}")
        print("-" * 50)
        
        if untested_files:
            for i, file_info in enumerate(untested_files[:10]):  # Show top 10
                priority_icon = "🔴" if file_info['priority'] > 10 else "🟡" if file_info['priority'] > 5 else "🟢"
                print(f"{priority_icon} {file_info['file']}")
                print(f"     Functions: {file_info['function_count']}, Classes: {file_info['class_count']}")
                if i < len(untested_files) - 1 and i < 9:
                    print()
            
            if len(untested_files) > 10:
                print(f"     ... and {len(untested_files) - 10} more files")
        else:
            print("✅ All source files have corresponding test files!")
        
        # Low coverage files
        print(f"\n📋 LOW COVERAGE FILES (<80%): {len(coverage_gaps)}")
        print("-" * 50)
        
        if coverage_gaps:
            for i, gap in enumerate(coverage_gaps[:10]):  # Show top 10
                priority_icon = "🔴" if gap['priority'] == 'HIGH' else "🟡" if gap['priority'] == 'MEDIUM' else "🟢"
                print(f"{priority_icon} {gap['file']} - {gap['coverage_percent']}% coverage")
                print(f"     Missing: {gap['total_missing']} lines (e.g., lines {gap['missing_lines'][:5]})")
                if i < len(coverage_gaps) - 1 and i < 9:
                    print()
            
            if len(coverage_gaps) > 10:
                print(f"     ... and {len(coverage_gaps) - 10} more files")
        else:
            print("✅ All tested files have >80% coverage!")
        
        # Test suggestions
        suggestions = self.generate_test_suggestions(untested_files)
        if suggestions:
            print(f"\n💡 PRIORITY TEST CREATION SUGGESTIONS:")
            print("-" * 50)
            for suggestion in suggestions[:5]:  # Show top 5
                print(suggestion)
                print()
        
        # Action items
        print(f"\n🎯 ACTION ITEMS:")
        print("="*50)
        
        if untested_files:
            high_priority = [f for f in untested_files if f['priority'] > 10]
            print(f"1. 🔥 Create tests for {len(high_priority)} high-priority files first")
            print("2. 📝 Use test templates from tests/templates/")
        
        if coverage_gaps:
            high_priority_gaps = [g for g in coverage_gaps if g['priority'] == 'HIGH']
            print(f"3. 🎯 Improve coverage for {len(high_priority_gaps)} files with <50% coverage")
            print("4. 🔍 Focus on missing test cases for critical business logic")
        
        print("5. 🚀 Set up CI/CD coverage gates (minimum 80% coverage)")
        print("6. 📈 Track coverage metrics over time")
        
        # Next steps
        print(f"\n🚀 NEXT STEPS:")
        print("="*50)
        print("1. Run: python scripts/test_coverage.py --create-stubs")
        print("2. Fill in the generated test stubs")
        print("3. Run: pytest --cov=src --cov-report=html")
        print("4. Open: reports/coverage_html/index.html")
        
        return True
    
    def create_test_stubs(self, untested_files: List[Dict]):
        """Create test file stubs for untested files"""
        print("\n🔧 Creating test stubs...")
        
        created_count = 0
        for file_info in untested_files[:5]:  # Create stubs for top 5 priority files
            file_path = Path(file_info['file'])
            
            # Determine appropriate test location
            if 'service' in str(file_path).lower():
                test_dir = Path('tests/unit')
            elif any(keyword in str(file_path).lower() for keyword in ['api', 'router', 'endpoint']):
                test_dir = Path('tests/integration')
            else:
                test_dir = Path('tests/unit')
            
            test_dir.mkdir(parents=True, exist_ok=True)
            test_file_path = test_dir / f"test_{file_path.name}"
            
            if test_file_path.exists():
                continue
            
            # Generate test stub content
            stub_content = self.generate_test_stub(file_info)
            
            try:
                with open(test_file_path, 'w', encoding='utf-8') as f:
                    f.write(stub_content)
                
                print(f"✅ Created: {test_file_path}")
                created_count += 1
                
            except Exception as e:
                print(f"❌ Error creating {test_file_path}: {e}")
        
        print(f"\n📝 Created {created_count} test stub files")
    
    def generate_test_stub(self, file_info: Dict) -> str:
        """Generate test stub content for a file"""
        file_path = file_info['file']
        functions = file_info['functions']
        classes = file_info['classes']
        
        module_path = file_path.replace('/', '.').replace('\\', '.').replace('.py', '')
        
        stub = f'''import pytest
from unittest.mock import Mock, AsyncMock, patch
from {module_path} import {', '.join(classes[:3]) if classes else '*'}

class Test{Path(file_path).stem.replace('_', '').title()}:
    """Test class for {file_path}"""
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session"""
        return AsyncMock()
    
'''
        
        # Add test methods for each function
        for func in functions[:5]:  # First 5 functions
            stub += f'''
    async def test_{func}_success(self):
        """Test {func} success case"""
        # TODO: Implement test
        assert True
    
    async def test_{func}_error(self):
        """Test {func} error case"""
        # TODO: Implement test
        assert True
'''
        
        # Add test methods for each class
        for cls in classes[:3]:  # First 3 classes
            stub += f'''
    def test_{cls.lower()}_creation(self):
        """Test {cls} creation"""
        # TODO: Implement test
        assert True
'''
        
        return stub

def main():
    parser = argparse.ArgumentParser(description='Analyze test coverage and generate reports')
    parser.add_argument('--source', '-s', default='src', 
                       help='Source directory (default: src)')
    parser.add_argument('--tests', '-t', default='tests',
                       help='Tests directory (default: tests)')
    parser.add_argument('--create-stubs', action='store_true',
                       help='Create test stub files for untested code')
    parser.add_argument('--min-coverage', type=float, default=80.0,
                       help='Minimum coverage threshold (default: 80.0)')
    
    args = parser.parse_args()
    
    if not Path(args.source).exists():
        print(f"❌ Source directory '{args.source}' not found!")
        sys.exit(1)
    
    if not Path(args.tests).exists():
        print(f"❌ Tests directory '{args.tests}' not found!")
        sys.exit(1)
    
    analyzer = TestCoverageAnalyzer(args.source, args.tests)
    
    if args.create_stubs:
        untested_files = analyzer.find_untested_files()
        analyzer.create_test_stubs(untested_files)
    else:
        success = analyzer.generate_comprehensive_report()
        if not success:
            sys.exit(1)

if __name__ == "__main__":
    main()