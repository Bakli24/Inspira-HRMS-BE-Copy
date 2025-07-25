// Modern Developer Admin Portal JavaScript

class AdminPortal {
    constructor() {
        this.init();
    }

    init() {
        this.bindEvents();
        this.initTooltips();
        this.initModals();
        this.checkConnectionStatus();
    }

    bindEvents() {
        // Mobile sidebar toggle
        const sidebarToggle = document.querySelector('.sidebar-toggle');
        const sidebar = document.querySelector('.sidebar');
        
        if (sidebarToggle) {
            sidebarToggle.addEventListener('click', () => {
                sidebar.classList.toggle('open');
            });
        }

        // Form submissions with loading states
        document.querySelectorAll('form[data-async]').forEach(form => {
            form.addEventListener('submit', this.handleAsyncForm.bind(this));
        });

        // Delete confirmations
        document.querySelectorAll('[data-confirm]').forEach(btn => {
            btn.addEventListener('click', this.handleConfirmAction.bind(this));
        });

        // Auto-refresh elements
        this.initAutoRefresh();

        // Search functionality
        this.initSearch();

        // Keyboard shortcuts
        this.initKeyboardShortcuts();
    }

    async handleAsyncForm(e) {
        e.preventDefault();
        const form = e.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const originalText = submitBtn.innerHTML;

        // Show loading state
        submitBtn.innerHTML = '<div class="spinner"></div> Processing...';
        submitBtn.disabled = true;
        form.classList.add('loading');

        try {
            const formData = new FormData(form);
            const response = await fetch(form.action, {
                method: form.method,
                body: formData
            });

            if (response.ok) {
                this.showAlert('Success! Operation completed.', 'success');
                if (form.dataset.redirect) {
                    setTimeout(() => {
                        window.location.href = form.dataset.redirect;
                    }, 1000);
                }
            } else {
                throw new Error('Operation failed');
            }
        } catch (error) {
            this.showAlert('Error: ' + error.message, 'error');
        } finally {
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = false;
            form.classList.remove('loading');
        }
    }

    handleConfirmAction(e) {
        const message = e.target.dataset.confirm;
        if (!confirm(message)) {
            e.preventDefault();
            return false;
        }
    }

