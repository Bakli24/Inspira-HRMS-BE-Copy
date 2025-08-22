#!/usr/bin/env python3
"""
Script to truncate comp-off records from both CompOff and CompOffBalance tables.

This script provides options to:
1. Delete all comp-off records from both tables
2. Delete records for a specific employee from both tables
3. Delete records within a date range from both tables
4. Delete expired records only (CompOffBalance only)
5. Delete records by work type (CompOffBalance only)

CAUTION: This will permanently delete data. Use with care!
"""

import os
import sys
from datetime import date, datetime
from typing import Optional

# Add the source directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, and_, or_

from src.core.config import get_settings
from src.models.compoff import CompOff, CompOffBalance


def get_db_session():
    """Create database session"""
    settings = get_settings()
    engine = create_engine(settings.database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionLocal()


def show_current_stats(db):
    """Show current comp-off statistics for both tables"""
    # CompOff table stats
    compoff_total = db.query(CompOff).count()
    
    # CompOffBalance table stats
    balance_total = db.query(CompOffBalance).count()
    balance_active = db.query(CompOffBalance).filter(CompOffBalance.is_active == True).count()
    balance_expired = db.query(CompOffBalance).filter(CompOffBalance.is_expired == True).count()
    
    print(f"\n📊 Current Comp-Off Statistics:")
    print(f"   CompOff (Legacy) Records: {compoff_total}")
    print(f"   CompOffBalance Records: {balance_total}")
    print(f"   Active Balance Records: {balance_active}")
    print(f"   Expired Balance Records: {balance_expired}")
    
    if balance_total > 0:
        # Show balance records by type
        holiday_count = db.query(CompOffBalance).filter(CompOffBalance.was_holiday == True).count()
        weekend_count = db.query(CompOffBalance).filter(CompOffBalance.was_weekend == True).count()
        wo_shift_count = db.query(CompOffBalance).filter(CompOffBalance.was_wo_shift == True).count()
        
        print(f"\n📋 Balance Records by Type:")
        print(f"   Holiday Work: {holiday_count}")
        print(f"   Weekend Work: {weekend_count}")
        print(f"   WO Shift Work: {wo_shift_count}")


def truncate_all_records(db) -> tuple:
    """Delete all comp-off records from both tables"""
    compoff_count = db.query(CompOff).count()
    balance_count = db.query(CompOffBalance).count()
    
    # Delete from both tables
    db.query(CompOff).delete()
    db.query(CompOffBalance).delete()
    db.commit()
    
    return compoff_count, balance_count


def truncate_employee_records(db, employee_id: str) -> tuple:
    """Delete comp-off records for a specific employee from both tables"""
    compoff_count = db.query(CompOff).filter(
        CompOff.employee_id == employee_id
    ).count()
    
    balance_count = db.query(CompOffBalance).filter(
        CompOffBalance.employee_id == employee_id
    ).count()
    
    # Delete from both tables
    db.query(CompOff).filter(CompOff.employee_id == employee_id).delete()
    db.query(CompOffBalance).filter(CompOffBalance.employee_id == employee_id).delete()
    db.commit()
    
    return compoff_count, balance_count


def truncate_date_range(db, start_date: date, end_date: date) -> tuple:
    """Delete comp-off records within a date range from both tables"""
    compoff_count = db.query(CompOff).filter(
        and_(
            CompOff.date >= start_date,
            CompOff.date <= end_date
        )
    ).count()
    
    balance_count = db.query(CompOffBalance).filter(
        and_(
            CompOffBalance.work_date >= start_date,
            CompOffBalance.work_date <= end_date
        )
    ).count()
    
    # Delete from both tables
    db.query(CompOff).filter(
        and_(CompOff.date >= start_date, CompOff.date <= end_date)
    ).delete()
    db.query(CompOffBalance).filter(
        and_(CompOffBalance.work_date >= start_date, CompOffBalance.work_date <= end_date)
    ).delete()
    db.commit()
    
    return compoff_count, balance_count


def truncate_expired_records(db) -> int:
    """Delete only expired comp-off balance records (CompOff table doesn't have expiry)"""
    count = db.query(CompOffBalance).filter(
        or_(
            CompOffBalance.is_expired == True,
            CompOffBalance.expires_on < date.today()
        )
    ).count()
    
    db.query(CompOffBalance).filter(
        or_(
            CompOffBalance.is_expired == True,
            CompOffBalance.expires_on < date.today()
        )
    ).delete()
    db.commit()
    return count


def truncate_by_type(db, work_type: str) -> int:
    """Delete records by work type (holiday, weekend, wo_shift)"""
    filter_condition = None
    
    if work_type.lower() == 'holiday':
        filter_condition = CompOffBalance.was_holiday == True
    elif work_type.lower() == 'weekend':
        filter_condition = CompOffBalance.was_weekend == True
    elif work_type.lower() == 'wo_shift':
        filter_condition = CompOffBalance.was_wo_shift == True
    else:
        raise ValueError("Invalid work type. Use: holiday, weekend, or wo_shift")
    
    count = db.query(CompOffBalance).filter(filter_condition).count()
    db.query(CompOffBalance).filter(filter_condition).delete()
    db.commit()
    return count


def main():
    """Main function with interactive menu"""
    print("🗑️  Comp-Off Records Truncation Script")
    print("=" * 50)
    
    db = get_db_session()
    
    try:
        # Show current statistics
        show_current_stats(db)
        
        print(f"\n🔴 WARNING: This will permanently delete data!")
        print("Choose an option:")
        print("1. Delete ALL comp-off records")
        print("2. Delete records for specific employee")
        print("3. Delete records in date range")
        print("4. Delete expired records only")
        print("5. Delete records by work type")
        print("0. Cancel and exit")
        
        choice = input("\nEnter your choice (0-5): ").strip()
        
        if choice == '0':
            print("❌ Operation cancelled.")
            return
            
        elif choice == '1':
            confirm = input("⚠️  Delete ALL records from both tables? Type 'YES' to confirm: ")
            if confirm == 'YES':
                compoff_count, balance_count = truncate_all_records(db)
                print(f"✅ Deleted {compoff_count} CompOff records and {balance_count} CompOffBalance records.")
            else:
                print("❌ Operation cancelled.")
                
        elif choice == '2':
            employee_id = input("Enter employee ID: ").strip()
            if not employee_id:
                print("❌ Invalid employee ID.")
                return
                
            confirm = input(f"⚠️  Delete all records for employee {employee_id}? Type 'YES' to confirm: ")
            if confirm == 'YES':
                compoff_count, balance_count = truncate_employee_records(db, employee_id)
                print(f"✅ Deleted {compoff_count} CompOff and {balance_count} CompOffBalance records for employee {employee_id}.")
            else:
                print("❌ Operation cancelled.")
                
        elif choice == '3':
            start_str = input("Enter start date (YYYY-MM-DD): ").strip()
            end_str = input("Enter end date (YYYY-MM-DD): ").strip()
            
            try:
                start_date = datetime.strptime(start_str, '%Y-%m-%d').date()
                end_date = datetime.strptime(end_str, '%Y-%m-%d').date()
            except ValueError:
                print("❌ Invalid date format. Use YYYY-MM-DD.")
                return
                
            confirm = input(f"⚠️  Delete records from {start_date} to {end_date}? Type 'YES' to confirm: ")
            if confirm == 'YES':
                compoff_count, balance_count = truncate_date_range(db, start_date, end_date)
                print(f"✅ Deleted {compoff_count} CompOff and {balance_count} CompOffBalance records in date range.")
            else:
                print("❌ Operation cancelled.")
                
        elif choice == '4':
            confirm = input("⚠️  Delete all expired records? Type 'YES' to confirm: ")
            if confirm == 'YES':
                count = truncate_expired_records(db)
                print(f"✅ Deleted {count} expired comp-off records.")
            else:
                print("❌ Operation cancelled.")
                
        elif choice == '5':
            print("Work types:")
            print("- holiday: Records from holiday work")
            print("- weekend: Records from weekend work") 
            print("- wo_shift: Records from WO shift work")
            
            work_type = input("Enter work type: ").strip()
            
            try:
                confirm = input(f"⚠️  Delete all {work_type} records? Type 'YES' to confirm: ")
                if confirm == 'YES':
                    count = truncate_by_type(db, work_type)
                    print(f"✅ Deleted {count} {work_type} comp-off records.")
                else:
                    print("❌ Operation cancelled.")
            except ValueError as e:
                print(f"❌ Error: {e}")
                
        else:
            print("❌ Invalid choice.")
            
        # Show final statistics
        print(f"\n📊 Final Statistics:")
        show_current_stats(db)
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    main()