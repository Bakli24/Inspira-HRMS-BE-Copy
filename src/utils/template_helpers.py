"""
Template configuration helpers for the HRMS application.
"""
import os
from fastapi.templating import Jinja2Templates


def get_templates_directory():
    """
    Get the correct templates directory path.
    Handles both development and containerized environments.
    """
    templates_dir = "src/admin/templates"
    
    # Check if directory exists at relative path
    if not os.path.exists(templates_dir):
        # Try absolute path from current working directory
        templates_dir = os.path.join(os.getcwd(), "src/admin/templates")
    
    # If still doesn't exist, try creating it
    if not os.path.exists(templates_dir):
        try:
            os.makedirs(templates_dir, exist_ok=True)
            print(f"✅ Created templates directory: {templates_dir}")
        except Exception as e:
            print(f"❌ Failed to create templates directory: {e}")
            # Fallback to relative path
            templates_dir = "src/admin/templates"
    
    return templates_dir


def get_templates():
    """
    Get a configured Jinja2Templates instance.
    """
    templates_dir = get_templates_directory()
    return Jinja2Templates(directory=templates_dir)