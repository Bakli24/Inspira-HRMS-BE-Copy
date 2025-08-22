#!/usr/bin/env python3
"""Update old string formatting to f-strings and modern patterns"""

import re
import ast
from pathlib import Path
import argparse
import sys
from typing import List, Tuple, Dict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class StringModernizer:
    def __init__(self, source_dir: str = "src"):
        self.source_dir = Path(source_dir)
        self.updated_files = 0
        self.total_replacements = 0
        self.error_files = []
    
    def backup_file(self, file_path: Path) -> Path:
        """Create a backup of the original file"""
        backup_path = file_path.with_suffix(f"{file_path.suffix}.backup")
        backup_path.write_text(file_path.read_text(encoding='utf-8'), encoding='utf-8')
        return backup_path
    
    def convert_percent_format_simple(self, content: str) -> Tuple[str, int]:
        """Convert simple % formatting to f-strings"""
        replacements = 0
        
        # Pattern: "text %s text" % variable
        pattern1 = r'"([^"]*%s[^"]*)" % \(([^)]+)\)'
        def replace1(match):
            nonlocal replacements
            template = match.group(1)
            args = match.group(2).strip()
            
            # Simple case: single variable
            if ',' not in args and not args.startswith('('):
                new_template = template.replace('%s', f'{{{args}}}')
                replacements += 1
                return f'f"{new_template}"'
            return match.group(0)  # Keep original if complex
        
        content = re.sub(pattern1, replace1, content)
        
        # Pattern: "text %s" % variable (without parentheses)
        pattern2 = r'"([^"]*%s[^"]*)" % ([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*)'
        def replace2(match):
            nonlocal replacements
            template = match.group(1)
            var = match.group(2)
            new_template = template.replace('%s', f'{{{var}}}')
            replacements += 1
            return f'f"{new_template}"'
        
        content = re.sub(pattern2, replace2, content)
        
        return content, replacements
    
    def convert_format_method(self, content: str) -> Tuple[str, int]:
        """Convert .format() method to f-strings"""
        replacements = 0
        
        # Pattern: "text {0} text".format(var)
        pattern1 = r'"([^"]*\{[0-9]*\}[^"]*)".format\(([^)]+)\)'
        def replace1(match):
            nonlocal replacements
            template = match.group(1)
            args = match.group(2).strip()
            
            # Simple case: single argument
            if ',' not in args:
                # Replace {0} or {} with {var}
                new_template = re.sub(r'\{[0-9]*\}', f'{{{args}}}', template)
                replacements += 1
                return f'f"{new_template}"'
            
            # Multiple arguments - more complex conversion needed
            return match.group(0)  # Keep original for now
        
        content = re.sub(pattern1, replace1, content)
        
        return content, replacements
    
    def convert_concatenation_to_fstring(self, content: str) -> Tuple[str, int]:
        """Convert simple string concatenation to f-strings"""
        replacements = 0
        
        # Pattern: "text" + variable + "text"
        pattern = r'"([^"]*)" \+ ([a-zA-Z_][a-zA-Z0-9_]*(?:\.[a-zA-Z_][a-zA-Z0-9_]*)*) \+ "([^"]*)"'
        def replace_concat(match):
            nonlocal replacements
            text1 = match.group(1)
            var = match.group(2)
            text2 = match.group(3)
            replacements += 1
            return f'f"{text1}{{{var}}}{text2}"'
        
        content = re.sub(pattern, replace_concat, content)
        
        return content, replacements
    
    def modernize_other_patterns(self, content: str) -> Tuple[str, int]:
        """Modernize other outdated patterns"""
        replacements = 0
        
        # Replace .has_key() with 'in' operator (Python 2 -> 3)
        old_has_key = r'(\w+)\.has_key\(([^)]+)\)'
        def replace_has_key(match):
            nonlocal replacements
            dict_var = match.group(1)
            key = match.group(2)
            replacements += 1
            return f'{key} in {dict_var}'
        
        content = re.sub(old_has_key, replace_has_key, content)
        
        # Replace string.join() with ''.join() for better performance
        old_string_join = r'string\.join\(([^,]+),\s*([^)]+)\)'
        def replace_string_join(match):
            nonlocal replacements
            seq = match.group(1)
            sep = match.group(2)
            replacements += 1
            return f'{sep}.join({seq})'
        
        content = re.sub(old_string_join, replace_string_join, content)
        
        # Replace old exception syntax
        old_except = r'except\s+(\w+),\s*(\w+):'
        def replace_except(match):
            nonlocal replacements
            exception_type = match.group(1)
            var_name = match.group(2)
            replacements += 1
            return f'except {exception_type} as {var_name}:'
        
        content = re.sub(old_except, replace_except, content)
        
        return content, replacements
    
    def add_missing_type_hints_simple(self, content: str) -> Tuple[str, int]:
        """Add simple type hints where obviously missing"""
        replacements = 0
        
        # Function with obvious return types
        patterns = [
            (r'def (\w+)\([^)]*\) -> None:', 0),  # Already has hints
            (r'def (\w+)\([^)]*\):\s*\n\s*""".*?"""\s*\n\s*return True', 
             r'def \1(self) -> bool:\n    """\2"""\n    return True'),
            (r'def (\w+)\([^)]*\):\s*\n\s*return \d+', 
             r'def \1(self) -> int:\n    return \2'),
            (r'def (\w+)\([^)]*\):\s*\n\s*return ""', 
             r'def \1(self) -> str:\n    return ""'),
        ]
        
        for pattern, replacement in patterns:
            if replacement:
                old_content = content
                content = re.sub(pattern, replacement, content, flags=re.MULTILINE | re.DOTALL)
                if content != old_content:
                    replacements += 1
        
        return content, replacements
    
    def update_file(self, file_path: Path) -> Dict[str, int]:
        """Update string formatting in a single file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            content = original_content
            file_stats = {
                'percent_format': 0,
                'format_method': 0,
                'concatenation': 0,
                'other_patterns': 0,
                'type_hints': 0,
                'total': 0
            }
            
            # Apply all modernization patterns
            content, count1 = self.convert_percent_format_simple(content)
            file_stats['percent_format'] = count1
            
            content, count2 = self.convert_format_method(content)
            file_stats['format_method'] = count2
            
            content, count3 = self.convert_concatenation_to_fstring(content)
            file_stats['concatenation'] = count3
            
            content, count4 = self.modernize_other_patterns(content)
            file_stats['other_patterns'] = count4
            
            content, count5 = self.add_missing_type_hints_simple(content)
            file_stats['type_hints'] = count5
            
            file_stats['total'] = sum([count1, count2, count3, count4, count5])
            
            # Only write if changes were made
            if content != original_content:
                # Validate syntax before writing
                try:
                    ast.parse(content)
                except SyntaxError as e:
                    logger.warning(f"Syntax error after modernization in {file_path}: {e}")
                    return {'total': 0}  # Don't update file if syntax is broken
                
                # Create backup
                self.backup_file(file_path)
                
                # Write updated content
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                self.updated_files += 1
                self.total_replacements += file_stats['total']
                
                logger.info(f"Updated {file_path}: {file_stats['total']} changes")
            
            return file_stats
            
        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")
            self.error_files.append(str(file_path))
            return {'total': 0}
    
    def modernize_codebase(self) -> Dict[str, int]:
        """Modernize all Python files in the source directory"""
        logger.info(f"🔄 Modernizing Python code in {self.source_dir}")
        
        total_stats = {
            'files_processed': 0,
            'files_updated': 0,
            'percent_format': 0,
            'format_method': 0,
            'concatenation': 0,
            'other_patterns': 0,
            'type_hints': 0,
            'total_replacements': 0,
            'errors': 0
        }
        
        py_files = list(self.source_dir.rglob('*.py'))
        logger.info(f"Found {len(py_files)} Python files")
        
        for py_file in py_files:
            total_stats['files_processed'] += 1
            file_stats = self.update_file(py_file)
            
            if file_stats['total'] > 0:
                total_stats['files_updated'] += 1
                for key in ['percent_format', 'format_method', 'concatenation', 
                           'other_patterns', 'type_hints']:
                    total_stats[key] += file_stats.get(key, 0)
                total_stats['total_replacements'] += file_stats['total']
        
        total_stats['errors'] = len(self.error_files)
        
        return total_stats
    
    def generate_report(self, stats: Dict[str, int]):
        """Generate a comprehensive modernization report"""
        print("\n" + "="*80)
        print("🚀 CODE MODERNIZATION REPORT")
        print("="*80)
        
        print(f"\n📊 SUMMARY:")
        print(f"Files processed: {stats['files_processed']}")
        print(f"Files updated: {stats['files_updated']}")
        print(f"Total modernizations: {stats['total_replacements']}")
        print(f"Errors encountered: {stats['errors']}")
        
        if stats['total_replacements'] > 0:
            print(f"\n🔧 MODERNIZATION BREAKDOWN:")
            print(f"  % formatting → f-strings: {stats['percent_format']}")
            print(f"  .format() → f-strings: {stats['format_method']}")
            print(f"  String concatenation → f-strings: {stats['concatenation']}")
            print(f"  Other pattern updates: {stats['other_patterns']}")
            print(f"  Type hints added: {stats['type_hints']}")
        
        if self.error_files:
            print(f"\n❌ FILES WITH ERRORS:")
            for error_file in self.error_files:
                print(f"  - {error_file}")
        
        if stats['files_updated'] > 0:
            print(f"\n✅ RECOMMENDATIONS:")
            print("1. 🧪 Run tests to ensure functionality wasn't broken")
            print("2. 🔍 Review changes in updated files")
            print("3. 🗂️  Delete .backup files if satisfied with changes")
            print("4. 📝 Consider manual review of complex patterns")
            
            print(f"\n🔧 RESTORE BACKUPS (if needed):")
            print("  find . -name '*.py.backup' -exec sh -c 'mv \"$1\" \"${1%.backup}\"' _ {} \\;")
            
            print(f"\n🧹 CLEANUP BACKUPS:")
            print("  find . -name '*.py.backup' -delete")
        else:
            print(f"\n🎉 No modernization needed - code is already up to date!")

def main():
    parser = argparse.ArgumentParser(description='Modernize Python string formatting and patterns')
    parser.add_argument('--source', '-s', default='src', 
                       help='Source directory to modernize (default: src)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be changed without making changes')
    parser.add_argument('--backup', action='store_true', default=True,
                       help='Create backup files (default: True)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Verbose output')
    
    args = parser.parse_args()
    
    if args.verbose:
        logger.setLevel(logging.DEBUG)
    
    if not Path(args.source).exists():
        print(f"❌ Source directory '{args.source}' not found!")
        sys.exit(1)
    
    if args.dry_run:
        print("🔍 DRY RUN MODE - No files will be modified")
    
    modernizer = StringModernizer(args.source)
    
    if not args.dry_run:
        stats = modernizer.modernize_codebase()
        modernizer.generate_report(stats)
        
        if stats['errors'] > 0:
            sys.exit(1)
    else:
        # Dry run - just report what would be changed
        print(f"Would process {len(list(Path(args.source).rglob('*.py')))} Python files")

if __name__ == "__main__":
    main()