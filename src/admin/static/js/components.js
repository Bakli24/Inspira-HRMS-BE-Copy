/**
 * Inspira HRMS Admin Portal - Component Library
 * Version: 1.0.0
 * 
 * Reusable JavaScript components following the design system
 */

(function(window) {
    'use strict';

    // Component Library Namespace
    const Components = {};

    // ============================================
    // UTILITY FUNCTIONS
    // ============================================

    const Utils = {
        /**
         * Generate unique ID
         */
        generateId: (prefix = 'comp') => {
            return `${prefix}-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
        },

        /**
         * Debounce function
         */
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

        /**
         * Escape HTML to prevent XSS
         */
        escapeHtml: (text) => {
            const map = {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#039;'
            };
            return text.replace(/[&<>"']/g, m => map[m]);
        },

        /**
         * Parse template string
         */
        template: (str, data) => {
            return str.replace(/\${(\w+)}/g, (match, key) => {
                return data.hasOwnProperty(key) ? data[key] : match;
            });
        }
    };

    // ============================================
    // MODAL COMPONENT
    // ============================================

    Components.Modal = class {
        constructor(options = {}) {
            this.options = {
                title: 'Modal Title',
                content: '',
                size: 'medium', // small, medium, large
                closable: true,
                backdrop: true,
                keyboard: true,
                onShow: null,
                onHide: null,
                buttons: [],
                ...options
            };

            this.id = Utils.generateId('modal');
            this.element = null;
            this.backdrop = null;
            this.init();
        }

        init() {
            this.render();
            this.attachEvents();
        }

        render() {
            // Create backdrop
            if (this.options.backdrop) {
                this.backdrop = document.createElement('div');
                this.backdrop.className = 'modal-backdrop';
                this.backdrop.style.display = 'none';
            }

            // Create modal
            const modalHtml = `
                <div class="modal modal-${this.options.size}" id="${this.id}" style="display: none;">
                    <div class="modal-header">
                        <h3 class="modal-title">${Utils.escapeHtml(this.options.title)}</h3>
                        ${this.options.closable ? '<button class="btn btn-ghost btn-icon modal-close" aria-label="Close"><i class="fas fa-times"></i></button>' : ''}
                    </div>
                    <div class="modal-body">
                        ${this.options.content}
                    </div>
                    ${this.renderFooter()}
                </div>
            `;

            const temp = document.createElement('div');
            temp.innerHTML = modalHtml;
            this.element = temp.firstElementChild;
        }

        renderFooter() {
            if (!this.options.buttons || this.options.buttons.length === 0) {
                return '';
            }

            const buttons = this.options.buttons.map(btn => {
                const classes = `btn ${btn.class || 'btn-secondary'}`;
                return `<button class="${classes}" data-action="${btn.action || ''}">${Utils.escapeHtml(btn.text)}</button>`;
            }).join('');

            return `<div class="modal-footer">${buttons}</div>`;
        }

        attachEvents() {
            // Close button
            const closeBtn = this.element.querySelector('.modal-close');
            if (closeBtn) {
                closeBtn.addEventListener('click', () => this.hide());
            }

            // Backdrop click
            if (this.backdrop) {
                this.backdrop.addEventListener('click', () => {
                    if (this.options.backdrop !== 'static') {
                        this.hide();
                    }
                });
            }

            // Keyboard events
            if (this.options.keyboard) {
                document.addEventListener('keydown', (e) => {
                    if (e.key === 'Escape' && this.isVisible()) {
                        this.hide();
                    }
                });
            }

            // Custom button actions
            this.element.querySelectorAll('[data-action]').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const action = e.target.dataset.action;
                    this.element.dispatchEvent(new CustomEvent('modal:action', {
                        detail: { action, modal: this }
                    }));
                });
            });
        }

        show() {
            // Append to body if not already
            if (!document.body.contains(this.element)) {
                document.body.appendChild(this.element);
                if (this.backdrop) {
                    document.body.appendChild(this.backdrop);
                }
            }

            // Show backdrop
            if (this.backdrop) {
                this.backdrop.style.display = 'block';
            }

            // Show modal
            this.element.style.display = 'block';
            this.element.classList.add('animate-slideIn');

            // Callback
            if (this.options.onShow) {
                this.options.onShow(this);
            }

            // Focus management
            const firstFocusable = this.element.querySelector('button, input, select, textarea');
            if (firstFocusable) {
                firstFocusable.focus();
            }
        }

        hide() {
            this.element.style.display = 'none';
            if (this.backdrop) {
                this.backdrop.style.display = 'none';
            }

            // Callback
            if (this.options.onHide) {
                this.options.onHide(this);
            }
        }

        isVisible() {
            return this.element && this.element.style.display !== 'none';
        }

        destroy() {
            this.element?.remove();
            this.backdrop?.remove();
        }

        setContent(content) {
            const body = this.element.querySelector('.modal-body');
            if (body) {
                body.innerHTML = content;
            }
        }

        setTitle(title) {
            const titleElement = this.element.querySelector('.modal-title');
            if (titleElement) {
                titleElement.textContent = title;
            }
        }
    };

    // ============================================
    // TOAST NOTIFICATION COMPONENT
    // ============================================

    Components.Toast = class {
        constructor(options = {}) {
            this.options = {
                message: '',
                type: 'info', // info, success, warning, danger
                duration: 5000,
                position: 'top-right', // top-left, top-right, bottom-left, bottom-right
                closable: true,
                icon: null,
                ...options
            };

            this.id = Utils.generateId('toast');
            this.element = null;
            this.init();
        }

        init() {
            this.render();
            this.show();
        }

        render() {
            const icon = this.getIcon();
            const toastHtml = `
                <div class="alert alert-${this.options.type}" id="${this.id}">
                    ${icon ? `<div class="alert-icon">${icon}</div>` : ''}
                    <div class="alert-content">${Utils.escapeHtml(this.options.message)}</div>
                    ${this.options.closable ? '<button class="btn btn-ghost btn-icon btn-sm" aria-label="Close"><i class="fas fa-times"></i></button>' : ''}
                </div>
            `;

            const temp = document.createElement('div');
            temp.innerHTML = toastHtml;
            this.element = temp.firstElementChild;

            // Add toast-specific styles
            this.element.style.cssText = `
                position: fixed;
                z-index: 9999;
                min-width: 250px;
                max-width: 400px;
                animation: slideIn 0.3s ease;
            `;

            // Position the toast
            this.setPosition();

            // Close button event
            const closeBtn = this.element.querySelector('button');
            if (closeBtn) {
                closeBtn.addEventListener('click', () => this.hide());
            }
        }

        getIcon() {
            if (this.options.icon) return this.options.icon;

            const icons = {
                info: '<i class="fas fa-info-circle"></i>',
                success: '<i class="fas fa-check-circle"></i>',
                warning: '<i class="fas fa-exclamation-triangle"></i>',
                danger: '<i class="fas fa-times-circle"></i>'
            };

            return icons[this.options.type] || '';
        }

        setPosition() {
            const positions = {
                'top-left': { top: '1rem', left: '1rem' },
                'top-right': { top: '1rem', right: '1rem' },
                'bottom-left': { bottom: '1rem', left: '1rem' },
                'bottom-right': { bottom: '1rem', right: '1rem' }
            };

            const pos = positions[this.options.position] || positions['top-right'];
            Object.assign(this.element.style, pos);
        }

        show() {
            document.body.appendChild(this.element);

            // Auto hide after duration
            if (this.options.duration > 0) {
                this.timeout = setTimeout(() => this.hide(), this.options.duration);
            }
        }

        hide() {
            if (this.timeout) {
                clearTimeout(this.timeout);
            }

            this.element.style.animation = 'fadeOut 0.3s ease';
            setTimeout(() => {
                this.element?.remove();
            }, 300);
        }
    };


    // ============================================
    // LOADING STATES
    // ============================================

    Components.Loading = {
        show: (element, options = {}) => {
            const config = {
                text: 'Loading...',
                overlay: true,
                spinner: true,
                ...options
            };

            const target = typeof element === 'string' ? document.querySelector(element) : element;
            if (!target) return;

            // Check if already loading
            if (target.querySelector('.loading-overlay')) return;

            const loadingHtml = `
                <div class="loading-overlay">
                    <div class="loading-content">
                        ${config.spinner ? '<div class="spinner animate-spin"></div>' : ''}
                        ${config.text ? `<div class="loading-text">${config.text}</div>` : ''}
                    </div>
                </div>
            `;

            // Add loading styles
            const loadingDiv = document.createElement('div');
            loadingDiv.innerHTML = loadingHtml;
            const overlay = loadingDiv.firstElementChild;
            
            overlay.style.cssText = `
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(255, 255, 255, 0.9);
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 100;
            `;

            // Make target relative if needed
            const position = window.getComputedStyle(target).position;
            if (position === 'static') {
                target.style.position = 'relative';
            }

            target.appendChild(overlay);
        },

        hide: (element) => {
            const target = typeof element === 'string' ? document.querySelector(element) : element;
            if (!target) return;

            const overlay = target.querySelector('.loading-overlay');
            if (overlay) {
                overlay.remove();
            }
        }
    };

    // ============================================
    // TABS COMPONENT
    // ============================================

    Components.Tabs = class {
        constructor(element, options = {}) {
            this.element = typeof element === 'string' ? document.querySelector(element) : element;
            this.options = {
                defaultTab: 0,
                onChange: null,
                ...options
            };

            this.activeTab = this.options.defaultTab;
            this.init();
        }

        init() {
            if (!this.element) return;
            
            this.tabs = this.element.querySelectorAll('[data-tab]');
            this.panels = this.element.querySelectorAll('[data-panel]');
            
            this.attachEvents();
            this.showTab(this.activeTab);
        }

        attachEvents() {
            this.tabs.forEach((tab, index) => {
                tab.addEventListener('click', (e) => {
                    e.preventDefault();
                    this.showTab(index);
                });

                // Keyboard navigation
                tab.addEventListener('keydown', (e) => {
                    let newIndex = -1;
                    
                    switch(e.key) {
                        case 'ArrowLeft':
                            newIndex = index - 1;
                            break;
                        case 'ArrowRight':
                            newIndex = index + 1;
                            break;
                        case 'Home':
                            newIndex = 0;
                            break;
                        case 'End':
                            newIndex = this.tabs.length - 1;
                            break;
                    }
                    
                    if (newIndex >= 0 && newIndex < this.tabs.length) {
                        e.preventDefault();
                        this.showTab(newIndex);
                        this.tabs[newIndex].focus();
                    }
                });
            });
        }

        showTab(index) {
            // Update tabs
            this.tabs.forEach((tab, i) => {
                if (i === index) {
                    tab.classList.add('active');
                    tab.setAttribute('aria-selected', 'true');
                    tab.setAttribute('tabindex', '0');
                } else {
                    tab.classList.remove('active');
                    tab.setAttribute('aria-selected', 'false');
                    tab.setAttribute('tabindex', '-1');
                }
            });

            // Update panels
            this.panels.forEach((panel, i) => {
                if (i === index) {
                    panel.classList.remove('d-none');
                    panel.setAttribute('aria-hidden', 'false');
                } else {
                    panel.classList.add('d-none');
                    panel.setAttribute('aria-hidden', 'true');
                }
            });

            this.activeTab = index;

            // Callback
            if (this.options.onChange) {
                this.options.onChange(index, this.tabs[index], this.panels[index]);
            }
        }
    };

    // ============================================
    // CONFIRM DIALOG
    // ============================================

    Components.confirm = (message, options = {}) => {
        return new Promise((resolve) => {
            const config = {
                title: 'Confirm',
                confirmText: 'Confirm',
                cancelText: 'Cancel',
                type: 'warning', // info, success, warning, danger
                ...options
            };

            const modal = new Components.Modal({
                title: config.title,
                content: `
                    <div class="confirm-message">
                        ${config.type ? `<div class="alert alert-${config.type}">${message}</div>` : message}
                    </div>
                `,
                size: 'small',
                buttons: [
                    {
                        text: config.cancelText,
                        class: 'btn-secondary',
                        action: 'cancel'
                    },
                    {
                        text: config.confirmText,
                        class: `btn-${config.type === 'danger' ? 'danger' : 'primary'}`,
                        action: 'confirm'
                    }
                ],
                onHide: () => {
                    resolve(false);
                    modal.destroy();
                }
            });

            modal.element.addEventListener('modal:action', (e) => {
                if (e.detail.action === 'confirm') {
                    resolve(true);
                } else {
                    resolve(false);
                }
                modal.hide();
                modal.destroy();
            });

            modal.show();
        });
    };

    // ============================================
    // INTERACTIVE UTILITIES
    // ============================================

    /**
     * Enhanced Table Search with Highlighting
     */
    Components.TableSearch = class {
        constructor(tableElement, options = {}) {
            this.table = tableElement;
            this.options = {
                searchColumns: 'all',
                highlightMatches: true,
                debounceDelay: 300,
                ...options
            };
            this.init();
        }

        init() {
            if (!this.table) return;
            
            this.rows = Array.from(this.table.querySelectorAll('tbody tr'));
            this.originalRows = this.rows.map(row => ({
                element: row,
                text: row.textContent.toLowerCase()
            }));
        }

        search(query) {
            const searchTerm = query.toLowerCase().trim();
            let visibleCount = 0;

            this.originalRows.forEach(({ element, text }) => {
                const matches = searchTerm === '' || text.includes(searchTerm);
                element.style.display = matches ? '' : 'none';
                
                if (matches) {
                    visibleCount++;
                    if (this.options.highlightMatches && searchTerm) {
                        this.highlightText(element, searchTerm);
                    } else {
                        this.removeHighlights(element);
                    }
                }
            });

            this.updateResultsCount(visibleCount, this.originalRows.length);
            return visibleCount;
        }

        highlightText(element, searchTerm) {
            const walker = document.createTreeWalker(
                element,
                NodeFilter.SHOW_TEXT,
                null,
                false
            );

            const textNodes = [];
            let node;
            while (node = walker.nextNode()) {
                textNodes.push(node);
            }

            textNodes.forEach(textNode => {
                const text = textNode.textContent;
                const regex = new RegExp(`(${searchTerm})`, 'gi');
                if (regex.test(text)) {
                    const highlightedText = text.replace(regex, '<mark>$1</mark>');
                    const wrapper = document.createElement('span');
                    wrapper.innerHTML = highlightedText;
                    textNode.parentNode.replaceChild(wrapper, textNode);
                }
            });
        }

        removeHighlights(element) {
            const marks = element.querySelectorAll('mark');
            marks.forEach(mark => {
                mark.replaceWith(mark.textContent);
            });
        }

        updateResultsCount(visible, total) {
            const counter = document.querySelector('[data-results-count]');
            if (counter) {
                counter.textContent = `Showing ${visible} of ${total} results`;
            }
        }
    };

    /**
     * Smart Form Validation
     */
    Components.FormValidator = class {
        constructor(formElement, options = {}) {
            this.form = formElement;
            this.options = {
                realTimeValidation: true,
                showSuccessIcons: true,
                customRules: {},
                ...options
            };
            this.init();
        }

        init() {
            if (!this.form) return;
            
            this.form.noValidate = true;
            this.setupValidation();
        }

        setupValidation() {
            const inputs = this.form.querySelectorAll('input, select, textarea');
            
            inputs.forEach(input => {
                if (this.options.realTimeValidation) {
                    input.addEventListener('blur', () => this.validateField(input));
                    input.addEventListener('input', 
                        Utils.debounce(() => this.validateField(input), 500)
                    );
                }
            });

            this.form.addEventListener('submit', (e) => {
                if (!this.validateForm()) {
                    e.preventDefault();
                    this.focusFirstError();
                }
            });
        }

        validateField(field) {
            const value = field.value.trim();
            const rules = this.getFieldRules(field);
            const errors = [];

            // Built-in HTML5 validation
            if (!field.checkValidity()) {
                errors.push(field.validationMessage);
            }

            // Custom validation rules
            rules.forEach(rule => {
                if (typeof rule.test === 'function' && !rule.test(value)) {
                    errors.push(rule.message);
                }
            });

            this.displayFieldValidation(field, errors);
            return errors.length === 0;
        }

        validateForm() {
            const inputs = this.form.querySelectorAll('input, select, textarea');
            let isValid = true;

            inputs.forEach(input => {
                if (!this.validateField(input)) {
                    isValid = false;
                }
            });

            return isValid;
        }

        displayFieldValidation(field, errors) {
            const container = field.closest('.form-group') || field.parentElement;
            const existingError = container.querySelector('.form-error');
            const existingIcon = container.querySelector('.form-validation-icon');

            // Remove existing validation elements
            if (existingError) existingError.remove();
            if (existingIcon) existingIcon.remove();

            if (errors.length > 0) {
                field.classList.add('is-invalid');
                field.classList.remove('is-valid');
                
                const errorDiv = document.createElement('div');
                errorDiv.className = 'form-error';
                errorDiv.textContent = errors[0];
                container.appendChild(errorDiv);

                const icon = document.createElement('i');
                icon.className = 'fas fa-exclamation-circle form-validation-icon invalid';
                if (container.style.position !== 'relative') {
                    container.style.position = 'relative';
                }
                container.appendChild(icon);
            } else if (field.value.trim()) {
                field.classList.remove('is-invalid');
                field.classList.add('is-valid');

                if (this.options.showSuccessIcons) {
                    const icon = document.createElement('i');
                    icon.className = 'fas fa-check-circle form-validation-icon valid';
                    if (container.style.position !== 'relative') {
                        container.style.position = 'relative';
                    }
                    container.appendChild(icon);
                }
            } else {
                field.classList.remove('is-invalid', 'is-valid');
            }
        }

        getFieldRules(field) {
            const rules = [];
            const customRule = this.options.customRules[field.name];
            
            if (customRule) {
                rules.push(customRule);
            }

            return rules;
        }

        focusFirstError() {
            const firstError = this.form.querySelector('.is-invalid');
            if (firstError) {
                firstError.focus();
                firstError.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        }
    };

    /**
     * Enhanced File Upload with Drag & Drop
     */
    Components.FileUpload = class {
        constructor(element, options = {}) {
            this.element = element;
            this.options = {
                maxFiles: 1,
                maxSize: 10 * 1024 * 1024, // 10MB
                allowedTypes: [],
                showPreview: true,
                ...options
            };
            this.files = [];
            this.init();
        }

        init() {
            if (!this.element) return;
            
            this.setupDropZone();
            this.setupFileInput();
        }

        setupDropZone() {
            const dropZone = this.element.querySelector('.file-upload-area');
            if (!dropZone) return;

            ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
                dropZone.addEventListener(eventName, (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                }, false);
            });

            ['dragenter', 'dragover'].forEach(eventName => {
                dropZone.addEventListener(eventName, () => {
                    dropZone.classList.add('dragover');
                }, false);
            });

            ['dragleave', 'drop'].forEach(eventName => {
                dropZone.addEventListener(eventName, () => {
                    dropZone.classList.remove('dragover');
                }, false);
            });

            dropZone.addEventListener('drop', (e) => {
                const files = Array.from(e.dataTransfer.files);
                this.handleFiles(files);
            }, false);

            dropZone.addEventListener('click', () => {
                const input = this.element.querySelector('.file-upload-input');
                if (input) input.click();
            });
        }

        setupFileInput() {
            const input = this.element.querySelector('.file-upload-input');
            if (!input) return;

            input.addEventListener('change', (e) => {
                const files = Array.from(e.target.files);
                this.handleFiles(files);
            });
        }

        handleFiles(files) {
            files.forEach(file => {
                if (this.validateFile(file)) {
                    this.addFile(file);
                }
            });
            this.updateDisplay();
        }

        validateFile(file) {
            if (this.options.maxSize && file.size > this.options.maxSize) {
                this.showError(`File too large: ${file.name} (max: ${this.formatSize(this.options.maxSize)})`);
                return false;
            }

            if (this.options.allowedTypes.length && !this.options.allowedTypes.includes(file.type)) {
                this.showError(`Invalid file type: ${file.name}`);
                return false;
            }

            return true;
        }

        addFile(file) {
            if (this.options.maxFiles === 1) {
                this.files = [file];
            } else if (this.files.length < this.options.maxFiles) {
                this.files.push(file);
            } else {
                this.showError(`Maximum ${this.options.maxFiles} files allowed`);
            }
        }

        formatSize(bytes) {
            if (bytes === 0) return '0 Bytes';
            const k = 1024;
            const sizes = ['Bytes', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
        }

        showError(message) {
            new Components.Toast({
                message,
                type: 'error',
                duration: 5000
            });
        }

        updateDisplay() {
            // Update file list display logic here
            const event = new CustomEvent('filesUpdated', {
                detail: { files: this.files }
            });
            this.element.dispatchEvent(event);
        }
    };

    /**
     * Keyboard Shortcuts Manager
     */
    Components.KeyboardShortcuts = class {
        constructor() {
            this.shortcuts = new Map();
            this.init();
        }

        init() {
            document.addEventListener('keydown', (e) => {
                const shortcut = this.getShortcutKey(e);
                const handler = this.shortcuts.get(shortcut);
                
                if (handler && this.shouldExecute(e)) {
                    e.preventDefault();
                    handler(e);
                }
            });
        }

        register(keys, handler, description = '') {
            const shortcut = this.normalizeShortcut(keys);
            this.shortcuts.set(shortcut, handler);
            
            // Store description for help system
            if (description) {
                handler.description = description;
                handler.keys = keys;
            }
        }

        getShortcutKey(e) {
            const parts = [];
            if (e.ctrlKey || e.metaKey) parts.push('ctrl');
            if (e.altKey) parts.push('alt');
            if (e.shiftKey) parts.push('shift');
            parts.push(e.key.toLowerCase());
            return parts.join('+');
        }

        normalizeShortcut(keys) {
            return keys.toLowerCase().replace(/\s/g, '');
        }

        shouldExecute(e) {
            // Don't execute shortcuts when typing in inputs
            const activeElement = document.activeElement;
            const editableElements = ['input', 'textarea', 'select'];
            const isEditable = editableElements.includes(activeElement.tagName.toLowerCase()) ||
                              activeElement.contentEditable === 'true';
            
            return !isEditable;
        }

        getRegisteredShortcuts() {
            const shortcuts = [];
            this.shortcuts.forEach((handler, key) => {
                if (handler.description) {
                    shortcuts.push({
                        keys: handler.keys,
                        description: handler.description
                    });
                }
            });
            return shortcuts;
        }
    };

    // Global keyboard shortcuts instance
    Components.shortcuts = new Components.KeyboardShortcuts();

    // ============================================
    // EXPORT COMPONENTS
    // ============================================

    // Export to global namespace
    window.Components = Components;
    window.Utils = Utils;

    // Also export for module systems
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = { Components, Utils };
    }

})(window);
