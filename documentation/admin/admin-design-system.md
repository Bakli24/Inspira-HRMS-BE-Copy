# Inspira HRMS Admin Portal - Design System & Guidelines

## 🎨 Design Philosophy

### Core Principles
1. **Developer-Centric**: Clean, readable, and efficient UI that developers love to use
2. **Accessibility First**: WCAG 2.1 AAA compliant, keyboard navigable, screen reader friendly
3. **Performance Focused**: Lightweight components with minimal dependencies
4. **DRY Architecture**: Reusable components and utility classes
5. **Modern Aesthetic**: Inspired by GitHub, Vercel, Linear, and Stripe dashboards

## 🎭 Theme System

### Color Palette

#### Semantic Colors
```css
/* Base semantic colors used across both themes */
--color-primary: blue-500;      /* Primary actions, links */
--color-success: green-500;     /* Success states, confirmations */
--color-warning: amber-500;     /* Warnings, cautions */
--color-danger: red-500;        /* Errors, destructive actions */
--color-info: cyan-500;         /* Information, highlights */
```

#### Light Theme
```css
:root {
  /* Backgrounds - Layered approach */
  --bg-base: #ffffff;           /* Base background */
  --bg-subtle: #f8fafc;         /* Slightly elevated */
  --bg-surface: #ffffff;        /* Cards, modals */
  --bg-elevated: #ffffff;       /* Dropdowns, popovers */
  --bg-overlay: rgba(0,0,0,0.5); /* Modal backdrop */
  
  /* Text - High contrast for readability */
  --text-primary: #0f172a;      /* Main text */
  --text-secondary: #64748b;    /* Secondary text */
  --text-tertiary: #94a3b8;     /* Muted text */
  --text-inverse: #ffffff;      /* Text on dark backgrounds */
  
  /* Borders */
  --border-default: #e2e8f0;    /* Default borders */
  --border-muted: #f1f5f9;      /* Subtle borders */
  --border-strong: #cbd5e1;     /* Strong borders */
  
  /* Interactive states */
  --hover-bg: #f1f5f9;          /* Hover background */
  --active-bg: #e2e8f0;         /* Active/pressed background */
  --focus-ring: #3b82f6;        /* Focus outline color */
  
  /* Shadows - Subtle depth */
  --shadow-xs: 0 1px 2px 0 rgb(0 0 0 / 0.05);
  --shadow-sm: 0 1px 3px 0 rgb(0 0 0 / 0.1);
  --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.1);
  --shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.1);
  --shadow-xl: 0 20px 25px -5px rgb(0 0 0 / 0.1);
}
```

#### Dark Theme
```css
[data-theme="dark"] {
  /* Backgrounds - Layered with subtle differences */
  --bg-base: #0a0a0a;           /* Base background */
  --bg-subtle: #0f0f0f;         /* Slightly elevated */
  --bg-surface: #171717;        /* Cards, modals */
  --bg-elevated: #1f1f1f;       /* Dropdowns, popovers */
  --bg-overlay: rgba(0,0,0,0.7); /* Modal backdrop */
  
  /* Text - Carefully balanced for dark mode */
  --text-primary: #fafafa;      /* Main text */
  --text-secondary: #a1a1aa;    /* Secondary text */
  --text-tertiary: #71717a;     /* Muted text */
  --text-inverse: #0a0a0a;      /* Text on light backgrounds */
  
  /* Borders - Subtle in dark mode */
  --border-default: #27272a;    /* Default borders */
  --border-muted: #1f1f1f;      /* Subtle borders */
  --border-strong: #3f3f46;     /* Strong borders */
  
  /* Interactive states */
  --hover-bg: #1f1f1f;          /* Hover background */
  --active-bg: #27272a;         /* Active/pressed background */
  --focus-ring: #3b82f6;        /* Focus outline color */
  
  /* Shadows - More subtle in dark mode */
  --shadow-xs: 0 1px 2px 0 rgb(0 0 0 / 0.1);
  --shadow-sm: 0 1px 3px 0 rgb(0 0 0 / 0.2);
  --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.3);
  --shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.4);
  --shadow-xl: 0 20px 25px -5px rgb(0 0 0 / 0.5);
}
```

## 📐 Typography System

