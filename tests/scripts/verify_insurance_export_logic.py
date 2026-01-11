
import asyncio
import pandas as pd
from datetime import date, datetime
from uuid import uuid4
from unittest.mock import MagicMock

# Mocking parts of the system to test the logic
class EmployeeStatusEnum:
    ACTIVE = "ACTIVE"
    TERMINATED = "TERMINATED"

class MockGrade:
    def __init__(self, code):
        self.code = code

class MockEmployee:
    def __init__(self, id, employee_id, first_name, last_name, email, date_joined, grade_code, status=EmployeeStatusEnum.ACTIVE, dob=None, gender=None, mobile=None):
        self.id = id
        self.employee_id = employee_id
        self.first_name = first_name
        self.last_name = last_name
        self.full_name = f"{first_name} {last_name}"
        self.email = email
        self.date_joined = date_joined
        self.grade = MockGrade(grade_code) if grade_code else None
        self.status = status
        self.termination_date = None
        self.date_of_birth = dob
        self.gender = MagicMock(value=gender) if gender else None
        self.mobile = mobile

class MockBenefit:
    def __init__(self, grade, amount, min_grade=None, max_grade=None):
        self.grade = grade
        self.amount = amount
        self.min_grade_code = min_grade
        self.max_grade_code = max_grade

class MockGTI:
    def __init__(self, emp_id, dependant_name, relation, percentage, dob, age, gender, mobile_no, email_id):
        self.emp_id = emp_id
        self.dependant_name = dependant_name
        self.relation = relation
        self.nominee_percentage = percentage
        self.date_of_birth = dob
        self.age = age
        self.gender = gender
        self.mobile_no = mobile_no
        self.email_id = email_id

