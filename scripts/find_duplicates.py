#!/usr/bin/env python3
"""Find duplicate code patterns in the codebase"""

import ast
import hashlib
from pathlib import Path
from collections import defaultdict
import argparse
import sys
from typing import Dict, List, Tuple

class DuplicateFinder:
    def __init__(self, source_dir: str = "src"):
        self.source_dir = Path(source_dir)
        self.function_hashes = defaultdict(list)
        self.class_hashes = defaultdict(list)
        self.import_patterns = defaultdict(list)
        
    def normalize_code(self, code: str) -> str:
        """Normalize code by removing variable names and whitespace"""
        # Remove comments and docstrings
        lines = []
        for line in code.split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                # Remove inline comments
                if '#' in line:
                    line = line[:line.index('#')].strip()
                lines.append(line)
        return '\n'.join(lines)
    
    def get_function_signature(self, node: ast.FunctionDef) -> str:
        """Extract function signature for comparison"""
        args = []
        for arg in node.args.args:
            args.append(f"{arg.arg}")
        
        # Include return annotation if present
        returns = ""
        if node.returns:
            try:
                returns = f" -> {ast.unparse(node.returns)}"
            except:
                returns = " -> Any"
        
        return f"{node.name}({', '.join(args)}){returns}"
    
    def find_duplicate_functions(self):
        """Find duplicate function implementations"""
        print("🔍 Scanning for duplicate functions...")
        
        for py_file in self.source_dir.rglob('*.py'):
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    tree = ast.parse(content)
                
                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        # Get function body without the signature
                        body_lines = []
                        for stmt in node.body:
                            try:
                                body_lines.append(ast.unparse(stmt))
                            except:
                                body_lines.append(str(stmt))
                        
                        body_str = '\n'.join(body_lines)
                        normalized_body = self.normalize_code(body_str)
                        
                        # Skip very short functions (likely not duplicates worth fixing)
                        if len(normalized_body) < 50:
                            continue
                        
                        func_hash = hashlib.md5(normalized_body.encode()).hexdigest()
                        signature = self.get_function_signature(node)
                        
                        self.function_hashes[func_hash].append({
                            'file': str(py_file.relative_to(Path.cwd())),
                            'function': node.name,
                            'signature': signature,
                            'line': node.lineno,
                            'body_length': len(normalized_body)
                        })
            except Exception as e:
                print(f"⚠️  Error processing {py_file}: {e}")
    
    def find_duplicate_classes(self):
        """Find duplicate class implementations"""
        print("🔍 Scanning for duplicate classes...")
        
        for py_file in self.source_dir.rglob('*.py'):
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    tree = ast.parse(content)
                
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef):
                        # Get class methods
                        methods = []
                        for item in node.body:
                            if isinstance(item, ast.FunctionDef):
                                methods.append(f"{item.name}({len(item.args.args)})")
                        
                        if len(methods) < 2:  # Skip classes with very few methods
                            continue
                        
                        class_signature = f"{node.name}({', '.join(sorted(methods))})"
                        class_hash = hashlib.md5(class_signature.encode()).hexdigest()
                        
                        self.class_hashes[class_hash].append({
                            'file': str(py_file.relative_to(Path.cwd())),
                            'class': node.name,
                            'methods': methods,
                            'line': node.lineno
                        })
            except Exception as e:
                print(f"⚠️  Error processing {py_file}: {e}")
    
    def find_duplicate_imports(self):
        """Find common import patterns that could be centralized"""
        print("🔍 Scanning for duplicate import patterns...")
        
        for py_file in self.source_dir.rglob('*.py'):
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    tree = ast.parse(content)
                
                imports = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imports.append(f"import {alias.name}")
                    elif isinstance(node, ast.ImportFrom):
                        if node.module:
                            for alias in node.names:
                                imports.append(f"from {node.module} import {alias.name}")
                
                # Group common patterns
                if len(imports) > 5:  # Only files with many imports
                    pattern = '|'.join(sorted(imports))
                    pattern_hash = hashlib.md5(pattern.encode()).hexdigest()
                    
                    self.import_patterns[pattern_hash].append({
                        'file': str(py_file.relative_to(Path.cwd())),
                        'imports': imports,
                        'count': len(imports)
                    })
            except Exception as e:
                print(f"⚠️  Error processing {py_file}: {e}")
    
    def report_duplicates(self):
        """Generate comprehensive duplicate code report"""
        print("\n" + "="*80)
        print("🔍 DUPLICATE CODE ANALYSIS REPORT")
        print("="*80)
        
        total_duplicates = 0
        
        # Function duplicates
        print(f"\n📋 DUPLICATE FUNCTIONS FOUND:")
        print("-" * 50)
        
        function_duplicates = 0
        for func_hash, locations in self.function_hashes.items():
            if len(locations) > 1:
                function_duplicates += 1
                total_duplicates += len(locations) - 1
                
                print(f"\n🔄 Duplicate function pattern #{function_duplicates} "
                      f"(found in {len(locations)} places):")
                
                # Sort by file name for consistent output
                locations.sort(key=lambda x: x['file'])
                
                for i, loc in enumerate(locations):
                    prefix = "   ├─" if i < len(locations) - 1 else "   └─"
                    print(f"{prefix} {loc['file']}:{loc['line']} - {loc['signature']}")
                
                print(f"      💡 Body length: {locations[0]['body_length']} characters")
                
                # Suggest refactoring
                if locations[0]['body_length'] > 200:
                    print(f"      🚨 HIGH PRIORITY: Large duplicate function")
                elif len(locations) > 3:
                    print(f"      ⚠️  MEDIUM PRIORITY: Used in {len(locations)} places")
        
        if function_duplicates == 0:
            print("   ✅ No duplicate functions found!")
        
        # Class duplicates
        print(f"\n📋 DUPLICATE CLASSES FOUND:")
        print("-" * 50)
        
        class_duplicates = 0
        for class_hash, locations in self.class_hashes.items():
            if len(locations) > 1:
                class_duplicates += 1
                total_duplicates += len(locations) - 1
                
                print(f"\n🔄 Duplicate class pattern #{class_duplicates} "
                      f"(found in {len(locations)} places):")
                
                locations.sort(key=lambda x: x['file'])
                
                for i, loc in enumerate(locations):
                    prefix = "   ├─" if i < len(locations) - 1 else "   └─"
                    print(f"{prefix} {loc['file']}:{loc['line']} - {loc['class']}")
                
                print(f"      💡 Methods: {', '.join(locations[0]['methods'])}")
        
        if class_duplicates == 0:
            print("   ✅ No duplicate classes found!")
        
        # Import pattern analysis
        print(f"\n📋 COMMON IMPORT PATTERNS:")
        print("-" * 50)
        
        import_similarities = 0
        for pattern_hash, locations in self.import_patterns.items():
            if len(locations) > 2:  # At least 3 files with similar patterns
                import_similarities += 1
                
                print(f"\n🔄 Similar import pattern #{import_similarities} "
                      f"(found in {len(locations)} files):")
                
                # Show files with similar imports
                locations.sort(key=lambda x: x['file'])
                for i, loc in enumerate(locations[:5]):  # Show first 5
                    prefix = "   ├─" if i < min(4, len(locations) - 1) else "   └─"
                    print(f"{prefix} {loc['file']} ({loc['count']} imports)")
                
                if len(locations) > 5:
                    print(f"   ... and {len(locations) - 5} more files")
                
                # Show common imports
                common_imports = set(locations[0]['imports'])
                for loc in locations[1:]:
                    common_imports &= set(loc['imports'])
                
                if common_imports:
                    print(f"      💡 Common imports: {len(common_imports)} shared")
                    if len(common_imports) > 3:
                        print(f"      🚨 Consider creating a common imports module")
        
        if import_similarities == 0:
            print("   ✅ No significant import pattern duplicates found!")
        
        # Summary
        print(f"\n📊 SUMMARY:")
        print("="*50)
        print(f"Total function duplicates: {function_duplicates}")
        print(f"Total class duplicates: {class_duplicates}")
        print(f"Total import similarities: {import_similarities}")
        print(f"Total duplicate instances: {total_duplicates}")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        print("="*50)
        
        if function_duplicates > 0:
            print("1. 🔧 Create base classes or utility functions for duplicate code")
            print("2. 📝 Use the BaseService class template provided")
            print("3. 🧹 Refactor large duplicate functions first (>200 chars)")
        
        if class_duplicates > 0:
            print("4. 🏗️  Consider using inheritance or composition patterns")
            print("5. 🔄 Create abstract base classes for similar functionality")
        
        if import_similarities > 0:
            print("6. 📦 Create common import modules (e.g., common_imports.py)")
            print("7. 🗂️  Group related imports in utility modules")
        
        if total_duplicates == 0:
            print("🎉 Great job! No significant code duplication found!")
        
        return {
            'function_duplicates': function_duplicates,
            'class_duplicates': class_duplicates,
            'import_similarities': import_similarities,
            'total_duplicates': total_duplicates
        }
    
    def generate_refactoring_script(self, output_file: str = "refactor_duplicates.py"):
        """Generate a script to help with refactoring duplicates"""
        script_content = '''#!/usr/bin/env python3
"""Auto-generated refactoring helper script"""

import ast
import re
from pathlib import Path

# TODO: Manual review required for these duplicates:

'''
        
        for func_hash, locations in self.function_hashes.items():
            if len(locations) > 1:
                script_content += f'''
# Duplicate function found in:
'''
                for loc in locations:
                    script_content += f'# - {loc["file"]}:{loc["line"]} - {loc["function"]}\n'
                
                script_content += f'''# Suggested refactoring: Create base function in src/utils/
# def {locations[0]["function"]}_base(...):
#     # Move common logic here
#     pass

'''
        
        with open(output_file, 'w') as f:
            f.write(script_content)
        
        print(f"\n📝 Refactoring script generated: {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Find duplicate code in Python project')
    parser.add_argument('--source', '-s', default='src', 
                       help='Source directory to scan (default: src)')
    parser.add_argument('--output', '-o', 
                       help='Generate refactoring script')
    parser.add_argument('--functions-only', action='store_true',
                       help='Only check for duplicate functions')
    parser.add_argument('--classes-only', action='store_true',
                       help='Only check for duplicate classes')
    
    args = parser.parse_args()
    
    if not Path(args.source).exists():
        print(f"❌ Source directory '{args.source}' not found!")
        sys.exit(1)
    
    finder = DuplicateFinder(args.source)
    
    if not args.classes_only:
        finder.find_duplicate_functions()
    
    if not args.functions_only:
        finder.find_duplicate_classes()
        finder.find_duplicate_imports()
    
    results = finder.report_duplicates()
    
    if args.output:
        finder.generate_refactoring_script(args.output)
    
    # Exit with error code if duplicates found (useful for CI/CD)
    if results['total_duplicates'] > 0:
        print(f"\n⚠️  Found {results['total_duplicates']} duplicate code instances")
        sys.exit(1)
    else:
        print(f"\n✅ No duplicate code found!")
        sys.exit(0)

if __name__ == "__main__":
    main()