### Font Stack
```css
--font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "Roboto", "Oxygen", "Ubuntu", "Cantarell", "Fira Sans", "Droid Sans", "Helvetica Neue", sans-serif;
--font-mono: "SF Mono", "Monaco", "Inconsolata", "Fira Code", "Fira Mono", "Roboto Mono", monospace;
```

### Type Scale
```css
--text-xs: 0.75rem;      /* 12px */
--text-sm: 0.875rem;     /* 14px */
--text-base: 1rem;       /* 16px */
--text-lg: 1.125rem;     /* 18px */
--text-xl: 1.25rem;      /* 20px */
--text-2xl: 1.5rem;      /* 24px */
--text-3xl: 1.875rem;    /* 30px */
--text-4xl: 2.25rem;     /* 36px */

/* Line heights */
--leading-tight: 1.25;
--leading-normal: 1.5;
--leading-relaxed: 1.75;

/* Font weights */
--font-normal: 400;
--font-medium: 500;
--font-semibold: 600;
--font-bold: 700;
```

## 🧩 Component Library

### 1. Page Layout Components

#### Page Header
```css
.page-header {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 2rem;
  align-items: start;
  margin-bottom: 2rem;
  padding-bottom: 1.5rem;
  border-bottom: 1px solid var(--border-default);
}

.header-content {
  min-width: 0;
}

.page-title {
  font-size: 1.875rem;
  font-weight: 700;
  margin: 0 0 0.5rem 0;
  color: var(--text-primary);
}

.page-subtitle {
  color: var(--text-secondary);
  margin: 0;
  font-size: 0.875rem;
}

.header-actions {
  display: flex;
  gap: 0.75rem;
  flex-shrink: 0;
}
```

#### List Card Container
```css
.list-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: 8px;
  overflow: hidden;
}

.list-header {
  background: var(--bg-subtle);
  border-bottom: 1px solid var(--border-default);
  padding: 1.5rem;
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 2rem;
  align-items: start;
}

.header-info {
  min-width: 0;
}

.list-title {
  font-size: 1.25rem;
  font-weight: 600;
  margin: 0 0 0.25rem 0;
  color: var(--text-primary);
}

.list-subtitle {
  margin: 0;
  font-size: 0.875rem;
  color: var(--text-secondary);
}

.header-controls {
  display: flex;
  gap: 0.75rem;
  flex-shrink: 0;
}
```

### 2. Search & Filter Components

#### Search Form
```css
.search-form {
  display: flex;
  gap: 0.75rem;
  align-items: center;
}

.search-input {
  width: 250px;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--border-default);
  border-radius: 6px;
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 0.875rem;
}

.search-input:focus {
  outline: none;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px var(--color-primary-alpha);
}
```

### 3. Specialized Data Display Components

#### Entity Info Display
```css
.employer-info, .entity-info {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.employer-icon, .entity-icon {
  width: 32px;
  height: 32px;
  background: var(--color-primary);
  color: white;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8rem;
  font-weight: bold;
  flex-shrink: 0;
}

.employer-details, .entity-details {
  min-width: 0;
}

.employer-name, .entity-name {
  font-weight: 500;
  color: var(--text-primary);
  margin-bottom: 0.125rem;
}

.employer-type, .entity-type {
  font-size: 0.8125rem;
  color: var(--text-secondary);
}
```

#### Specialized Badges
```css
.code-badge {
  background: var(--bg-subtle);
  color: var(--color-primary);
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  border: 1px solid var(--border-default);
}

.count-badge {
  background: var(--info-bg);
  color: var(--info-text);
  padding: 0.25rem 0.75rem;
  border-radius: 12px;
  font-size: 0.75rem;
  font-weight: 500;
}

.status-badge {
  font-size: var(--text-xs);
  font-weight: var(--font-medium);
  padding: 0.25rem 0.5rem;
  border-radius: var(--radius-full);
  text-transform: capitalize;
}

.status-badge.pending { background: #fef3c7; color: #d97706; }
.status-badge.approved { background: #d1fae5; color: #059669; }
.status-badge.rejected { background: #fee2e2; color: #dc2626; }
```

### 4. Analytics & Dashboard Components

#### Stats Grid
```css
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: var(--space-6);
  margin-bottom: var(--space-8);
}

.stat-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  padding: var(--space-6);
  box-shadow: var(--shadow-sm);
}

.stat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-4);
}

.stat-title {
  font-size: var(--text-sm);
  font-weight: var(--font-medium);
  color: var(--text-secondary);
  margin: 0;
}

.stat-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
}

.stat-number {
  font-size: var(--text-3xl);
  font-weight: var(--font-bold);
  color: var(--text-primary);
  margin-bottom: var(--space-2);
}

.stat-change {
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
```

