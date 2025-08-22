#!/usr/bin/env python3
"""
Script to query employee database and find UUID by employee_id
"""
import psycopg2
import sys

def query_employee(employee_id):
    try:
        # Database connection
        conn = psycopg2.connect(
            host="localhost",
            database="InspiraHRDB-UAT",
            user="postgres",
            password="admin123"
        )
        
        cursor = conn.cursor()
        
        # Query to find employee by employee_id
        query = """
        SELECT id, employee_id, email, first_name, last_name, username
        FROM employees 
        WHERE employee_id = %s 
        LIMIT 1;
        """
        
        cursor.execute(query, (employee_id,))
        result = cursor.fetchone()
        
        if result:
            print("Found employee:")
            print(f"UUID (id): {result[0]}")
            print(f"Employee ID: {result[1]}")
            print(f"Email: {result[2]}")
            print(f"Name: {result[3]} {result[4]}")
            print(f"Username: {result[5]}")
            return result[0]  # Return UUID
        else:
            print(f"No employee found with employee_id: {employee_id}")
            return None
            
    except Exception as e:
        print(f"Database error: {e}")
        return None
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    employee_id = "IEIPL2708"
    if len(sys.argv) > 1:
        employee_id = sys.argv[1]
    
    uuid = query_employee(employee_id)
    if uuid:
        print(f"\nThe correct UUID for employee_id '{employee_id}' is: {uuid}")