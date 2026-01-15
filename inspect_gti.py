import sqlalchemy
from sqlalchemy import create_engine, inspect
from sqlalchemy.types import *
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB

# Connection string provided by user
DATABASE_URL = "postgresql://postgres:admin@localhost:5432/ATS_UAT_Deployed"

def map_type(col_type):
    """Maps SQLAlchemy types to our model conventions"""
    type_name = str(col_type).lower()
    if "uuid" in type_name:
        return "UUID(as_uuid=True)"
    if "varchar" in type_name or "string" in type_name:
        if hasattr(col_type, 'length') and col_type.length:
            return f"String({col_type.length})"
        return "String"
    if "text" in type_name:
        return "Text"
    if "boolean" in type_name:
        return "Boolean"
    if "timestamp" in type_name:
        return "DateTime"
    if "date" in type_name:
        return "Date"
    if "integer" in type_name:
        return "Integer"
    if "numeric" in type_name or "decimal" in type_name:
        return "Numeric"
    if "float" in type_name:
        return "Float"
    if "json" in type_name:
        return "JSON"
    if "array" in type_name:
        return "ARRAY(String)" # Simplified assumption, might need refinement
    return str(col_type)

def map_python_type(col_type, nullable):
    """Maps SQL types to Python types for type hinting"""
    type_str = str(col_type).lower()
    py_type = "str"
    if "uuid" in type_str:
        py_type = "UUID"
    elif "boolean" in type_str:
        py_type = "bool"
    elif "int" in type_str:
        py_type = "int"
    elif "numeric" in type_str or "float" in type_str:
        py_type = "float" # or Decimal
    elif "timestamp" in type_str:
        py_type = "datetime"
    elif "date" in type_str:
        py_type = "date"
    elif "json" in type_str:
        py_type = "dict | list"
    
    if nullable:
        return f"{py_type} | None"
    return py_type

def generate_model():
    try:
        engine = create_engine(DATABASE_URL)
        inspector = inspect(engine)
        
        table_name = "group_term_insurance"
        
        if not inspector.has_table(table_name):
            print(f"Error: Table '{table_name}' not found in database.")
            return

        columns = inspector.get_columns(table_name)
        pk_constraint = inspector.get_pk_constraint(table_name)
        pks = pk_constraint.get('constrained_columns', [])
        
        with open("model_output.py", "w") as f:
            f.write("from datetime import date, datetime\n")
            f.write("from typing import Optional\n")
            f.write("from uuid import UUID\n")
            f.write("\n")
            f.write("from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text, UUID\n")
            f.write("from sqlalchemy.orm import Mapped, mapped_column\n")
            f.write("from src.db.database import Base\n")
            f.write("\n")
            f.write(f"class GroupTermInsurance(Base):\n")
            f.write(f"    __tablename__ = \"{table_name}\"\n")
            f.write("\n")

            for col in columns:
                name = col['name']
                col_type = col['type']
                nullable = col['nullable']
                is_pk = name in pks
                
                # Type mapping
                sa_type = map_type(col_type)
                py_type = map_python_type(col_type, nullable)
                
                # Build mapped_column args
                args = [sa_type]
                if is_pk:
                    args.append("primary_key=True")
                
                # Construct the line
                args_str = ", ".join(args)
                f.write(f"    {name}: Mapped[{py_type}] = mapped_column({args_str})\n")
        
        print("Model generated in model_output.py")

    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    generate_model()
