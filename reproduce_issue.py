import sys
import os
import asyncio
from fastapi.openapi.utils import get_openapi

# Add the current directory to sys.path
sys.path.append(os.getcwd())

from src.main import app

def generate_schema():
    try:
        schema = get_openapi(
            title=app.title,
            version=app.version,
            openapi_version=app.openapi_version,
            description=app.description,
            routes=app.routes,
        )
        print("Schema generated successfully")
    except Exception as e:
        print(f"Error generating schema: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    generate_schema()
