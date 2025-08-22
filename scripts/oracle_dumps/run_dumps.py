#!/usr/bin/env python3
"""
Oracle Dumps Runner
Executes all Oracle dump scripts in sequence with proper logging.
"""

import argparse
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import List


def setup_logging(debug: bool = False) -> None:
    """Setup logging configuration."""
    log_level = logging.DEBUG if debug else logging.INFO
    log_format = '%(asctime)s - %(levelname)s - %(message)s'
    
    logging.basicConfig(
        level=log_level,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('oracle_dumps.log', mode='a')
        ]
    )


def get_dump_scripts() -> List[Path]:
    """Get list of dump scripts in order."""
    script_dir = Path(__file__).parent
    scripts = [
        script_dir / "01_dump_countries.py",
        script_dir / "02_dump_locations.py", 
        script_dir / "03_dump_departments.py",
        script_dir / "04_dump_grades.py",
        script_dir / "05_dump_legal_employers.py",
        script_dir / "06_dump_projects.py",
        script_dir / "07_dump_employees.py",
        script_dir / "08_update_employee_managers.py",
        script_dir / "09_update_employee_projects.py",
        script_dir / "10_dump_holidays.py",
        script_dir / "11_dump_leave_types.py",
        script_dir / "12_dump_leaves.py"
    ]
    
    return [script for script in scripts if script.exists()]


def run_script(script_path: Path, debug: bool = False) -> bool:
    """Run a single dump script."""
    logger = logging.getLogger(__name__)
    
    logger.info(f"Starting execution of {script_path.name}")
    
    try:
        if debug:
            logger.debug(f"Executing: python {script_path}")
        
        # Get the project root directory (2 levels up from script location)
        project_root = script_path.parent.parent.parent
        
        # Set PYTHONPATH environment variable to include project root
        env = os.environ.copy()
        env['PYTHONPATH'] = str(project_root)
        
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minute timeout
            cwd=str(project_root),  # Set working directory to project root
            env=env  # Pass environment with PYTHONPATH
        )
        
        if debug:
            logger.debug(f"Return code: {result.returncode}")
            if result.stdout:
                logger.debug(f"STDOUT:\n{result.stdout}")
            if result.stderr:
                logger.debug(f"STDERR:\n{result.stderr}")
        
        if result.returncode == 0:
            logger.info(f"Successfully completed {script_path.name}")
            return True
        else:
            logger.error(f"Failed to execute {script_path.name} (exit code: {result.returncode})")
            if result.stderr:
                logger.error(f"Error output: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"Timeout executing {script_path.name}")
        return False
    except Exception as e:
        logger.error(f"Exception executing {script_path.name}: {str(e)}")
        return False


def main():
    """Main function to run all dump scripts."""
    parser = argparse.ArgumentParser(description="Run Oracle dump scripts in sequence")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()
    
    setup_logging(args.debug)
    logger = logging.getLogger(__name__)
    
    logger.info("Starting Oracle dumps execution")
    
    scripts = get_dump_scripts()
    if not scripts:
        logger.error("No dump scripts found")
        sys.exit(1)
    
    logger.info(f"Found {len(scripts)} scripts to execute")
    
    for script in scripts:
        success = run_script(script, args.debug)
        if not success:
            logger.error(f"Stopping execution due to failure in {script.name}")
            sys.exit(1)
    
    logger.info("All Oracle dumps completed successfully")


if __name__ == "__main__":
    main()