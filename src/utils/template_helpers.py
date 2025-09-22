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
    # Try multiple possible paths in order of preference
    possible_paths = [
        "src/admin/templates",  # Relative path (development)
        os.path.join(os.getcwd(), "src/admin/templates"),  # Absolute from cwd
        "/app/src/admin/templates",  # Docker container absolute path
        os.path.abspath("src/admin/templates"),  # Absolute version of relative path
    ]

    # Find first existing path
    for templates_dir in possible_paths:
        if os.path.exists(templates_dir) and os.path.isdir(templates_dir):
            print(f"✅ Using templates directory: {templates_dir}")
            return templates_dir

    # If no existing path found, try to create the first one
    templates_dir = possible_paths[0]
    try:
        os.makedirs(templates_dir, exist_ok=True)
        print(f"✅ Created templates directory: {templates_dir}")
        return templates_dir
    except Exception as e:
        print(f"❌ Failed to create templates directory: {e}")
        # Return the first path as fallback
        return templates_dir


def get_templates():
    """
    Get a configured Jinja2Templates instance.
    """
    templates_dir = get_templates_directory()
    return Jinja2Templates(directory=templates_dir)