#!/usr/bin/env python3
"""
Master seed management script for Inspira HRMS

This script manages all seeding operations for the database.

Usage:
    # Run all seeders
    python seeds/scripts/seed_manager.py --all
    
    # Run specific seeder
    python seeds/scripts/seed_manager.py --seeder countries
    
    # List available seeders
    python seeds/scripts/seed_manager.py --list
    
    # Run with verbose output
    python seeds/scripts/seed_manager.py --all --verbose
"""

import sys
import asyncio
import argparse
from pathlib import Path
from typing import Dict, Any

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from seeds.scripts.base_seeder import SeedManager
from seeds.scripts.countries_seeder import CountriesSeeder


def setup_seeders() -> SeedManager:
    """Setup and register all available seeders"""
    manager = SeedManager()
    
    # Register all seeders here
    manager.add_seeder(CountriesSeeder())
    
    # Future seeders can be added here:
    # manager.add_seeder(LocationsSeeder())
    # manager.add_seeder(GradesSeeder())
    # manager.add_seeder(DepartmentsSeeder())
    # manager.add_seeder(RolesSeeder())
    # manager.add_seeder(PermissionsSeeder())
    
    return manager


def print_summary(results: Dict[str, Dict[str, Any]], verbose: bool = False):
    """Print a summary of seeding results"""
    print("\n" + "="*60)
    print("📈 SEEDING SUMMARY")
    print("="*60)
    
    total_created = 0
    total_skipped = 0
    total_processed = 0
    
    for seeder_name, result in results.items():
        created = result.get('created', 0)
        skipped = result.get('skipped', 0)
        total = result.get('total', 0)
        
        total_created += created
        total_skipped += skipped
        total_processed += total
        
        status_icon = "✅" if created > 0 else "⏭️"
        print(f"{status_icon} {seeder_name:.<20} {created:>3} created, {skipped:>3} skipped, {total:>3} total")
        
        if verbose and result:
            print(f"   Details: {result}")
    
    print("-" * 60)
    print(f"🎯 TOTALS: {total_created} created, {total_skipped} skipped, {total_processed} processed")
    print("="*60)


def list_available_seeders(manager: SeedManager):
    """List all available seeders"""
    print("\n📋 Available Seeders:")
    print("-" * 30)
    for i, seeder in enumerate(manager.seeders, 1):
        print(f"{i:2d}. {seeder.name}")
    print(f"\nTotal: {len(manager.seeders)} seeders available")


async def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description="Inspira HRMS Database Seeding Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python seeds/scripts/seed_manager.py --all                    # Run all seeders
  python seeds/scripts/seed_manager.py --seeder countries       # Run countries seeder only  
  python seeds/scripts/seed_manager.py --list                   # List available seeders
  python seeds/scripts/seed_manager.py --all --verbose          # Run all with detailed output
        """
    )
    
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Run all available seeders")
    group.add_argument("--seeder", type=str, help="Run a specific seeder by name")
    group.add_argument("--list", action="store_true", help="List all available seeders")
    
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose output")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without executing")
    
    args = parser.parse_args()
    
    # Setup seed manager
    manager = setup_seeders()
    
    if args.list:
        list_available_seeders(manager)
        return
    
    if args.dry_run:
        print("🧪 DRY RUN MODE - No changes will be made")
        list_available_seeders(manager)
        if args.all:
            print("\nWould run all seeders listed above")
        elif args.seeder:
            print(f"Would run seeder: {args.seeder}")
        return
    
    try:
        if args.all:
            print("🚀 Running all database seeders...\n")
            results = await manager.run_all()
            print_summary(results, args.verbose)
            
        elif args.seeder:
            print(f"🎯 Running specific seeder: {args.seeder}\n")
            result = await manager.run_seeder(args.seeder)
            results = {args.seeder: result}
            print_summary(results, args.verbose)
    
    except ValueError as e:
        print(f"❌ Error: {e}")
        list_available_seeders(manager)
        sys.exit(1)
    
    except Exception as e:
        print(f"💥 Seeding failed with error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())