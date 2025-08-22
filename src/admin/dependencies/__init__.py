"""Admin dependencies module"""

from .auth import get_current_admin_user, require_admin, require_hr_manager_admin

__all__ = [
    "get_current_admin_user",
    "require_admin",
    "require_hr_manager_admin",
]