#### Workflow Activity Timeline
```css
.activity-timeline {
  position: relative;
}

.activity-timeline::before {
  content: '';
  position: absolute;
  left: 20px;
  top: 0;
  bottom: 0;
  width: 2px;
  background: var(--border-light);
}

.timeline-item {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: var(--space-4);
  margin-bottom: var(--space-6);
  padding-left: var(--space-2);
}

.timeline-marker {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--text-sm);
  color: white;
  position: relative;
  z-index: 1;
  flex-shrink: 0;
}

.timeline-content {
  flex: 1;
  background: var(--bg-subtle);
  padding: var(--space-4);
  border-radius: var(--radius-md);
  border-left: 3px solid var(--border-light);
}

.workflow-summary {
  margin-bottom: var(--space-2);
}

.workflow-title {
  font-weight: var(--font-medium);
  color: var(--text-primary);
  margin-bottom: var(--space-1);
}

.workflow-meta {
  font-size: var(--text-sm);
  color: var(--text-secondary);
}
```

#### Workflow Types Grid
```css
.workflow-types-grid {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.workflow-type-item {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  transition: all var(--transition-fast);
}

.workflow-type-item:hover {
  background: var(--bg-subtle);
  border-color: var(--color-primary);
}

.type-indicator {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--text-base);
  color: white;
}

.type-indicator.leave { background: #10b981; }
.type-indicator.comp-off { background: #f59e0b; }
.type-indicator.overtime { background: #8b5cf6; }
.type-indicator.expense { background: #ef4444; }
.type-indicator.travel { background: #06b6d4; }

.type-details {
  flex: 1;
}

.type-name {
  font-weight: var(--font-medium);
  color: var(--text-primary);
}

.type-count {
  font-size: var(--text-sm);
  color: var(--text-secondary);
}

.type-progress {
  width: 60px;
  height: 4px;
  background: var(--bg-subtle);
  border-radius: var(--radius-full);
  overflow: hidden;
}

.type-progress .progress-bar {
  height: 100%;
  background: var(--color-primary);
  transition: width 0.3s ease;
}
```

### 5. Button Component
```css
.btn {
  /* Base styles */
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  font-size: var(--text-sm);
  font-weight: var(--font-medium);
  line-height: var(--leading-normal);
  border-radius: 0.375rem;
  transition: all 0.15s ease;
  cursor: pointer;
  border: 1px solid transparent;
  
  /* Focus styles */
  &:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 2px;
  }
  
  /* Disabled state */
  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

/* Variants */
.btn-primary {
  background-color: var(--color-primary);
  color: white;
  
  &:hover:not(:disabled) {
    background-color: var(--color-primary-dark);
  }
}

.btn-secondary {
  background-color: var(--bg-surface);
  color: var(--text-primary);
  border-color: var(--border-default);
  
  &:hover:not(:disabled) {
    background-color: var(--hover-bg);
  }
}

.btn-ghost {
  background-color: transparent;
  color: var(--text-secondary);
  
  &:hover:not(:disabled) {
    background-color: var(--hover-bg);
    color: var(--text-primary);
  }
}

.btn-danger {
  background-color: var(--color-danger);
  color: white;
  
  &:hover:not(:disabled) {
    background-color: var(--color-danger-dark);
  }
}

/* Sizes */
.btn-xs { padding: 0.25rem 0.5rem; font-size: var(--text-xs); }
.btn-sm { padding: 0.375rem 0.75rem; font-size: var(--text-sm); }
.btn-md { padding: 0.5rem 1rem; font-size: var(--text-base); }
.btn-lg { padding: 0.625rem 1.25rem; font-size: var(--text-lg); }

/* Icon button */
.btn-icon {
  padding: 0.5rem;
  aspect-ratio: 1;
}
```

### 2. Card Component
```css
.card {
  background-color: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: 0.5rem;
  overflow: hidden;
  transition: all 0.15s ease;
}

.card-hover:hover {
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

.card-header {
  padding: 1rem 1.5rem;
  border-bottom: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
}

.card-body {
  padding: 1.5rem;
}

.card-footer {
  padding: 1rem 1.5rem;
  border-top: 1px solid var(--border-default);
  background-color: var(--bg-subtle);
}
```

