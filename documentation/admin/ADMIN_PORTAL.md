# 🚀 Inspira HRMS Admin Portal

A modern, developer-friendly admin interface for the Inspira HRMS Backend API.

## ✨ Features

### 🎨 Modern Dark Theme
- Developer-friendly dark theme with GitHub-inspired colors
- Responsive design that works on all screen sizes
- Smooth animations and modern UI components
- Monospace fonts and terminal-style elements for developers

### 🔐 Authentication & Security
- Secure JWT-based authentication
- Admin-only access control
- Session management with secure cookies
- Password strength validation

### 👥 Employee & User Management (Unified)
- Complete CRUD operations for employees (now includes system users)
- Advanced search and filtering for all employees
- Role assignment and permission management
- Real-time form validation
- Bulk operations support
- Integrated HR and authentication data

### 🏢 Employee Records
- Comprehensive employee profiles with HR data
- Authentication credentials and system access
- Department and project assignments
- Status tracking and reporting
- Employee statistics and analytics

### 🗃️ Database Management
- Live database health monitoring
- Table statistics and row counts
- Migration status tracking
- Data seeding management

### 🧪 Developer Tools
- Interactive API documentation
- Built-in API testing interface
- System health monitoring
- Real-time activity feed
- Console logging and debugging

### 📊 System Monitoring
- Live performance metrics
- Database connection status
- API response times
- Activity logging and audit trails

## 🚀 Quick Start

### 1. Create Super Admin
```bash
uv run python scripts/create_admin.py
```

### 2. Start the Server
```bash
uv run python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Access Admin Portal
Open http://localhost:8000/admin

### 4. Login
- **Email**: `admin@inspira.com`
- **Password**: `admin123`

⚠️ **Important**: Change the default password after first login!

## 🛣️ Available Routes

### Admin Interface
- `/admin` - Dashboard overview
- `/admin/login` - Authentication
- `/admin/users` - User management
- `/admin/employees` - Employee management
- `/admin/system-health` - System monitoring
- `/admin/database` - Database management
- `/admin/seeds` - Data seeding
- `/admin/api-docs` - API documentation

### API Documentation
- `/docs` - Interactive Swagger UI
- `/redoc` - ReDoc documentation
- `/health` - Health check endpoint

## 🎯 Developer Experience

### Console Integration
The admin portal logs helpful information to the browser console:
- API request/response details
- System health status
- User actions and navigation
- Performance metrics

### Keyboard Shortcuts
- `Ctrl/Cmd + K` - Focus global search
- `Escape` - Close modals

### Developer Tools
- Random test data generation
- API request builder and tester
- JSON export functionality
- Terminal-style command outputs

## 🎨 Theme Features

### Color Scheme
```css
/* Primary colors */
--bg-primary: #0d1117     /* Dark background */
--bg-secondary: #161b22   /* Card backgrounds */
--accent-primary: #58a6ff /* GitHub blue */
--success: #238636        /* GitHub green */
--error: #f85149          /* GitHub red */
```

### Typography
- **UI Font**: System fonts (SF Pro, Segoe UI, Roboto)
- **Code Font**: Monospace (SF Mono, Monaco, Consolas)
- GitHub-inspired text hierarchy

### Components
- Modern cards with subtle shadows
- Interactive buttons with hover effects
- Status badges and indicators
- Progress bars and loading states
- Terminal-style code blocks

## 🔧 Technical Details

### Architecture
- **Frontend**: Server-side rendered HTML with Jinja2 templates
- **Styling**: Custom CSS with CSS Grid and Flexbox
- **JavaScript**: Vanilla JS with modern async/await patterns
- **Authentication**: JWT tokens with secure HTTP-only cookies

### Security Features
- CSRF protection
- Secure password hashing with bcrypt
- JWT token validation
- Admin-only route protection
- Input sanitization and validation

### Performance
- Optimized CSS with CSS custom properties
- Minimal JavaScript footprint
- Auto-refresh for live data
- Efficient database queries with SQLAlchemy

## 📱 Mobile Responsive

The admin portal is fully responsive:
- Collapsible sidebar on mobile
- Touch-friendly buttons and forms
- Optimized layouts for small screens
- Swipe gestures for navigation

## 🎪 Demo Features

### Dashboard
- System statistics overview
- Quick action shortcuts
- Live system status
- Recent activity feed

### Employee/User Management (Unified)
- Create, read, update, delete employees (includes system users)
- Advanced search and filtering
- Password strength validation
- Role assignment and permission management

### API Testing
- Built-in request builder
- Response visualization
- Performance timing
- Request/response logging

### System Health
- Database connectivity status
- Table row counts
- Performance metrics
- Error monitoring

## 🔮 Future Enhancements

- Real-time notifications
- Advanced role-based permissions
- Data visualization charts
- Export/import functionality
- Audit log viewer
- Email integration
- Multi-theme support
- Advanced reporting

## 💡 Tips for Developers

1. **Use Browser DevTools**: The admin portal is designed to work seamlessly with browser developer tools
2. **Check Console**: Important information and API calls are logged to the console
3. **Test APIs**: Use the built-in API tester for quick endpoint testing
4. **Monitor Health**: Check system health regularly for optimal performance
5. **Update Passwords**: Always change default credentials in production

---

**Built for developers, by developers** 🚀

The Inspira HRMS Admin Portal combines functionality with developer experience, providing a powerful yet intuitive interface for backend administration.