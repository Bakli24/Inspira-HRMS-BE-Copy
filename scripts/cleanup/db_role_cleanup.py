#!/usr/bin/env python3
"""
Database Role Cleanup Script for UAT Environment

This script connects directly to the PostgreSQL database to safely remove duplicate role assignments
while preserving admin users.

Usage:
    python scripts/cleanup/db_role_cleanup.py --analyze    # Analyze current situation
    python scripts/cleanup/db_role_cleanup.py --preview    # Preview cleanup actions  
    python scripts/cleanup/db_role_cleanup.py --execute    # Execute cleanup
"""

import argparse
import psycopg2
from datetime import datetime
import logging
from typing import List, Dict, Tuple

# Database connection
DB_URL = "postgresql://postgres:hrms5t6YPg@localhost:5432/InspiraHRDB-UAT"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseRoleCleanup:
    """Direct database role cleanup utility"""
    
    def __init__(self, db_url: str):
        self.db_url = db_url
        self.conn = None
        
    def connect(self):
        """Establish database connection"""
        try:
            self.conn = psycopg2.connect(self.db_url)
            self.conn.autocommit = False
            logger.info("Connected to UAT database")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def disconnect(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            logger.info("Disconnected from database")
    
    def analyze_role_assignments(self) -> Dict:
        """Analyze current role assignment situation"""
        logger.info("Analyzing role assignments...")
        
        cursor = self.conn.cursor()
        
        # Get total assignments
        cursor.execute("""
            SELECT COUNT(*) FROM employee_roles WHERE is_active = true
        """)
        total_assignments = cursor.fetchone()[0]
        
        # Get duplicate assignments (same employee_id + role_id combination)
        cursor.execute("""
            SELECT 
                er.employee_id,
                er.role_id,
                e.email,
                e.first_name,
                e.last_name,
                e.is_admin,
                r.name as role_name,
                COUNT(*) as assignment_count,
                ARRAY_AGG(er.id::text ORDER BY er.assigned_at DESC) as assignment_ids,
                ARRAY_AGG(er.assigned_at ORDER BY er.assigned_at DESC) as assigned_dates
            FROM employee_roles er
            JOIN employees e ON er.employee_id = e.id
            JOIN roles r ON er.role_id = r.id
            WHERE er.is_active = true
            GROUP BY er.employee_id, er.role_id, e.email, e.first_name, e.last_name, e.is_admin, r.name
            HAVING COUNT(*) > 1
            ORDER BY e.email, r.name
        """)
        
        duplicates = cursor.fetchall()
        
        # Get admin users
        cursor.execute("""
            SELECT DISTINCT e.id, e.email, e.first_name, e.last_name
            FROM employees e
            WHERE e.is_active = true 
            AND (e.is_admin = true 
                 OR EXISTS (
                     SELECT 1 FROM employee_roles er 
                     JOIN roles r ON er.role_id = r.id 
                     WHERE er.employee_id = e.id 
                     AND er.is_active = true 
                     AND LOWER(r.name) LIKE '%admin%'
                 ))
            ORDER BY e.email
        """)
        
        admin_users = cursor.fetchall()
        
        cursor.close()
        
        return {
            'total_assignments': total_assignments,
            'duplicate_combinations': len(duplicates),
            'duplicates': duplicates,
            'admin_users': admin_users
        }
    
    def preview_cleanup(self) -> Dict:
        """Preview cleanup actions"""
        logger.info("Previewing cleanup actions...")
        
        analysis = self.analyze_role_assignments()
        admin_user_ids = {str(admin[0]) for admin in analysis['admin_users']}
        
        cleanup_plan = {
            'admin_users_count': len(admin_user_ids),
            'admin_users': [{'email': admin[1], 'name': f"{admin[2]} {admin[3]}"} for admin in analysis['admin_users']],
            'duplicates_to_clean': [],
            'assignments_to_remove': 0,
            'assignments_to_keep': 0,
            'admin_duplicates_preserved': 0
        }
        
        for duplicate in analysis['duplicates']:
            emp_id, role_id, email, first_name, last_name, is_admin, role_name, count, assignment_ids, assigned_dates = duplicate
            
            # Skip admin users
            if str(emp_id) in admin_user_ids:
                cleanup_plan['admin_duplicates_preserved'] += count - 1
                logger.info(f"Preserving duplicates for admin user: {email}")
                continue
            
            # Plan to keep most recent, remove older ones
            to_remove = count - 1
            cleanup_plan['duplicates_to_clean'].append({
                'employee_email': email,
                'employee_name': f"{first_name} {last_name}",
                'role_name': role_name,
                'total_assignments': count,
                'to_remove': to_remove,
                'keeping_most_recent': str(assigned_dates[0])  # Most recent (first in DESC order)
            })
            
            cleanup_plan['assignments_to_remove'] += to_remove
            cleanup_plan['assignments_to_keep'] += 1
        
        return cleanup_plan
    
    def execute_cleanup(self, dry_run: bool = True) -> Dict:
        """Execute the cleanup"""
        if dry_run:
            logger.info("=== DRY RUN MODE - No changes will be made ===")
        else:
            logger.info("=== EXECUTING CLEANUP ===")
        
        analysis = self.analyze_role_assignments()
        admin_user_ids = {str(admin[0]) for admin in analysis['admin_users']}
        
        cursor = self.conn.cursor()
        removed_count = 0
        preserved_count = 0
        
        try:
            for duplicate in analysis['duplicates']:
                emp_id, role_id, email, first_name, last_name, is_admin, role_name, count, assignment_ids, assigned_dates = duplicate
                
                # Skip admin users
                if str(emp_id) in admin_user_ids:
                    logger.info(f"Preserving all {count} assignments for admin user: {email} -> {role_name}")
                    preserved_count += count
                    continue
                
                # Keep most recent (first in DESC order), remove others
                to_keep = assignment_ids[0]  # Most recent assignment ID
                to_remove = assignment_ids[1:]  # Older assignment IDs
                
                logger.info(f"User: {email}, Role: {role_name}")
                logger.info(f"  Keeping: {assigned_dates[0]} (most recent)")
                logger.info(f"  Removing: {len(to_remove)} older assignments")
                
                if not dry_run:
                    # Mark older assignments as inactive
                    for assignment_id in to_remove:
                        cursor.execute("""
                            UPDATE employee_roles 
                            SET is_active = false, 
                                revoked_at = %s,
                                notes = COALESCE(notes, '') || ' - Removed during duplicate cleanup'
                            WHERE id = %s::uuid
                        """, (datetime.utcnow(), assignment_id))
                
                removed_count += len(to_remove)
                preserved_count += 1
            
            if not dry_run:
                self.conn.commit()
                logger.info("Changes committed to database")
            else:
                self.conn.rollback()
                
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error during cleanup: {e}")
            raise
        finally:
            cursor.close()
        
        return {
            'removed_count': removed_count,
            'preserved_count': preserved_count,
            'admin_users_protected': len(admin_user_ids),
            'dry_run': dry_run
        }
    
    def analyze_inactive_roles(self) -> Dict:
        """Analyze inactive role assignments"""
        logger.info("Analyzing inactive role assignments...")
        
        cursor = self.conn.cursor()
        
        # Get inactive assignments (excluding superuser)
        cursor.execute("""
            SELECT 
                COUNT(*) as total_inactive,
                MIN(revoked_at) as oldest_revoked,
                MAX(revoked_at) as newest_revoked
            FROM employee_roles er
            JOIN employees e ON er.employee_id = e.id
            WHERE er.is_active = false
            AND e.email != 'oneinspira.superuser@inspiraenterprise.com'
        """)
        
        inactive_summary = cursor.fetchone()
        
        # Get sample inactive assignments (excluding superuser)
        cursor.execute("""
            SELECT 
                e.email,
                e.first_name,
                e.last_name,
                r.name as role_name,
                er.assigned_at,
                er.revoked_at,
                er.notes
            FROM employee_roles er
            JOIN employees e ON er.employee_id = e.id
            JOIN roles r ON er.role_id = r.id
            WHERE er.is_active = false
            AND e.email != 'oneinspira.superuser@inspiraenterprise.com'
            ORDER BY er.revoked_at DESC
            LIMIT 10
        """)
        
        sample_inactive = cursor.fetchall()
        cursor.close()
        
        return {
            'total_inactive': inactive_summary[0] if inactive_summary else 0,
            'oldest_revoked': inactive_summary[1] if inactive_summary else None,
            'newest_revoked': inactive_summary[2] if inactive_summary else None,
            'sample_inactive': sample_inactive
        }
    
    def cleanup_inactive_roles(self, dry_run: bool = True) -> Dict:
        """Remove inactive role assignments from database"""
        if dry_run:
            logger.info("=== DRY RUN - INACTIVE ROLE CLEANUP ===")
        else:
            logger.info("=== EXECUTING INACTIVE ROLE CLEANUP ===")
        
        cursor = self.conn.cursor()
        
        try:
            # Count inactive assignments before cleanup (excluding superuser)
            cursor.execute("""
                SELECT COUNT(*) 
                FROM employee_roles er
                JOIN employees e ON er.employee_id = e.id
                WHERE er.is_active = false
                AND e.email != 'oneinspira.superuser@inspiraenterprise.com'
            """)
            initial_count = cursor.fetchone()[0]
            
            if initial_count == 0:
                logger.info("No inactive role assignments found")
                return {'deleted_count': 0, 'dry_run': dry_run}
            
            logger.info(f"Found {initial_count} inactive role assignments to remove")
            
            if not dry_run:
                # Delete inactive assignments (excluding superuser)
                cursor.execute("""
                    DELETE FROM employee_roles 
                    WHERE is_active = false 
                    AND employee_id NOT IN (
                        SELECT id FROM employees 
                        WHERE email = 'oneinspira.superuser@inspiraenterprise.com'
                    )
                """)
                deleted_count = cursor.rowcount
                self.conn.commit()
                logger.info(f"Deleted {deleted_count} inactive role assignments")
                logger.info("Preserved all role assignments for superuser: oneinspira.superuser@inspiraenterprise.com")
            else:
                deleted_count = initial_count
                logger.info(f"Would delete {deleted_count} inactive role assignments")
                logger.info("Would preserve all role assignments for superuser: oneinspira.superuser@inspiraenterprise.com")
            
            return {
                'deleted_count': deleted_count,
                'dry_run': dry_run
            }
            
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error during inactive role cleanup: {e}")
            raise
        finally:
            cursor.close()


def main():
    parser = argparse.ArgumentParser(description='Database Role Cleanup Utility')
    parser.add_argument('--analyze', action='store_true', help='Analyze current role assignments')
    parser.add_argument('--preview', action='store_true', help='Preview cleanup actions')
    parser.add_argument('--execute', action='store_true', help='Execute the cleanup')
    parser.add_argument('--cleanup-inactive', action='store_true', help='Remove inactive role assignments from database')
    parser.add_argument('--force', action='store_true', help='Skip confirmation prompt')
    
    args = parser.parse_args()
    
    if not any([args.analyze, args.preview, args.execute, args.cleanup_inactive]):
        parser.print_help()
        return
    
    cleanup = DatabaseRoleCleanup(DB_URL)
    
    try:
        cleanup.connect()
        
        if args.analyze:
            logger.info("=== ANALYZING ROLE ASSIGNMENTS ===")
            analysis = cleanup.analyze_role_assignments()
            
            print(f"\n📊 ROLE ASSIGNMENT ANALYSIS")
            print(f"Total active assignments: {analysis['total_assignments']}")
            print(f"Combinations with duplicates: {analysis['duplicate_combinations']}")
            print(f"Admin users identified: {len(analysis['admin_users'])}")
            
            print(f"\n👥 Admin users (will be preserved):")
            for admin in analysis['admin_users']:
                print(f"  - {admin[1]} ({admin[2]} {admin[3]})")
            
            if analysis['duplicates']:
                print(f"\n🔍 Sample duplicates found:")
                for i, dup in enumerate(analysis['duplicates'][:5]):
                    emp_id, role_id, email, first_name, last_name, is_admin, role_name, count, assignment_ids, assigned_dates = dup
                    print(f"  {i+1}. {email} -> {role_name} ({count} assignments)")
                if len(analysis['duplicates']) > 5:
                    print(f"  ... and {len(analysis['duplicates']) - 5} more")
        
        elif args.preview:
            logger.info("=== PREVIEWING CLEANUP ===")
            plan = cleanup.preview_cleanup()
            
            print(f"\n🔍 CLEANUP PREVIEW")
            print(f"Admin users to preserve: {plan['admin_users_count']}")
            print(f"Duplicate combinations to clean: {len(plan['duplicates_to_clean'])}")
            print(f"Assignments to remove: {plan['assignments_to_remove']}")
            print(f"Assignments to keep: {plan['assignments_to_keep']}")
            print(f"Admin duplicates preserved: {plan['admin_duplicates_preserved']}")
            
            if plan['duplicates_to_clean']:
                print(f"\n🧹 Sample duplicates to clean:")
                for i, item in enumerate(plan['duplicates_to_clean'][:10]):
                    print(f"  {i+1}. {item['employee_email']} -> {item['role_name']} ({item['total_assignments']} → 1)")
                if len(plan['duplicates_to_clean']) > 10:
                    print(f"  ... and {len(plan['duplicates_to_clean']) - 10} more")
        
        elif args.execute:
            logger.info("=== EXECUTING CLEANUP ===")
            print("⚠️  WARNING: This will modify the UAT database!")
            print("⚠️  Admin users and their roles will be preserved.")
            print("⚠️  Only duplicate role assignments will be removed.")
            
            confirm = input("\nAre you sure you want to execute the cleanup? Type 'YES' to confirm: ")
            if confirm != 'YES':
                logger.info("Cleanup cancelled")
                return
            
            result = cleanup.execute_cleanup(dry_run=False)
            
            print(f"\n✅ CLEANUP COMPLETED")
            print(f"Assignments removed: {result['removed_count']}")
            print(f"Assignments preserved: {result['preserved_count']}")
            print(f"Admin users protected: {result['admin_users_protected']}")
        
        elif args.cleanup_inactive:
            # First analyze inactive roles
            logger.info("=== ANALYZING INACTIVE ROLES ===")
            analysis = cleanup.analyze_inactive_roles()
            
            print(f"\n📊 INACTIVE ROLE ANALYSIS")
            print(f"Total inactive assignments: {analysis['total_inactive']}")
            if analysis['total_inactive'] > 0:
                print(f"Oldest revoked: {analysis['oldest_revoked']}")
                print(f"Newest revoked: {analysis['newest_revoked']}")
                
                if analysis['sample_inactive']:
                    print(f"\n🔍 Sample inactive assignments:")
                    for i, inactive in enumerate(analysis['sample_inactive'][:5]):
                        email, first_name, last_name, role_name, assigned_at, revoked_at, notes = inactive
                        print(f"  {i+1}. {email} -> {role_name} (revoked: {revoked_at})")
                    if len(analysis['sample_inactive']) > 5:
                        print(f"  ... and more")
                
                if analysis['total_inactive'] > 0:
                    print(f"\n⚠️  WARNING: This will permanently delete {analysis['total_inactive']} inactive role assignments!")
                    
                    if not args.force:
                        confirm = input(f"\nAre you sure you want to delete all inactive role assignments? Type 'DELETE' to confirm: ")
                        if confirm != 'DELETE':
                            logger.info("Inactive cleanup cancelled")
                            return
                    else:
                        print("⚠️  --force flag used, skipping confirmation prompt")
                    
                    result = cleanup.cleanup_inactive_roles(dry_run=False)
                    
                    print(f"\n✅ INACTIVE CLEANUP COMPLETED")
                    print(f"Inactive assignments deleted: {result['deleted_count']}")
            else:
                print("No inactive role assignments found - nothing to clean up!")
    
    finally:
        cleanup.disconnect()


if __name__ == "__main__":
    main()