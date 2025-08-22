# Shift Setup Script

This script creates default shift definitions for the HRMS system, providing comprehensive shift scheduling capabilities for workforce management.

## ⏰ Overview

The `setup_shifts.py` script:
- Creates 12 default shift definitions covering various work patterns
- Configures shift timing, duration, and break periods
- Assigns color codes for visual identification
- Sets up special shift codes for roster management
- Automatically assigns default shift to admin user

## 📋 Default Shifts Created

### 🌅 Regular Shifts (4 shifts)
| Shift Name | Code | Time | Duration | Color | Description |
|------------|------|------|----------|-------|-------------|
| **Morning** | `Morning` | 06:00 - 15:00 | 9h | 🟠 Orange | Early morning shift |
| **General** ⭐ | `General` | 09:00 - 18:00 | 9h | 🟢 Green | Standard business hours (Default) |
| **Noon** | `Noon` | 12:00 - 21:00 | 9h | 🔵 Blue | Noon to evening shift |
| **Afternoon** | `Afternoon` | 14:00 - 23:00 | 9h | 🟣 Purple | Afternoon to late night |

### 🌙 Night Shifts (2 shifts)
| Shift Name | Code | Time | Duration | Color | Description |
|------------|------|------|----------|-------|-------------|
| **Evening** | `Evening` | 18:00 - 03:00+1 | 9h | 🟠 Deep Orange | Evening to early morning (overnight) |
| **Night** | `Night` | 21:00 - 06:00+1 | 9h | 🔘 Blue Grey | Night to morning (overnight) |

### 🔄 Flexible Shifts (1 shift)
| Shift Name | Code | Time | Duration | Color | Description |
|------------|------|------|----------|-------|-------------|
| **Flexible** | `Flexible` | 09:00 - 17:00 | 8h | 🟦 Cyan | Flexible working hours |

### ⏲️ Part-Time Shifts (2 shifts)  
| Shift Name | Code | Time | Duration | Color | Description |
|------------|------|------|----------|-------|-------------|
| **Part Time Morning** | `PT-Morning` | 09:00 - 13:00 | 4h | 🟢 Light Green | Morning part-time |
| **Part Time Evening** | `PT-Evening` | 14:00 - 18:00 | 4h | 🟡 Yellow | Evening part-time |

### 🚫 Off/Special Shifts (3 shifts)
| Shift Name | Code | Time | Duration | Color | Description |
|------------|------|------|----------|-------|-------------|
| **Work Off** | `WO` | N/A | 0h | ⚫ Grey | Day off / Rest day |
| **Holiday** | `Holiday` | N/A | 0h | 🔴 Red | Public holiday |
| **Compensatory Off** | `Comp OFF` | N/A | 0h | 🟤 Brown | Compensation leave |

⭐ = Default shift assigned to new employees

## 🔧 Usage

### Prerequisites
- PostgreSQL database running and accessible
- HRMS database (`InspiraHRDB`) created and migrated
- Docker container `inspira-hrms-db` running

### Running the Script

```bash
# Make the script executable
chmod +x scripts/setup_shifts.py

# Run the script
python3 scripts/setup_shifts.py
```

### Script Behavior
- **Idempotent**: Safe to run multiple times
- **Incremental**: Only creates missing shifts  
- **Verification**: Provides detailed verification of setup
- **Error Handling**: Comprehensive error checking and reporting
- **Admin Assignment**: Automatically assigns default shift to admin user

## 📊 Shift Configuration Details

### Break Configuration
- **Regular/Night Shifts**: 60 minutes break + 60 minutes meal break
- **Flexible Shifts**: 60 minutes break + 60 minutes meal break  
- **Part-Time Shifts**: 15 minutes break (no meal break)
- **Off Shifts**: No breaks

### Overnight Shifts
Two shifts cross midnight and are marked as `is_overnight = true`:
- **Evening**: 18:00 → 03:00 (next day)
- **Night**: 21:00 → 06:00 (next day)

