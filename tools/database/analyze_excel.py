import pandas as pd

try:
    # Read with proper header row
    df = pd.read_excel(
        "/home/osboxes/workspace/hrms-portal/Inspira-HRMS-BE/shift-masked.xlsx", header=0
    )

    print("📊 Excel File Analysis - shift-masked.xlsx (Corrected)")
    print("=" * 60)

    # The actual column names from row 0
    columns = ["SR_NO", "CLIENT", "EMP_ID", "LOCATION", "DEPARTMENT", "ROLE", "NAME"]

    # Add date columns (May 1-31, 2025)
    for day in range(1, 32):
        columns.append(f"2025-05-{day:02d}")

    # Rename columns properly
    df.columns = columns[: len(df.columns)]

    print(f"Shape: {df.shape[0]} rows × {df.shape[1]} columns")
    print()

    # Remove header row and empty rows
    df_clean = df.dropna(subset=["EMP_ID"]).reset_index(drop=True)
    df_clean = df_clean[df_clean["EMP_ID"] != "EMP. ID"].reset_index(drop=True)

    print("📋 Column Structure:")
    print("1. SR_NO - Serial Number")
    print("2. CLIENT - Client Name")
    print("3. EMP_ID - Employee ID")
    print("4. LOCATION - Work Location")
    print("5. DEPARTMENT - Department")
    print("6. ROLE - Employee Role/Level")
    print("7. NAME - Employee Name")
    print("8-38. 2025-05-01 to 2025-05-31 - Daily shift assignments")
    print()

    print("🔍 Clean Data Preview:")
    preview_cols = [
        "EMP_ID",
        "NAME",
        "LOCATION",
        "DEPARTMENT",
        "2025-05-01",
        "2025-05-02",
        "2025-05-03",
    ]
    print(df_clean.head()[preview_cols].to_string())
    print()

    print(f"👥 Total Employees: {len(df_clean)}")
    print("Employee IDs:", df_clean["EMP_ID"].tolist())
    print()

    print("🏢 Locations:", df_clean["LOCATION"].unique())
    print("🏛️ Departments:", df_clean["DEPARTMENT"].unique())
    print("👔 Roles:", df_clean["ROLE"].unique())
    print()

    # Analyze shift patterns
    date_cols = [col for col in df_clean.columns if col.startswith("2025-05-")]
    all_shifts = []
    for col in date_cols:
        shifts = df_clean[col].dropna().unique()
        all_shifts.extend(shifts)

    unique_shifts = list(set(all_shifts))
    print("📅 Shift Types Found:")
    for shift in sorted(unique_shifts):
        if pd.notna(shift):
            print(f"   - {shift}")

    print()
    print("📊 Sample Employee Schedule:")
    sample_emp = df_clean.iloc[0]
    print(f'Employee: {sample_emp["NAME"]} ({sample_emp["EMP_ID"]})')
    for day in range(1, 8):  # First week
        col = f"2025-05-{day:02d}"
        shift = sample_emp[col] if pd.notna(sample_emp[col]) else "Not Assigned"
        print(f"   May {day:2d}: {shift}")

    # Save clean data for further analysis
    df_clean.to_csv(
        "/home/osboxes/workspace/hrms-portal/Inspira-HRMS-BE/shift_data_analysis.csv", index=False
    )
    print()
    print("✅ Clean data saved to shift_data_analysis.csv")

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback

    traceback.print_exc()
