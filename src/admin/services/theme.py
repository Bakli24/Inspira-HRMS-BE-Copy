"""Theme management service for admin portal"""

from typing import Literal, Optional

from fastapi import Request, Response

ThemeMode = Literal["light", "dark", "auto"]

THEME_COOKIE_NAME = "admin_theme"
DEFAULT_THEME = "light"


def get_current_theme(request: Request) -> ThemeMode:
    """Get current theme from cookie or default"""
    theme = request.cookies.get(THEME_COOKIE_NAME, DEFAULT_THEME)
    if theme not in ["light", "dark", "auto"]:
        theme = DEFAULT_THEME
    return theme


def set_theme(response: Response, theme: ThemeMode) -> None:
    """Set theme preference in cookie"""
    response.set_cookie(
        key=THEME_COOKIE_NAME,
        value=theme,
        max_age=365 * 24 * 60 * 60,  # 1 year
        httponly=True,
        samesite="lax",
    )


def get_theme_config(theme: ThemeMode) -> dict:
    """Get theme configuration for templates"""
    themes = {
        "light": {
            "name": "light",
            "primary_color": "#007bff",
            "background": "#ffffff",
            "surface": "#f8f9fa",
            "text_primary": "#212529",
            "text_secondary": "#6c757d",
            "border_color": "#dee2e6",
            "sidebar_bg": "#2c3e50",
            "sidebar_text": "#ecf0f1",
        },
        "dark": {
            "name": "dark",
            "primary_color": "#0d6efd",
            "background": "#1a1d23",
            "surface": "#212529",
            "text_primary": "#f8f9fa",
            "text_secondary": "#adb5bd",
            "border_color": "#495057",
            "sidebar_bg": "#0d1117",
            "sidebar_text": "#f0f6fc",
        },
        "auto": {
            "name": "auto",
            # Auto theme will use system preference via CSS media queries
        },
    }
    return themes.get(theme, themes[DEFAULT_THEME])