### 3. Form Components
```css
.form-group {
  margin-bottom: 1.5rem;
}

.form-label {
  display: block;
  margin-bottom: 0.5rem;
  font-size: var(--text-sm);
  font-weight: var(--font-medium);
  color: var(--text-primary);
}

.form-input {
  width: 100%;
  padding: 0.5rem 0.75rem;
  font-size: var(--text-sm);
  line-height: var(--leading-normal);
  color: var(--text-primary);
  background-color: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: 0.375rem;
  transition: all 0.15s ease;
  
  &:hover {
    border-color: var(--border-strong);
  }
  
  &:focus {
    outline: 2px solid var(--focus-ring);
    outline-offset: -1px;
    border-color: var(--focus-ring);
  }
  
  &:disabled {
    background-color: var(--bg-subtle);
    cursor: not-allowed;
  }
}

.form-select {
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12'%3E%3Cpath fill='%2364748b' d='M6 9L2 5h8z'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 0.75rem center;
  padding-right: 2.5rem;
}

.form-checkbox,
.form-radio {
  width: 1rem;
  height: 1rem;
  color: var(--color-primary);
  background-color: var(--bg-surface);
  border: 1px solid var(--border-strong);
  
  &:checked {
    background-color: var(--color-primary);
    border-color: var(--color-primary);
  }
}

.form-helper {
  margin-top: 0.375rem;
  font-size: var(--text-sm);
  color: var(--text-secondary);
}

.form-error {
  margin-top: 0.375rem;
  font-size: var(--text-sm);
  color: var(--color-danger);
}
```

### 4. Table Component
```css
.table-container {
  overflow-x: auto;
  border: 1px solid var(--border-default);
  border-radius: 0.5rem;
  background-color: var(--bg-surface);
}

.table {
  width: 100%;
  border-collapse: collapse;
}

.table-header {
  background-color: var(--bg-subtle);
  border-bottom: 1px solid var(--border-default);
}

.table th {
  padding: 0.75rem 1rem;
  text-align: left;
  font-size: var(--text-xs);
  font-weight: var(--font-semibold);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-secondary);
}

.table td {
  padding: 0.75rem 1rem;
  font-size: var(--text-sm);
  color: var(--text-primary);
  border-bottom: 1px solid var(--border-muted);
}

.table tbody tr {
  transition: background-color 0.15s ease;
  
  &:hover {
    background-color: var(--hover-bg);
  }
}

.table-striped tbody tr:nth-child(even) {
  background-color: var(--bg-subtle);
}
```

### 5. Badge Component
```css
.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.125rem 0.5rem;
  font-size: var(--text-xs);
  font-weight: var(--font-medium);
  line-height: var(--leading-normal);
  border-radius: 9999px;
  transition: all 0.15s ease;
}

/* Variants */
.badge-default {
  background-color: var(--bg-subtle);
  color: var(--text-secondary);
  border: 1px solid var(--border-default);
}

.badge-primary {
  background-color: rgba(59, 130, 246, 0.1);
  color: #3b82f6;
  border: 1px solid rgba(59, 130, 246, 0.2);
}

.badge-success {
  background-color: rgba(34, 197, 94, 0.1);
  color: #22c55e;
  border: 1px solid rgba(34, 197, 94, 0.2);
}

.badge-warning {
  background-color: rgba(251, 191, 36, 0.1);
  color: #fbbf24;
  border: 1px solid rgba(251, 191, 36, 0.2);
}

.badge-danger {
  background-color: rgba(239, 68, 68, 0.1);
  color: #ef4444;
  border: 1px solid rgba(239, 68, 68, 0.2);
}

.badge-info {
  background-color: rgba(6, 182, 212, 0.1);
  color: #06b6d4;
  border: 1px solid rgba(6, 182, 212, 0.2);
}
```

### 6. Modal Component
```css
.modal-backdrop {
  position: fixed;
  inset: 0;
  background-color: var(--bg-overlay);
  backdrop-filter: blur(4px);
  z-index: 1000;
}

.modal {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 90%;
  max-width: 32rem;
  max-height: 90vh;
  overflow: auto;
  background-color: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: 0.75rem;
  box-shadow: var(--shadow-xl);
  z-index: 1001;
}

.modal-header {
  padding: 1.5rem;
  border-bottom: 1px solid var(--border-default);
}

.modal-title {
  font-size: var(--text-lg);
  font-weight: var(--font-semibold);
  color: var(--text-primary);
}

.modal-body {
  padding: 1.5rem;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid var(--border-default);
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}
```

