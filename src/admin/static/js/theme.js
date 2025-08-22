/**
 * Inspira HRMS Admin Portal - Enhanced Theme System
 * Version: 2.0.0 - REDESIGNED
 * 
 * Advanced theme management with system preference detection,
 * smooth transitions, developer tools, and comprehensive accessibility
 */

(function(global) {
    'use strict';
    
    // Ensure we have access to the global object (window in browsers)
    const win = global || (typeof window !== 'undefined' ? window : {});
    const doc = win.document;

    // Theme constants
    const THEME_KEY = 'inspira-admin-theme';
    const THEMES = {
        LIGHT: 'light',
        DARK: 'dark',
        AUTO: 'auto'
    };

    // Enhanced Theme Manager Class
    class ThemeManager {
        constructor() {
            this.currentTheme = THEMES.AUTO;
            this.systemPreference = THEMES.LIGHT;
            this.transitionDuration = 200;
            
            this.init();
        }

        init() {
            this.loadTheme();
            this.watchSystemPreference();
            this.applyTheme();
            this.addTransitionSupport();
            this.setupKeyboardShortcuts();
        }

        loadTheme() {
            if (!win.localStorage) return;
            
            const saved = win.localStorage.getItem(THEME_KEY);
            if (saved && Object.values(THEMES).includes(saved)) {
                this.currentTheme = saved;
            }
        }

        saveTheme() {
            if (!win.localStorage) return;
            
            win.localStorage.setItem(THEME_KEY, this.currentTheme);
        }

        watchSystemPreference() {
            if (win.matchMedia) {
                const darkModeQuery = win.matchMedia('(prefers-color-scheme: dark)');
                
                this.systemPreference = darkModeQuery.matches ? THEMES.DARK : THEMES.LIGHT;
                
                darkModeQuery.addEventListener('change', (e) => {
                    this.systemPreference = e.matches ? THEMES.DARK : THEMES.LIGHT;
                    
                    if (this.currentTheme === THEMES.AUTO) {
                        this.applyTheme();
                    }
                });
            } else {
                // Fallback if matchMedia is not available
                this.systemPreference = THEMES.LIGHT;
            }
        }

        getEffectiveTheme() {
            return this.currentTheme === THEMES.AUTO ? this.systemPreference : this.currentTheme;
        }

        applyTheme() {
            if (!doc) return;
            
            const effectiveTheme = this.getEffectiveTheme();
            const html = doc.documentElement;
            
            // Add transition class for smooth change
            html.classList.add('theme-transition');
            
            // Set data attribute
            html.setAttribute('data-theme', effectiveTheme);
            
            // Update theme classes
            html.classList.remove('theme-light', 'theme-dark');
            html.classList.add(`theme-${effectiveTheme}`);
            
            // Update meta theme-color for mobile
            this.updateMetaThemeColor(effectiveTheme);
            
            // Update theme toggle button
            this.updateThemeToggle();
            
            // Dispatch theme change event
            this.dispatchThemeChangeEvent(effectiveTheme);
            
            // Remove transition class after animation
            setTimeout(() => {
                html.classList.remove('theme-transition');
            }, this.transitionDuration);
        }

        setTheme(theme) {
            if (!Object.values(THEMES).includes(theme)) {
                console.warn(`Invalid theme: ${theme}`);
                return;
            }
            
            this.currentTheme = theme;
            this.saveTheme();
            this.applyTheme();
            
            // Show feedback to user
            this.showThemeChangeToast();
        }

        toggleTheme() {
            const themes = Object.values(THEMES);
            const currentIndex = themes.indexOf(this.currentTheme);
            const nextIndex = (currentIndex + 1) % themes.length;
            this.setTheme(themes[nextIndex]);
        }

        updateThemeToggle() {
            if (!doc) return;
            
            const toggleButtons = doc.querySelectorAll('[data-theme-toggle], .theme-toggle');
            const effectiveTheme = this.getEffectiveTheme();
            
            toggleButtons.forEach(button => {
                const icon = button.querySelector('i, [data-theme-icon]');
                const text = button.querySelector('[data-theme-text], .theme-text');
                
                if (icon) {
                    icon.className = 'fas';
                    
                    switch(this.currentTheme) {
                        case THEMES.LIGHT:
                            icon.classList.add('fa-sun');
                            break;
                        case THEMES.DARK:
                            icon.classList.add('fa-moon');
                            break;
                        case THEMES.AUTO:
                        default:
                            icon.classList.add('fa-adjust');
                            break;
                    }
                }
                
                if (text) {
                    const themeNames = {
                        [THEMES.LIGHT]: 'Light Mode',
                        [THEMES.DARK]: 'Dark Mode',
                        [THEMES.AUTO]: 'Auto Mode'
                    };
                    text.textContent = themeNames[this.currentTheme];
                }
                
                button.title = `Current: ${this.currentTheme} (${effectiveTheme})`;
                button.setAttribute('aria-label', `Switch theme (current: ${this.currentTheme})`);
            });
        }

        addTransitionSupport() {
            if (!doc) return;
            
            const style = doc.createElement('style');
            style.textContent = `
                .theme-transition,
                .theme-transition *,
                .theme-transition *:before,
                .theme-transition *:after {
                    transition: background-color ${this.transitionDuration}ms ease,
                                color ${this.transitionDuration}ms ease,
                                border-color ${this.transitionDuration}ms ease,
                                box-shadow ${this.transitionDuration}ms ease !important;
                }
            `;
            doc.head.appendChild(style);
        }

        updateMetaThemeColor(theme) {
            if (!doc) return;
            
            const colors = {
                [THEMES.LIGHT]: '#ffffff',
                [THEMES.DARK]: '#0a0a0a'
            };
            
            let metaThemeColor = doc.querySelector('meta[name="theme-color"]');
            if (!metaThemeColor) {
                metaThemeColor = doc.createElement('meta');
                metaThemeColor.name = 'theme-color';
                doc.head.appendChild(metaThemeColor);
            }
            
            metaThemeColor.content = colors[theme];
        }

        dispatchThemeChangeEvent(effectiveTheme) {
            if (!doc) return;
            
            const event = new CustomEvent('themechange', {
                detail: {
                    theme: this.currentTheme,
                    effectiveTheme: effectiveTheme,
                    systemPreference: this.systemPreference
                }
            });
            
            doc.dispatchEvent(event);
        }

        setupKeyboardShortcuts() {
            if (!doc) return;
            
            doc.addEventListener('keydown', (e) => {
                // Ctrl/Cmd + Shift + T to toggle theme
                if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'T') {
                    e.preventDefault();
                    this.toggleTheme();
                }
            });
        }

        showThemeChangeToast() {
            const effectiveTheme = this.getEffectiveTheme();
            const message = `Switched to ${this.currentTheme} theme (${effectiveTheme})`;
            
            if (win.Components && win.Components.Toast) {
                new win.Components.Toast({
                    message: message,
                    type: 'info',
                    duration: 2000,
                    position: 'bottom-right'
                });
            }
            
            // Also announce to screen readers
            if (win.AdminPortal && win.AdminPortal.announceToScreenReader) {
                win.AdminPortal.announceToScreenReader(message);
            }
        }

        // Public API
        getCurrentTheme() { return this.currentTheme; }
        getEffectiveTheme() { return this.currentTheme === THEMES.AUTO ? this.systemPreference : this.currentTheme; }
        getSystemPreference() { return this.systemPreference; }
        isDark() { return this.getEffectiveTheme() === THEMES.DARK; }
        isLight() { return this.getEffectiveTheme() === THEMES.LIGHT; }
    }

    // Initialize enhanced theme system on page load
    if (doc) {
        doc.addEventListener('DOMContentLoaded', function() {
            console.log('🚀 Initializing Inspira HRMS Admin v2.0.0...');
            
            // Initialize theme manager
            try {
                const themeManager = new ThemeManager();
                win.ThemeManager = themeManager;
                console.log('✅ ThemeManager initialized and assigned to global:', win.ThemeManager);
            } catch (error) {
                console.error('❌ ThemeManager initialization failed:', error);
                return;
            }
            
            // Initialize other components
            setupAccessibilityFeatures();
            setupMobileMenu();
            setupTableSort();
            setupSearch();
            
            // Setup theme toggle buttons with delay to ensure ThemeManager is ready
            setTimeout(() => {
                setupThemeToggleButtons();
                console.log('✅ Theme toggle buttons setup complete');
            }, 100);
            
            // Add developer console info
            console.log('🎨 Theme System:', {
                'ThemeManager.setTheme(theme)': 'Set theme (light/dark/auto)',
                'ThemeManager.toggleTheme()': 'Cycle through themes',
                'Keyboard shortcut': 'Ctrl/Cmd + Shift + T'
            });
        });
    } else {
        console.warn('⚠️ Document not available - theme system cannot initialize');
    }

    // Setup theme toggle buttons
    function setupThemeToggleButtons() {
        if (!doc) return;
        
        const toggleButtons = doc.querySelectorAll('[data-theme-toggle], .theme-toggle');
        
        console.log(`🔍 Found ${toggleButtons.length} theme toggle buttons:`, toggleButtons);
        
        toggleButtons.forEach((button, index) => {
            console.log(`🔧 Setting up button ${index + 1}:`, button);
            
            // Remove any existing listeners to prevent duplicates
            button.removeEventListener('click', handleThemeToggle);
            button.addEventListener('click', handleThemeToggle);
            
            // Add visual feedback that the button is active
            button.style.cursor = 'pointer';
            button.title = 'Click to toggle theme (Ctrl/Cmd + Shift + T)';
        });
    }
    
    function handleThemeToggle(event) {
        event.preventDefault();
        console.log('Theme toggle clicked!');
        
        if (win.ThemeManager) {
            console.log('Calling ThemeManager.toggleTheme()');
            win.ThemeManager.toggleTheme();
        } else {
            console.error('ThemeManager not available:', win.ThemeManager);
        }
    }

    // Theme Management (Legacy functions for compatibility)
    function initializeTheme() {
        if (!win.localStorage) return;
        const savedTheme = win.localStorage.getItem(THEME_KEY) || THEMES.AUTO;
        applyTheme(savedTheme);
    }

    function applyTheme(theme) {
        if (!doc) return;
        const root = doc.documentElement;
        
        if (theme === THEMES.AUTO) {
            // Check system preference
            const prefersDark = win.matchMedia && win.matchMedia('(prefers-color-scheme: dark)').matches;
            root.setAttribute('data-theme', prefersDark ? THEMES.DARK : THEMES.LIGHT);
        } else {
            root.setAttribute('data-theme', theme);
        }
        
        // Update theme toggle button
        updateThemeToggleButton(theme);
        
        // Save preference
        if (win.localStorage) {
            win.localStorage.setItem(THEME_KEY, theme);
        }
    }

    function updateThemeToggleButton(theme) {
        if (!doc) return;
        const button = doc.querySelector('.theme-toggle');
        if (!button) return;
        
        const icon = button.querySelector('i');
        const text = button.querySelector('.theme-text');
        
        const isDark = theme === THEMES.DARK || (theme === THEMES.AUTO && win.matchMedia && win.matchMedia('(prefers-color-scheme: dark)').matches);
        
        if (isDark) {
            icon.className = 'fas fa-sun';
            if (text) text.textContent = 'Light Mode';
            button.setAttribute('aria-label', 'Switch to light mode');
        } else {
            icon.className = 'fas fa-moon';
            if (text) text.textContent = 'Dark Mode';
            button.setAttribute('aria-label', 'Switch to dark mode');
        }
    }


    // Mobile Menu Management
    function setupMobileMenu() {
        const menuToggle = document.querySelector('.mobile-menu-toggle');
        const sidebar = document.querySelector('.sidebar');
        
        if (menuToggle && sidebar) {
            menuToggle.addEventListener('click', function() {
                sidebar.classList.toggle('sidebar-open');
                const isOpen = sidebar.classList.contains('sidebar-open');
                menuToggle.setAttribute('aria-expanded', isOpen);
                
                // Trap focus when menu is open
                if (isOpen) {
                    trapFocus(sidebar);
                }
            });
            
            // Close menu when clicking outside
            document.addEventListener('click', function(e) {
                if (!sidebar.contains(e.target) && !menuToggle.contains(e.target)) {
                    sidebar.classList.remove('sidebar-open');
                    menuToggle.setAttribute('aria-expanded', false);
                }
            });
            
            // Close menu on Escape key
            document.addEventListener('keydown', function(e) {
                if (e.key === 'Escape' && sidebar.classList.contains('sidebar-open')) {
                    sidebar.classList.remove('sidebar-open');
                    menuToggle.setAttribute('aria-expanded', false);
                    menuToggle.focus();
                }
            });
        }
    }

    // Accessibility Features (renamed from setupAccessibilityFeatures)
    function setupAccessibilityFeatures() {
        // Add keyboard navigation for tables
        setupTableKeyboardNavigation();
        
        // Add live region for announcements
        createLiveRegion();
        
        // Setup skip links
        setupSkipLinks();
        
        // Add ARIA labels where needed
        addAriaLabels();
    }

    function setupTableKeyboardNavigation() {
        const tables = document.querySelectorAll('table');
        tables.forEach(table => {
            const rows = table.querySelectorAll('tbody tr');
            rows.forEach((row, index) => {
                row.setAttribute('tabindex', '0');
                row.setAttribute('role', 'row');
                row.setAttribute('aria-rowindex', index + 2); // +2 for header row
                
                row.addEventListener('keydown', function(e) {
                    if (e.key === 'Enter' || e.key === ' ') {
                        const link = row.querySelector('a.btn, a[href]');
                        if (link) {
                            link.click();
                        }
                    }
                });
            });
        });
    }

    function createLiveRegion() {
        if (!document.getElementById('live-region')) {
            const liveRegion = document.createElement('div');
            liveRegion.id = 'live-region';
            liveRegion.className = 'sr-only';
            liveRegion.setAttribute('aria-live', 'polite');
            liveRegion.setAttribute('aria-atomic', 'true');
            document.body.appendChild(liveRegion);
        }
    }

    function announceToScreenReader(message) {
        const liveRegion = document.getElementById('live-region');
        if (liveRegion) {
            liveRegion.textContent = message;
            setTimeout(() => {
                liveRegion.textContent = '';
            }, 1000);
        }
    }

    function setupSkipLinks() {
        const mainContent = document.querySelector('.main-content');
        if (mainContent && !mainContent.id) {
            mainContent.id = 'main-content';
        }
        
        if (!document.querySelector('.skip-link')) {
            const skipLink = document.createElement('a');
            skipLink.href = '#main-content';
            skipLink.className = 'skip-link';
            skipLink.textContent = 'Skip to main content';
            document.body.insertBefore(skipLink, document.body.firstChild);
        }
    }

    function addAriaLabels() {
        // Add labels to icon-only buttons
        document.querySelectorAll('.btn').forEach(button => {
            if (!button.getAttribute('aria-label') && !button.textContent.trim()) {
                const icon = button.querySelector('i');
                if (icon) {
                    const className = icon.className;
                    if (className.includes('edit')) button.setAttribute('aria-label', 'Edit');
                    if (className.includes('delete')) button.setAttribute('aria-label', 'Delete');
                    if (className.includes('view')) button.setAttribute('aria-label', 'View');
                }
            }
        });
        
        // Add labels to form controls without labels
        document.querySelectorAll('input, select, textarea').forEach(control => {
            if (!control.getAttribute('aria-label') && !control.labels.length) {
                const placeholder = control.getAttribute('placeholder');
                if (placeholder) {
                    control.setAttribute('aria-label', placeholder);
                }
            }
        });
    }

    // Table Sorting
    function setupTableSort() {
        const sortableHeaders = document.querySelectorAll('th[data-sortable]');
        sortableHeaders.forEach(header => {
            header.style.cursor = 'pointer';
            header.setAttribute('role', 'button');
            header.setAttribute('tabindex', '0');
            
            const sortIndicator = document.createElement('span');
            sortIndicator.className = 'sort-indicator';
            sortIndicator.innerHTML = ' <i class="fas fa-sort"></i>';
            header.appendChild(sortIndicator);
            
            header.addEventListener('click', () => sortTable(header));
            header.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    sortTable(header);
                }
            });
        });
    }

    function sortTable(header) {
        const table = header.closest('table');
        const tbody = table.querySelector('tbody');
        const columnIndex = Array.from(header.parentElement.children).indexOf(header);
        const rows = Array.from(tbody.querySelectorAll('tr'));
        
        const currentOrder = header.getAttribute('data-order') || 'asc';
        const newOrder = currentOrder === 'asc' ? 'desc' : 'asc';
        header.setAttribute('data-order', newOrder);
        
        // Update sort indicators
        header.parentElement.querySelectorAll('th').forEach(th => {
            const indicator = th.querySelector('.sort-indicator i');
            if (indicator) {
                indicator.className = 'fas fa-sort';
            }
        });
        
        const indicator = header.querySelector('.sort-indicator i');
        indicator.className = newOrder === 'asc' ? 'fas fa-sort-up' : 'fas fa-sort-down';
        
        // Sort rows
        rows.sort((a, b) => {
            const aValue = a.children[columnIndex].textContent.trim();
            const bValue = b.children[columnIndex].textContent.trim();
            
            // Check if values are numbers
            const aNum = parseFloat(aValue.replace(/[^0-9.-]/g, ''));
            const bNum = parseFloat(bValue.replace(/[^0-9.-]/g, ''));
            
            if (!isNaN(aNum) && !isNaN(bNum)) {
                return newOrder === 'asc' ? aNum - bNum : bNum - aNum;
            }
            
            // Sort as strings
            return newOrder === 'asc' 
                ? aValue.localeCompare(bValue)
                : bValue.localeCompare(aValue);
        });
        
        // Reorder DOM
        rows.forEach(row => tbody.appendChild(row));
        
        // Announce to screen readers
        if (window.AdminPortal && window.AdminPortal.announceToScreenReader) {
            window.AdminPortal.announceToScreenReader(`Table sorted by ${header.textContent} in ${newOrder}ending order`);
        }
    }

    // Search Functionality
    function setupSearch() {
        const searchInputs = document.querySelectorAll('[data-search-table]');
        searchInputs.forEach(input => {
            input.addEventListener('input', debounce(function() {
                const tableId = input.getAttribute('data-search-table');
                const table = document.getElementById(tableId);
                if (table) {
                    filterTable(table, input.value);
                }
            }, 300));
        });
    }

    function filterTable(table, searchTerm) {
        const tbody = table.querySelector('tbody');
        const rows = tbody.querySelectorAll('tr');
        const term = searchTerm.toLowerCase();
        let visibleCount = 0;
        
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            const isVisible = text.includes(term);
            row.style.display = isVisible ? '' : 'none';
            if (isVisible) visibleCount++;
        });
        
        // Update results count
        const resultsCount = document.querySelector('[data-results-count]');
        if (resultsCount) {
            resultsCount.textContent = `Showing ${visibleCount} of ${rows.length} results`;
        }
        
        // Announce to screen readers
        if (window.AdminPortal && window.AdminPortal.announceToScreenReader) {
            window.AdminPortal.announceToScreenReader(`${visibleCount} results found`);
        }
    }

    // Focus Management
    function trapFocus(element) {
        const focusableElements = element.querySelectorAll(
            'a[href], button, textarea, input[type="text"], input[type="radio"], input[type="checkbox"], select'
        );
        const firstFocusable = focusableElements[0];
        const lastFocusable = focusableElements[focusableElements.length - 1];
        
        element.addEventListener('keydown', function(e) {
            if (e.key === 'Tab') {
                if (e.shiftKey) {
                    if (document.activeElement === firstFocusable) {
                        e.preventDefault();
                        lastFocusable.focus();
                    }
                } else {
                    if (document.activeElement === lastFocusable) {
                        e.preventDefault();
                        firstFocusable.focus();
                    }
                }
            }
        });
        
        firstFocusable.focus();
    }

    // Utility Functions
    function debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }

    // Export functions for use in other scripts
    win.AdminPortal = {
        announceToScreenReader: announceToScreenReader,
        applyTheme: applyTheme,
        trapFocus: trapFocus
    };

})(typeof window !== 'undefined' ? window : this);
