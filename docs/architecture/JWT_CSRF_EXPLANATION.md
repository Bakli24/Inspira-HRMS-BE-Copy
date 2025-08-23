# JWT Authentication & CSRF Protection - Best Practices Guide

## Executive Summary
**You DON'T need CSRF protection with JWT tokens stored in localStorage/sessionStorage and sent via Authorization headers.**

## Why JWT + Authorization Header = No CSRF Needed

### How CSRF Attacks Work
1. Attacker creates malicious site with a form/request to your API
2. User visits malicious site while logged into your app
3. Browser **automatically** includes credentials (cookies, basic auth)
4. Your API processes the request thinking it's legitimate

### Why JWT in Headers is Safe
```javascript
// CSRF attack CANNOT do this:
fetch('https://your-api.com/api/transfer', {
  headers: {
    'Authorization': 'Bearer eyJhbGc...'  // ❌ CSRF can't set custom headers
  }
});

// CSRF attack CAN do this:
fetch('https://your-api.com/api/transfer', {
  credentials: 'include'  // ✅ Includes cookies automatically
});
```

## Industry Standards Comparison

| Company/Service | Auth Method | CSRF Protection | Why |
|----------------|-------------|-----------------|-----|
| **GitHub API** | Token in header | ❌ No | Tokens in Authorization header |
| **Stripe API** | Bearer token | ❌ No | API keys in headers |
| **AWS API** | Signature headers | ❌ No | Custom headers with signatures |
| **Google API** | OAuth2 Bearer | ❌ No | Bearer tokens in headers |
| **Twitter/X** | OAuth2 | ❌ No | Tokens in headers |
| **Traditional Rails/Django** | Session cookies | ✅ Yes | Cookies sent automatically |

## Your Current Setup Analysis

### ✅ What You're Doing Right:
```python
# Your auth dependency expects JWT in Authorization header
security = HTTPBearer()  # Good!

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_session),
):
    # Reads from Authorization: Bearer <token>
    payload = verify_token(credentials.credentials)
```

### ⚠️ Unnecessary CSRF Protection:
Your CSRF middleware is protecting API routes that don't need it because:
1. Your API uses JWT Bearer tokens
2. CSRF attacks can't set Authorization headers
3. You're adding unnecessary overhead

## Recommended Architecture

### For Your API Endpoints (JWT):
```python
# No CSRF needed
@router.post("/api/v1/employees")
async def create_employee(
    data: EmployeeCreate,
    current_user: Employee = Depends(get_current_user),  # JWT from header
    db: AsyncSession = Depends(get_async_session)
):
    # Safe from CSRF - no protection needed
    pass
```

### For Admin Portal (If using cookies):
```python
# CSRF needed only if using cookie-based sessions
@router.post("/admin/settings")
async def update_settings(
    request: Request,
    current_admin: Employee = Depends(require_admin),  # If this uses cookies
):
    # Would need CSRF if admin uses cookies
    pass
```

## Security Best Practices for JWT

### 1. **Storage** (Choose based on your needs):
```javascript
// Option A: localStorage (Persistent across tabs, XSS vulnerable)
localStorage.setItem('token', jwt);

// Option B: sessionStorage (Per-tab, cleared on close)
sessionStorage.setItem('token', jwt);

// Option C: In-memory (Most secure, lost on refresh)
let token = jwt;  // Store in JavaScript variable/state
```

### 2. **Token Expiration**:
```python
# Short-lived access tokens (15-60 minutes)
access_token = create_access_token(
    subject=user.id,
    expires_delta=timedelta(minutes=15)
)

# Optional: Longer refresh tokens (7-30 days)
refresh_token = create_refresh_token(
    subject=user.id,
    expires_delta=timedelta(days=7)
)
```

### 3. **XSS Protection** (The real threat with JWTs):
```python
# Always sanitize user input
from src.utils.input_sanitizer import input_sanitizer

clean_input = input_sanitizer.sanitize_input(user_input)

# Use Content Security Policy headers
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response
```

## Simplified Middleware Configuration

Since you're using JWT, here's the optimal CSRF middleware configuration:

```python
class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, secret_key: str):
        super().__init__(app)
        self.secret_key = secret_key
        
        # Only protect non-API routes that might use cookies
        self.protected_path_prefixes = [
            "/admin/",  # Only if admin uses cookies
            "/forms/",  # Any form-based endpoints
        ]
        
        # Never protect these
        self.exempt_paths = {
            "/api/",     # All API routes use JWT
            "/health",
            "/docs",
            "/static/",
        }

    async def dispatch(self, request: Request, call_next):
        # Only check CSRF for specific cookie-based routes
        needs_csrf = False
        
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            for prefix in self.protected_path_prefixes:
                if request.url.path.startswith(prefix):
                    needs_csrf = True
                    break
        
        if needs_csrf:
            await self._validate_csrf_token(request)
        
        return await call_next(request)
```

## Decision Tree

```
Is your endpoint using cookies/sessions?
├─ NO (JWT in headers) → No CSRF needed ✅
└─ YES (Cookies) → CSRF protection required
   ├─ Server-rendered forms → Use CSRF tokens
   └─ SPA with cookie auth → Use SameSite + CSRF tokens
```

## Final Recommendations

1. **Remove CSRF protection from API routes** - It's unnecessary overhead
2. **Keep CSRF only for cookie-based admin routes** (if any)
3. **Focus on XSS prevention** - The real threat with JWTs
4. **Use short token expiration** - Minimize exposure window
5. **Implement refresh tokens** - For better UX without compromising security

## TL;DR
- **JWT in Authorization header = No CSRF needed** ✅
- **Cookies = CSRF protection required** ⚠️
- **Your API is already secure from CSRF** 🛡️
- **Focus on XSS protection instead** 🎯