def run_test(policy_type):
    print(f"\n--- Testing Policy Type: {policy_type} ---")
    # Setup test data
    emp1_id = uuid4()
    emp1 = MockEmployee(emp1_id, "EMP001", "John", "Doe", "john@example.com", date(2023, 1, 1), "M1", dob=date(1990, 1, 1), gender="MALE", mobile="1234567890")
    
    emp2_id = uuid4()
    emp2 = MockEmployee(emp2_id, "EMP002", "Jane", "Smith", "jane@example.com", date(2023, 2, 1), "M2", dob=date(1995, 5, 15), gender="FEMALE", mobile="9876543210")
    
    employees = [emp1, emp2]
    
    benefits = [
        MockBenefit("M1", 500000),
        MockBenefit(None, 1000000, "M2", "M5")
    ]
    
    gti1 = MockGTI(emp1_id, "Mary Doe", "Spouse", 100, date(1992, 3, 4), 31, "FEMALE", "1112223333", "mary@example.com")
    object_map = {emp1_id: [gti1]}
    
    export_data = []
    
    for employee in employees:
        # Calculate Sum Assured
        sum_assured = 0
        if employee.grade:
            grade_code = employee.grade.code
            for benefit in benefits:
                if benefit.grade == grade_code:
                    sum_assured = benefit.amount
                    break
                if benefit.min_grade_code and benefit.max_grade_code:
                    if benefit.min_grade_code <= grade_code <= benefit.max_grade_code:
                        sum_assured = benefit.amount
                        break
        
        nominees = object_map.get(employee.id, [])
        has_dependant = len(nominees) > 0
        
        # Calculate employee age for Self row
        emp_age = "-"
        if employee.date_of_birth:
            today = date.today()
            emp_age = today.year - employee.date_of_birth.year - ((today.month, today.day) < (employee.date_of_birth.month, employee.date_of_birth.day))

        # Base attributes common to mapping
        emp_status = "InActive" if employee.status == "TERMINATED" else "Active"
        
        # 1. Create Self Row
        export_data.append({
            "Employee ID": employee.employee_id,
            "Employee name / Dependant name": employee.full_name,
            "Employee/ Dependant": "Employee",
            "Relation": "Self",
            "Nominee DOB": employee.date_of_birth.strftime("%d-%m-%Y") if employee.date_of_birth else "-",
            "Nominee Age": emp_age,
            "Nominee Sex": employee.gender.value if employee.gender else "-",
            "DOJ": employee.date_joined.strftime("%d-%m-%Y") if employee.date_joined else "-",
            "Employee Email": employee.email,
            "Nominee Email": employee.email,
            "Grade": employee.grade.code if employee.grade else "-",
            "Nominee Mobile": employee.mobile,
            "Sum Assured": sum_assured,
            "Nominee Percentage": "-",
            "Added Dependant": has_dependant,
            "Type": policy_type,
            "Employee Status": emp_status,
            "Last Working day": employee.termination_date.strftime("%d-%m-%Y") if employee.termination_date else "-",
        })

        # 2. Create Nominee Rows
        for nominee in nominees:
            export_data.append({
                "Employee ID": employee.employee_id,
                "Employee name / Dependant name": nominee.dependant_name,
                "Employee/ Dependant": "Dependent",
                "Relation": nominee.relation,
                "Nominee DOB": nominee.date_of_birth.strftime("%d-%m-%Y") if nominee.date_of_birth else "-",
                "Nominee Age": nominee.age,
                "Nominee Sex": nominee.gender,
                "DOJ": employee.date_joined.strftime("%d-%m-%Y") if employee.date_joined else "-",
                "Employee Email": employee.email,
                "Nominee Email": nominee.email_id,
                "Grade": employee.grade.code if employee.grade else "-",
                "Nominee Mobile": nominee.mobile_no,
                "Sum Assured": 0,
                "Nominee Percentage": nominee.nominee_percentage if policy_type == "GTL" else "-",
                "Added Dependant": True,
                "Type": policy_type,
                "Employee Status": emp_status,
                "Last Working day": employee.termination_date.strftime("%d-%m-%Y") if employee.termination_date else "-",
            })

    df = pd.DataFrame(export_data)
    
    # Assertions
    if policy_type == "GTL":
        expected_columns = [
            "Employee ID", "Employee name / Dependant name", "Employee/ Dependant", "Relation",
            "Nominee DOB", "Nominee Age", "Nominee Sex", "DOJ", "Employee Email", "Nominee Email",
            "Grade", "Nominee Mobile", "Sum Assured", "Nominee Percentage", "Added Dependant",
            "Type", "Employee Status", "Last Working day"
        ]
    else:
        expected_columns = [
            "Employee ID", "Employee name / Dependant name", "Employee/ Dependant", "Relation",
            "Nominee DOB", "Nominee Age", "Nominee Sex", "DOJ", "Employee Email", "Nominee Email",
            "Grade", "Nominee Mobile", "Sum Assured", "Added Dependant",
            "Type", "Employee Status", "Last Working day"
        ]
    
    assert list(df.columns) == expected_columns
    
    # Check EMP001 (has nominee)
    emp1_rows = df[df["Employee ID"] == "EMP001"]
    assert len(emp1_rows) == 2
    
    # Self Row
    assert emp1_rows.iloc[0]["Employee/ Dependant"] == "Employee"
    assert emp1_rows.iloc[0]["Relation"] == "Self"
    assert emp1_rows.iloc[0]["Nominee DOB"] == "01-01-1990"
    assert emp1_rows.iloc[0]["Nominee Sex"] == "MALE"
    assert emp1_rows.iloc[0]["Added Dependant"] == True
    assert emp1_rows.iloc[0]["Type"] == policy_type
    
    # Nominee Row
    assert emp1_rows.iloc[1]["Employee/ Dependant"] == "Dependent"
    assert emp1_rows.iloc[1]["Relation"] == "Spouse"
    assert emp1_rows.iloc[1]["Nominee DOB"] == "04-03-1992"
    assert emp1_rows.iloc[1]["Sum Assured"] == 0
    assert emp1_rows.iloc[1]["Added Dependant"] == True
    if policy_type == "GTL":
        assert emp1_rows.iloc[1]["Nominee Percentage"] == 100

if __name__ == "__main__":
    run_test("GTL")
    run_test("GMC")
    print("\n✅ Verification passed for both GTL and GMC!")