### 7. Alert Component
```css
.alert {
  padding: 1rem;
  border-radius: 0.5rem;
  border: 1px solid;
  display: flex;
  gap: 0.75rem;
  font-size: var(--text-sm);
}

.alert-icon {
  flex-shrink: 0;
  width: 1.25rem;
  height: 1.25rem;
}

.alert-content {
  flex: 1;
}

/* Variants */
.alert-info {
  background-color: rgba(6, 182, 212, 0.05);
  border-color: rgba(6, 182, 212, 0.2);
  color: var(--text-primary);
}

.alert-success {
  background-color: rgba(34, 197, 94, 0.05);
  border-color: rgba(34, 197, 94, 0.2);
  color: var(--text-primary);
}

.alert-warning {
  background-color: rgba(251, 191, 36, 0.05);
  border-color: rgba(251, 191, 36, 0.2);
  color: var(--text-primary);
}

.alert-danger {
  background-color: rgba(239, 68, 68, 0.05);
  border-color: rgba(239, 68, 68, 0.2);
  color: var(--text-primary);
}
```

### 8. Navigation Components
```css
.nav-tabs {
  display: flex;
  gap: 0.25rem;
  border-bottom: 1px solid var(--border-default);
  margin-bottom: 1.5rem;
}

.nav-tab {
  padding: 0.75rem 1rem;
  font-size: var(--text-sm);
  font-weight: var(--font-medium);
  color: var(--text-secondary);
  border-bottom: 2px solid transparent;
  transition: all 0.15s ease;
  cursor: pointer;
  
  &:hover {
    color: var(--text-primary);
  }
  
  &.active {
    color: var(--color-primary);
    border-bottom-color: var(--color-primary);
  }
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: var(--text-sm);
  color: var(--text-secondary);
}

.breadcrumb-separator {
  color: var(--text-tertiary);
}

.breadcrumb-link {
  color: var(--text-secondary);
  text-decoration: none;
  transition: color 0.15s ease;
  
  &:hover {
    color: var(--text-primary);
  }
}
```

## 🎯 Utility Classes

### Spacing
```css
/* Margin */
.m-0 { margin: 0; }
.m-1 { margin: 0.25rem; }
.m-2 { margin: 0.5rem; }
.m-3 { margin: 0.75rem; }
.m-4 { margin: 1rem; }
.m-5 { margin: 1.25rem; }
.m-6 { margin: 1.5rem; }
.m-8 { margin: 2rem; }

/* Padding - same scale */
.p-0 { padding: 0; }
/* ... etc */

/* Directional utilities */
.mt-* { margin-top: *; }
.mr-* { margin-right: *; }
.mb-* { margin-bottom: *; }
.ml-* { margin-left: *; }
.mx-* { margin-left: *; margin-right: *; }
.my-* { margin-top: *; margin-bottom: *; }
```

### Layout
```css
.container {
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 0 1rem;
}

.grid {
  display: grid;
  gap: 1.5rem;
}

.grid-cols-1 { grid-template-columns: repeat(1, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, 1fr); }
.grid-cols-3 { grid-template-columns: repeat(3, 1fr); }
.grid-cols-4 { grid-template-columns: repeat(4, 1fr); }

.flex {
  display: flex;
}

.flex-col { flex-direction: column; }
.flex-row { flex-direction: row; }
.items-center { align-items: center; }
.justify-center { justify-content: center; }
.justify-between { justify-content: space-between; }
.gap-1 { gap: 0.25rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
```

### Text
```css
.text-left { text-align: left; }
.text-center { text-align: center; }
.text-right { text-align: right; }

.font-normal { font-weight: var(--font-normal); }
.font-medium { font-weight: var(--font-medium); }
.font-semibold { font-weight: var(--font-semibold); }
.font-bold { font-weight: var(--font-bold); }

.truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
```

## 🎬 Animations & Transitions