### Color Coding System
Each shift has a unique color code for visual identification in UI:
- **Green** (#4CAF50): General/Standard shifts
- **Orange** (#FF9800): Morning shifts  
- **Blue** (#2196F3): Noon/Afternoon shifts
- **Purple** (#9C27B0): Late shifts
- **Red/Orange** (#FF5722): Night shifts
- **Grey** (#9E9E9E): Off days
- **Cyan/Yellow**: Flexible/Part-time shifts

## 🚀 Script Output Example

```
============================================================
⏰ HRMS Shift Setup
============================================================

📋 Step 1: Checking Existing Shifts
----------------------------------------
📝 No shifts found, will create default shifts

📋 Step 2: Creating Default Shift Definitions
----------------------------------------
✅ Created 12 default shift definitions

📋 Created Shift Categories:
   📁 REGULAR:
      - Morning (Morning): 06:00:00-15:00:00 [9.0h]
      - General (General): 09:00:00-18:00:00 [9.0h]
      - Noon (Noon): 12:00:00-21:00:00 [9.0h]
      - Afternoon (Afternoon): 14:00:00-23:00:00 [9.0h]
   📁 NIGHT:
      - Evening (Evening): 18:00:00-03:00:00 [9.0h]
      - Night (Night): 21:00:00-06:00:00 [9.0h]
   📁 FLEXIBLE:
      - Flexible (Flexible): 09:00:00-17:00:00 [8.0h]
   📁 PART_TIME:
      - Part Time Morning (PT-Morning): 09:00:00-13:00:00 [4.0h]
      - Part Time Evening (PT-Evening): 14:00:00-18:00:00 [4.0h]
   📁 OFF:
      - Work Off (WO): N/A [No work]
      - Holiday (Holiday): N/A [No work]
      - Compensatory Off (Comp OFF): N/A [No work]

📋 Step 3: Verifying Shift Setup
----------------------------------------
✅ Default Shift: General (General) - 09:00:00 to 18:00:00 (9h)
✅ Overnight Shifts: Evening, Night
📊 Total Active Shifts: 12

📋 Step 4: Assigning Default Shift to Admin User
----------------------------------------
✅ Default shift assigned to admin user

============================================================
⏰ 🎉 Setup Complete!
============================================================
```

## 🛠️ Database Tables

The script creates and populates:

### `shifts` table
Contains shift definitions with:
- **Basic Info**: name, code, description
- **Timing**: start_time, end_time, duration_hours, is_overnight
- **Configuration**: break_duration_minutes, meal_break_duration_minutes
- **Visual**: color_code for UI display
- **Status**: is_active, is_default flags
- **Type**: shift_type (REGULAR, NIGHT, FLEXIBLE, PART_TIME, OFF)

### `employee_shift_mappings` table
Links employees to their assigned shifts:
- **Assignment**: employee_id → shift_id
- **Timing**: effective_from, effective_to dates
- **Status**: is_active, is_permanent flags
- **Audit**: assigned_by_id, notes

## 🔍 Verification Queries

After running the script, you can verify the setup:

```sql
-- Check all shifts by type
SELECT shift_type, COUNT(*) as count 
FROM shifts 
GROUP BY shift_type 
ORDER BY shift_type;

-- Check default shift
SELECT name, code, start_time, end_time 
FROM shifts 
WHERE is_default = true;

-- Check overnight shifts
SELECT name, code, start_time, end_time 
FROM shifts 
WHERE is_overnight = true;

-- Check admin user shift assignment
SELECT e.email, s.name as shift_name, s.code, esm.effective_from
FROM employees e
JOIN employee_shift_mappings esm ON e.id = esm.employee_id
JOIN shifts s ON esm.shift_id = s.id
WHERE e.email = 'hrms.admin@inspiraenterprise.com';
```

## 🎯 Use Cases

### Roster Management
- Use shift codes (`Morning`, `General`, `WO`, etc.) in roster uploads
- Schedule employees across different shift patterns
- Handle overnight shifts automatically

### Employee Scheduling
- Assign default shifts to new employees
- Support flexible and part-time work arrangements
- Manage shift rotations and changes

### Attendance Tracking
- Track punches against assigned shifts
- Calculate overtime based on shift duration
- Handle overnight shift timing complexities

### Reporting
- Generate shift-wise attendance reports
- Analyze workforce distribution across shifts
- Color-coded visual displays in UI

## ⚙️ Customization

To customize the shifts:

1. **Modify Shift Data**: Edit the `shifts_data` array in the script
2. **Add New Shift Types**: Define new shift types in `shift_type` field
3. **Adjust Break Times**: Modify `break_duration_minutes` and `meal_break_duration_minutes`
4. **Change Colors**: Update `color_code` values (hex format)
5. **Set Different Default**: Change `is_default` flag on desired shift

### Example: Adding Custom Shift

```python
{
    "name": "Split Shift",
    "code": "Split",
    "description": "Split shift (9-1 PM, 5-9 PM)", 
    "start_time": "09:00:00",
    "end_time": "21:00:00",
    "duration_hours": 8.0,  # Excluding 4-hour break
    "is_overnight": False,
    "is_active": True,
    "is_default": False,
    "shift_type": "SPLIT",
    "color_code": "#E91E63",  # Pink
    "break_duration_minutes": 240,  # 4-hour split
    "meal_break_duration_minutes": 0
}
```

## 🚨 Important Notes

1. **Overnight Shifts**: Properly handled with `is_overnight` flag
2. **Default Shift**: Only one shift should have `is_default = true`
3. **Unique Codes**: Shift codes must be unique across the system
4. **Time Format**: Uses 24-hour format (HH:MM:SS)
5. **Color Codes**: Must be valid hex color codes (#RRGGBB)

## 🔗 Related Scripts

- `setup_roles_permissions.py` - Sets up roles and permissions
- `create_admin_from_vault.py` - Creates admin user with vault credentials
- `setup_dev_environment.py` - Full development environment setup

## 🎪 Integration Points

The shift system integrates with:
- **Employee Management**: Shift assignments via `employee_shift_mappings`
- **Roster Management**: Shift codes used in roster entries
- **Attendance System**: Punch records linked to shift mappings
- **Reporting System**: Shift-based analytics and reports

## 📈 Scalability

The shift system supports:
- **Unlimited Shifts**: Add as many custom shifts as needed
- **Complex Patterns**: Support for split shifts, rotating schedules
- **Time Zones**: Timezone field available in employee mappings
- **Historical Data**: Effective date ranges for shift changes
- **Audit Trail**: Complete audit trail of shift assignments

This comprehensive shift setup provides the foundation for flexible workforce scheduling in your HRMS system! 🚀