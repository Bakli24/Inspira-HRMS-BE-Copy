
import asyncio
import pandas as pd
from datetime import date, datetime
from uuid import uuid4
from unittest.mock import MagicMock

# Mocking parts of the system to test the logic
class EmployeeStatusEnum:
    ACTIVE = "ACTIVE"
    TERMINATED = "TERMINATED"

class GenderEnum:
    MALE = "MALE"
    FEMALE = "FEMALE"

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

def test_export_logic():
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
    gti_map = {emp1_id: [gti1]}
    
    # Replicate logic from group_term_insurance.py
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
        
        nominees = gti_map.get(employee.id, [])
        has_dependant = len(nominees) > 0
        
        # Calculate employee age for Self row
        emp_age = "-"
        if employee.date_of_birth:
            today = date.today()
            emp_age = today.year - employee.date_of_birth.year - ((today.month, today.day) < (employee.date_of_birth.month, employee.date_of_birth.day))

        base_data = {
            "Employee ID": employee.employee_id,
            "Employee Email": employee.email,
            "DOJ": employee.date_joined,
            "Grade": employee.grade.code if employee.grade else "-",
            "Type": "GTL",
            "Employee Status": "InActive" if employee.status == EmployeeStatusEnum.TERMINATED else "Active",
            "Last Working day": employee.termination_date,
            "Added Dependant": has_dependant,
        }

        # 1. Create Self Row
        self_row = base_data.copy()
        self_row.update({
            "Employee name / Dependant name": employee.full_name,
            "Sum Assured": sum_assured,
            "Relation": "Self",
            "Nominee %": "-",
            "Nominee DOB": employee.date_of_birth,
            "Nominee Age": emp_age,
            "Nominee Sex": employee.gender.value if employee.gender else "-",
            "Nominee Mobile": employee.mobile,
            "Nominee Email": employee.email,
        })
        export_data.append(self_row)

        # 2. Create Nominee Rows
        for nominee in nominees:
            nominee_row = base_data.copy()
            nominee_row.update({
                "Employee name / Dependant name": nominee.dependant_name,
                "Sum Assured": 0,
                "Relation": nominee.relation,
                "Nominee %": nominee.nominee_percentage,
                "Nominee DOB": nominee.date_of_birth,
                "Nominee Age": nominee.age,
                "Nominee Sex": nominee.gender,
                "Nominee Mobile": nominee.mobile_no,
                "Nominee Email": nominee.email_id,
            })
            export_data.append(nominee_row)

    df = pd.DataFrame(export_data)
    print("Export DataFrame Columns:")
    print(df.columns.tolist())
    print("\nExport Data (truncated):")
    print(df.head(10))
    
    # Assertions
    assert "Employee name / Dependant name" in df.columns
    assert "Nominee Name" not in df.columns
    assert "Added Dependant" in df.columns
    assert "Relation" in df.columns
    
    # Check EMP001 (has nominee)
    emp1_rows = df[df["Employee ID"] == "EMP001"]
    assert len(emp1_rows) == 2
    assert emp1_rows.iloc[0]["Relation"] == "Self"
    assert emp1_rows.iloc[0]["Sum Assured"] == 500000
    assert emp1_rows.iloc[0]["Added Dependant"] == True
    assert emp1_rows.iloc[0]["Nominee DOB"] == date(1990, 1, 1)
    
    assert emp1_rows.iloc[1]["Relation"] == "Spouse"
    assert emp1_rows.iloc[1]["Sum Assured"] == 0
    assert emp1_rows.iloc[1]["Added Dependant"] == True
    
    # Check EMP002 (no nominee)
    emp2_rows = df[df["Employee ID"] == "EMP002"]
    assert len(emp2_rows) == 1
    assert emp2_rows.iloc[0]["Relation"] == "Self"
    assert emp2_rows.iloc[0]["Sum Assured"] == 1000000
    assert emp2_rows.iloc[0]["Added Dependant"] == False
    
    print("\n✅ Verification passed!")

if __name__ == "__main__":
    test_export_logic()