    showAlert(message, type = 'info') {
        const alertsContainer = document.getElementById('alerts') || this.createAlertsContainer();
        
        const alert = document.createElement('div');
        alert.className = `alert alert-${type}`;
        alert.innerHTML = `
            ${message}
            <button class="btn btn-sm" onclick="this.parentElement.remove()" style="float: right; margin-left: 1rem;">×</button>
        `;
        
        alertsContainer.appendChild(alert);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            alert.remove();
        }, 5000);
    }

    createAlertsContainer() {
        const container = document.createElement('div');
        container.id = 'alerts';
        container.style.cssText = 'position: fixed; top: 1rem; right: 1rem; z-index: 1000; max-width: 400px;';
        document.body.appendChild(container);
        return container;
    }

    initTooltips() {
        document.querySelectorAll('[data-tooltip]').forEach(element => {
            element.addEventListener('mouseenter', (e) => {
                this.showTooltip(e.target, e.target.dataset.tooltip);
            });
            
            element.addEventListener('mouseleave', (e) => {
                this.hideTooltip();
            });
        });
    }

    showTooltip(element, text) {
        const tooltip = document.createElement('div');
        tooltip.className = 'tooltip';
        tooltip.textContent = text;
        tooltip.style.cssText = `
            position: absolute;
            background: var(--bg-tertiary);
            color: var(--text-primary);
            padding: 0.5rem 0.75rem;
            border-radius: 4px;
            font-size: 0.8rem;
            z-index: 1000;
            border: 1px solid var(--border-color);
            box-shadow: var(--shadow-md);
        `;
        
        document.body.appendChild(tooltip);
        
        const rect = element.getBoundingClientRect();
        tooltip.style.left = rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2) + 'px';
        tooltip.style.top = rect.top - tooltip.offsetHeight - 8 + 'px';
        
        this.activeTooltip = tooltip;
    }

    hideTooltip() {
        if (this.activeTooltip) {
            this.activeTooltip.remove();
            this.activeTooltip = null;
        }
    }

    initModals() {
        document.querySelectorAll('[data-modal]').forEach(trigger => {
            trigger.addEventListener('click', (e) => {
                e.preventDefault();
                const modalId = e.target.dataset.modal;
                this.openModal(modalId);
            });
        });

        // Close modals
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('modal-backdrop')) {
                this.closeModal(e.target.closest('.modal'));
            }
        });
    }

    openModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.style.display = 'block';
            document.body.style.overflow = 'hidden';
        }
    }

    closeModal(modal) {
        modal.style.display = 'none';
        document.body.style.overflow = 'auto';
    }

    async checkConnectionStatus() {
        try {
            const response = await fetch('/api/v1/health');
            const status = response.ok ? 'connected' : 'disconnected';
            this.updateConnectionStatus(status);
        } catch (error) {
            this.updateConnectionStatus('disconnected');
        }
        
        // Check again in 30 seconds
        setTimeout(() => this.checkConnectionStatus(), 30000);
    }

    updateConnectionStatus(status) {
        const indicator = document.getElementById('connection-status');
        if (indicator) {
            indicator.className = `connection-status ${status}`;
            indicator.title = `API Status: ${status}`;
        }
    }

    initAutoRefresh() {
        document.querySelectorAll('[data-refresh]').forEach(element => {
            const interval = parseInt(element.dataset.refresh) * 1000;
            setInterval(() => {
                this.refreshElement(element);
            }, interval);
        });
    }

    async refreshElement(element) {
        if (element.dataset.url) {
            try {
                const response = await fetch(element.dataset.url);
                if (response.ok) {
                    element.innerHTML = await response.text();
                }
            } catch (error) {
                console.error('Auto-refresh failed:', error);
            }
        }
    }

    initSearch() {
        const searchInputs = document.querySelectorAll('[data-search]');
        searchInputs.forEach(input => {
            let timeoutId;
            input.addEventListener('input', (e) => {
                clearTimeout(timeoutId);
                timeoutId = setTimeout(() => {
                    this.performSearch(e.target);
                }, 300);
            });
        });
    }

    performSearch(input) {
        const query = input.value.toLowerCase();
        const target = document.querySelector(input.dataset.search);
        
        if (target) {
            const items = target.querySelectorAll('[data-searchable]');
            items.forEach(item => {
                const text = item.textContent.toLowerCase();
                item.style.display = text.includes(query) ? '' : 'none';
            });
        }
    }

    initKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + K for search
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                const searchInput = document.querySelector('.global-search');
                if (searchInput) {
                    searchInput.focus();
                }
            }
            
            // Escape to close modals
            if (e.key === 'Escape') {
                const openModal = document.querySelector('.modal[style*="display: block"]');
                if (openModal) {
                    this.closeModal(openModal);
                }
            }
        });
    }
}

// Utility functions
const utils = {
    formatDate: (date) => {
        return new Date(date).toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    },
    
    formatBytes: (bytes) => {
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        if (bytes === 0) return '0 Bytes';
        const i = Math.floor(Math.log(bytes) / Math.log(1024));
        return Math.round(bytes / Math.pow(1024, i) * 100) / 100 + ' ' + sizes[i];
    },
    
    generateId: () => {
        return Date.now().toString(36) + Math.random().toString(36).substr(2);
    },
    
    debounce: (func, wait) => {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    copyToClipboard: async (text) => {
        try {
            await navigator.clipboard.writeText(text);
            return true;
        } catch (err) {
            const textArea = document.createElement('textarea');
            textArea.value = text;
            document.body.appendChild(textArea);
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            return true;
        }
    }
};

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new AdminPortal();
    
    // Global utilities
    window.adminUtils = utils;
    
    // Console welcome message for developers
    console.log(
        '%c🚀 Inspira HRMS Admin Portal',
        'color: #58a6ff; font-size: 16px; font-weight: bold;'
    );
    console.log(
        '%cWelcome, Developer! 👨‍💻\n' +
        'This portal is built for developers, by developers.\n' +
        'Check out the utils in window.adminUtils for helpful functions.',
        'color: #8b949e; font-size: 12px;'
    );
});

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { AdminPortal, utils };
}