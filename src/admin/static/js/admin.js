/**
 * Inspira HRMS Admin Portal - Core JavaScript
 * Version: 2.0.0 - OPTIMIZED
 * 
 * Streamlined admin functionality using component library
 */

class AdminPortal {
    constructor() {
        this.init();
    }

    init() {
        this.bindEvents();
        this.initComponents();
        this.checkConnectionStatus();
    }

    bindEvents() {
        // Mobile sidebar toggle
        const sidebarToggle = document.querySelector('.sidebar-toggle');
        const sidebar = document.querySelector('.sidebar');
        
        if (sidebarToggle && sidebar) {
            sidebarToggle.addEventListener('click', () => {
                sidebar.classList.toggle('sidebar-open');
            });
        }

        // Auto-refresh elements
        this.initAutoRefresh();

        // Keyboard shortcuts
        this.initKeyboardShortcuts();
    }

    initComponents() {
        // Initialize form validators
        document.querySelectorAll('form[data-validate]').forEach(form => {
            new Components.FormValidator(form, {
                realTimeValidation: true,
                showSuccessIcons: true
            });
        });

        // Initialize table search
        document.querySelectorAll('[data-table-search]').forEach(input => {
            const tableId = input.dataset.tableSearch;
            const table = document.getElementById(tableId);
            if (table) {
                const search = new Components.TableSearch(table);
                input.addEventListener('input', Components.Utils.debounce((e) => {
                    search.search(e.target.value);
                }, 300));
            }
        });

        // Initialize file uploads
        document.querySelectorAll('.file-upload').forEach(element => {
            new Components.FileUpload(element, {
                maxFiles: element.dataset.maxFiles || 1,
                maxSize: element.dataset.maxSize || 10 * 1024 * 1024,
                allowedTypes: element.dataset.allowedTypes ? element.dataset.allowedTypes.split(',') : []
            });
        });

        // Initialize confirm dialogs
        document.querySelectorAll('[data-confirm]').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                e.preventDefault();
                const message = btn.dataset.confirm || 'Are you sure?';
                const type = btn.dataset.confirmType || 'warning';
                
                const confirmed = await Components.confirm(message, { type });
                if (confirmed) {
                    if (btn.tagName === 'A') {
                        window.location.href = btn.href;
                    } else if (btn.form) {
                        btn.form.submit();
                    }
                }
            });
        });
    }

    initAutoRefresh() {
        const autoRefreshElements = document.querySelectorAll('[data-auto-refresh]');
        
        autoRefreshElements.forEach(element => {
            const interval = parseInt(element.dataset.autoRefresh) || 30000;
            const url = element.dataset.refreshUrl || window.location.href;
            
            setInterval(async () => {
                try {
                    const response = await fetch(url, {
                        headers: { 'X-Requested-With': 'XMLHttpRequest' }
                    });
                    
                    if (response.ok) {
                        const data = await response.text();
                        const parser = new DOMParser();
                        const doc = parser.parseFromString(data, 'text/html');
                        const newElement = doc.querySelector(`#${element.id}`);
                        
                        if (newElement) {
                            element.innerHTML = newElement.innerHTML;
                        }
                    }
                } catch (error) {
                    console.warn('Auto-refresh failed:', error);
                }
            }, interval);
        });
    }

    initKeyboardShortcuts() {
        // Global shortcuts
        Components.shortcuts.register('ctrl+/', () => {
            this.showHelpModal();
        }, 'Show help');

        Components.shortcuts.register('ctrl+shift+d', () => {
            window.location.href = '/admin';
        }, 'Go to dashboard');

        Components.shortcuts.register('ctrl+shift+u', () => {
            window.location.href = '/admin/employees';
        }, 'Go to users');

        Components.shortcuts.register('ctrl+shift+s', () => {
            const searchInput = document.querySelector('[data-table-search]');
            if (searchInput) {
                searchInput.focus();
            }
        }, 'Focus search');
    }

    async checkConnectionStatus() {
        try {
            const response = await fetch('/admin/health', { method: 'HEAD' });
            const statusIndicator = document.querySelector('.connection-status');
            
            if (statusIndicator) {
                statusIndicator.className = response.ok ? 
                    'connection-status status-online' : 
                    'connection-status status-offline';
            }
        } catch (error) {
            const statusIndicator = document.querySelector('.connection-status');
            if (statusIndicator) {
                statusIndicator.className = 'connection-status status-offline';
            }
        }
    }

    showHelpModal() {
        const shortcuts = Components.shortcuts.getRegisteredShortcuts();
        const shortcutsList = shortcuts.map(s => 
            `<div class="shortcut-item">
                <kbd>${s.keys}</kbd>
                <span>${s.description}</span>
            </div>`
        ).join('');

        const modal = new Components.Modal({
            title: 'Keyboard Shortcuts',
            content: `
                <div class="shortcuts-help">
                    <p>Use these keyboard shortcuts to navigate faster:</p>
                    <div class="shortcuts-list">
                        ${shortcutsList}
                    </div>
                </div>
            `,
            size: 'medium',
            buttons: [
                { text: 'Close', class: 'btn-secondary', action: 'close' }
            ]
        });

        modal.element.addEventListener('modal:action', (e) => {
            if (e.detail.action === 'close') {
                modal.hide();
            }
        });

        modal.show();
    }

    // Utility methods
    showNotification(message, type = 'info', duration = 5000) {
        new Components.Toast({
            message,
            type,
            duration,
            position: 'top-right'
        });
    }

    showLoader(element, text = 'Loading...') {
        Components.Loading.show(element, { text });
    }

    hideLoader(element) {
        Components.Loading.hide(element);
    }
}

// Initialize admin portal when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.adminPortal = new AdminPortal();
});

// Global utility functions for templates
window.showNotification = (message, type) => {
    window.adminPortal?.showNotification(message, type);
};

window.confirmAction = async (message, type = 'warning') => {
    return await Components.confirm(message, { type });
};