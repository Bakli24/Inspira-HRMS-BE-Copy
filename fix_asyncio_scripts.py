#!/usr/bin/env python3
"""
Quick script to fix asyncio cleanup issues in Oracle dump scripts
"""

import os
import re
from pathlib import Path

# List of scripts that need fixing
scripts_to_fix = [
    "scripts/oracle_dumps/03_dump_departments.py",
    "scripts/oracle_dumps/04_dump_grades.py", 
    "scripts/oracle_dumps/05_dump_legal_employers.py",
    "scripts/oracle_dumps/06_dump_projects_optimized.py",
    "scripts/oracle_dumps/07_dump_employees.py",
    "scripts/oracle_dumps/08_update_employee_managers.py",
    "scripts/oracle_dumps/09_update_employee_projects.py"
]

asyncio_fix_template = '''if __name__ == "__main__":
    import sys
    import platform
    
    # Windows-specific fix for asyncio cleanup issues
    if platform.system() == 'Windows':
        # Set event loop policy to avoid ProactorEventLoop issues
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        # Use explicit loop management for better control
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(main())
        finally:
            # Proper cleanup to avoid access violations
            try:
                # Cancel all remaining tasks
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                
                # Wait for tasks to be cancelled
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                    
                # Close the loop properly
                loop.run_until_complete(loop.shutdown_asyncgens())
                loop.run_until_complete(loop.shutdown_default_executor())
            except Exception:
                # Ignore cleanup errors
                pass
            finally:
                loop.close()
                
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)'''

def fix_script(script_path):
    """Fix asyncio issues in a script"""
    print(f"Processing {script_path}...")
    
    with open(script_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Look for the main execution pattern
    patterns = [
        r'if __name__ == "__main__":\s*\n\s*asyncio\.run\(main\(\)\)',
        r'if __name__ == "__main__":\s*\n.*?asyncio\.run\(.*?\)',
    ]
    
    found_match = False
    for pattern in patterns:
        if re.search(pattern, content, re.DOTALL):
            # Replace with our fixed version
            new_content = re.sub(pattern, asyncio_fix_template, content, flags=re.DOTALL)
            
            if new_content != content:
                # Write back to file
                with open(script_path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                print(f"✓ Fixed {script_path}")
                found_match = True
                break
    
    if not found_match:
        print(f"⚠ Could not find asyncio.run pattern in {script_path}")
        # Show the end of the file for manual inspection
        lines = content.split('\n')
        print("Last 10 lines:")
        for i, line in enumerate(lines[-10:], len(lines) - 9):
            print(f"  {i}: {line}")
        print()

def main():
    """Fix all scripts"""
    print("Fixing asyncio cleanup issues in Oracle dump scripts...")
    
    for script_path in scripts_to_fix:
        if os.path.exists(script_path):
            fix_script(script_path)
        else:
            print(f"❌ Script not found: {script_path}")
    
    print("Done!")

if __name__ == "__main__":
    main()