### Standard Transitions
```css
/* Use for interactive elements */
--transition-fast: 150ms ease;
--transition-base: 200ms ease;
--transition-slow: 300ms ease;

/* Hover states should be fast */
.hover-transition {
  transition: all var(--transition-fast);
}

/* Page transitions can be slower */
.page-transition {
  transition: all var(--transition-slow);
}
```

### Micro-animations
```css
@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes slideIn {
  from { transform: translateY(-10px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.animate-fadeIn { animation: fadeIn 200ms ease; }
.animate-slideIn { animation: slideIn 300ms ease; }
.animate-pulse { animation: pulse 2s ease infinite; }
```

## 📱 Responsive Design

### Breakpoints
```css
--screen-sm: 640px;   /* Mobile landscape */
--screen-md: 768px;   /* Tablet */
--screen-lg: 1024px;  /* Desktop */
--screen-xl: 1280px;  /* Large desktop */
--screen-2xl: 1536px; /* Extra large desktop */
```

### Mobile-First Approach
```css
/* Base styles for mobile */
.component {
  padding: 1rem;
}

/* Tablet and up */
@media (min-width: 768px) {
  .component {
    padding: 1.5rem;
  }
}

/* Desktop and up */
@media (min-width: 1024px) {
  .component {
    padding: 2rem;
  }
}
```

## ♿ Accessibility Guidelines

### Focus Management
- All interactive elements must have visible focus states
- Focus order must be logical and predictable
- Use `focus-visible` for keyboard-only focus styles

### Color Contrast
- Normal text: minimum 4.5:1 contrast ratio
- Large text: minimum 3:1 contrast ratio
- Interactive elements: minimum 3:1 contrast ratio

### ARIA Labels
- Use semantic HTML first
- Add ARIA labels for icon-only buttons
- Include screen reader only text where needed

### Keyboard Navigation
- All functionality accessible via keyboard
- Support standard keyboard shortcuts
- Provide skip links for navigation

## 🏗️ Implementation Strategy

### Phase 1: Core Components (Week 1)
- [ ] Set up CSS variables and theme system
- [ ] Implement Button component
- [ ] Implement Card component
- [ ] Implement Form components
- [ ] Implement Table component

### Phase 2: Extended Components (Week 2)
- [ ] Implement Modal component
- [ ] Implement Alert component
- [ ] Implement Badge component
- [ ] Implement Navigation components
- [ ] Implement Loading states

### Phase 3: Page Templates (Week 3)
- [ ] Dashboard template
- [ ] List view template
- [ ] Detail view template
- [ ] Form template
- [ ] Settings template

### Phase 4: Polish & Documentation (Week 4)
- [ ] Create Storybook documentation
- [ ] Add animation polish
- [ ] Performance optimization
- [ ] Accessibility audit
- [ ] Create usage guidelines

## 📚 Usage Examples

### Dashboard Card
```html
<div class="card">
  <div class="card-header">
    <h3 class="card-title">Revenue Overview</h3>
    <button class="btn btn-ghost btn-sm">
      <i class="icon-more"></i>
    </button>
  </div>
  <div class="card-body">
    <div class="stat-value">$12,345</div>
    <div class="stat-label">Total Revenue</div>
    <div class="stat-change positive">+12% from last month</div>
  </div>
</div>
```

### Data Table
```html
<div class="table-container">
  <table class="table table-hover">
    <thead class="table-header">
      <tr>
        <th>Name</th>
        <th>Status</th>
        <th>Actions</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>John Doe</td>
        <td><span class="badge badge-success">Active</span></td>
        <td>
          <button class="btn btn-ghost btn-sm">Edit</button>
        </td>
      </tr>
    </tbody>
  </table>
</div>
```

## 🎓 Best Practices

1. **Use CSS Variables**: Always use design tokens for colors, spacing, etc.
2. **Mobile First**: Design for mobile, then enhance for larger screens
3. **Semantic HTML**: Use proper HTML elements for better accessibility
4. **Component Composition**: Build complex UI from simple components
5. **Performance**: Minimize CSS specificity and avoid deep nesting
6. **Documentation**: Document component variants and usage patterns
7. **Testing**: Test in both light and dark modes
8. **Consistency**: Use the design system consistently across all pages

## 🚀 Next Steps

1. Create a component showcase page
2. Build a theme switcher component
3. Set up CSS build process with PostCSS
4. Create React/Vue component library
5. Add Storybook for component documentation
6. Implement design tokens in JSON format
7. Create Figma design kit matching the system