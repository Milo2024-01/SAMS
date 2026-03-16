/**
 * SAMS - Scholarship Application Management System
 * Main JavaScript File
 */

document.addEventListener('DOMContentLoaded', function() {
    // Initialize all modules
    initSidebar();
    initDropdowns();
    initAlerts();
    initFileUpload();
    initFormValidation();
    initSignatureCanvas();
    initProgressSteps();
    initSearchFilter();
    initNotifications();
    initPasswordToggle();
    initDynamicContent();
});

/**
 * Sidebar Toggle (Mobile)
 */
function initSidebar() {
    const mobileToggle = document.querySelector('.mobile-menu-toggle');
    const sidebar = document.querySelector('.sidebar');
    const overlay = document.createElement('div');
    overlay.className = 'sidebar-overlay';
    
    if (mobileToggle && sidebar) {
        document.body.appendChild(overlay);
        
        mobileToggle.addEventListener('click', function() {
            sidebar.classList.toggle('open');
            overlay.classList.toggle('active');
        });
        
        overlay.addEventListener('click', function() {
            sidebar.classList.remove('open');
            overlay.classList.remove('active');
        });
    }
    
    // Add overlay styles dynamically
    const style = document.createElement('style');
    style.textContent = `
        .sidebar-overlay {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.5);
            z-index: 99;
            opacity: 0;
            visibility: hidden;
            transition: all 0.2s ease;
        }
        .sidebar-overlay.active {
            opacity: 1;
            visibility: visible;
        }
    `;
    document.head.appendChild(style);
}

/**
 * Dropdown Menus (Notifications & User)
 */
function initDropdowns() {
    const dropdowns = document.querySelectorAll('.notification-dropdown, .user-dropdown');
    
    dropdowns.forEach(dropdown => {
        const btn = dropdown.querySelector('button');
        const menu = dropdown.querySelector('.notification-menu, .user-menu');
        
        if (btn && menu) {
            btn.addEventListener('click', function(e) {
                e.stopPropagation();
                
                // Close other dropdowns
                dropdowns.forEach(d => {
                    const m = d.querySelector('.notification-menu, .user-menu');
                    if (m && m !== menu) {
                        m.classList.remove('show');
                    }
                });
                
                menu.classList.toggle('show');
            });
        }
    });
    
    // Close dropdowns when clicking outside
    document.addEventListener('click', function() {
        dropdowns.forEach(dropdown => {
            const menu = dropdown.querySelector('.notification-menu, .user-menu');
            if (menu) {
                menu.classList.remove('show');
            }
        });
    });
}

/**
 * Alert Dismissal
 */
function initAlerts() {
    // Only target alerts inside .flash-messages for auto-dismiss
    const flashAlerts = document.querySelectorAll('.flash-messages .alert');

    flashAlerts.forEach(alert => {
        const closeBtn = alert.querySelector('.alert-close');

        if (closeBtn) {
            closeBtn.addEventListener('click', function() {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-10px)';
                setTimeout(() => {
                    alert.remove();
                }, 200);
            });
        }

        // Auto-dismiss flash messages after 5 seconds
        setTimeout(() => {
            if (alert.parentNode) {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-10px)';
                setTimeout(() => {
                    if (alert.parentNode) {
                        alert.remove();
                    }
                }, 200);
            }
        }, 5000);
    });

    // Close button only (no auto-dismiss) for persistent inline alerts outside flash-messages
    const inlineAlerts = document.querySelectorAll('.alert:not(.flash-messages .alert)');
    inlineAlerts.forEach(alert => {
        const closeBtn = alert.querySelector('.alert-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', function() {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-10px)';
                setTimeout(() => { alert.remove(); }, 200);
            });
        }
    });
}

/**
 * File Upload with Preview
 */
function initFileUpload() {
    const uploadAreas = document.querySelectorAll('.file-upload-area');
    
    uploadAreas.forEach(area => {
        const input = area.querySelector('input[type="file"]');
        const previewContainer = area.closest('.form-group')?.querySelector('.file-preview');
        
        if (!input) return;
        
        // Drag and drop styling
        ['dragenter', 'dragover'].forEach(eventType => {
            area.addEventListener(eventType, function(e) {
                e.preventDefault();
                area.classList.add('dragover');
            });
        });
        
        ['dragleave', 'drop'].forEach(eventType => {
            area.addEventListener(eventType, function(e) {
                e.preventDefault();
                area.classList.remove('dragover');
            });
        });
        
        // File selection
        input.addEventListener('change', function() {
            const file = this.files[0];
            if (file) {
                showFilePreview(area, file, previewContainer);
            }
        });
    });
}

function showFilePreview(area, file, previewContainer) {
    // If there's a dedicated preview container
    if (previewContainer) {
        previewContainer.innerHTML = `
            <i class="fas ${getFileIcon(file.type)}"></i>
            <span class="file-name">${file.name}</span>
            <small class="text-muted">(${formatFileSize(file.size)})</small>
            <button type="button" class="remove-file" onclick="removeFile(this)">
                <i class="fas fa-times"></i>
            </button>
        `;
        previewContainer.style.display = 'flex';
        return;
    }
    
    // Otherwise, show preview in the upload area
    const placeholder = area.querySelector('.upload-placeholder');
    if (placeholder) {
        placeholder.innerHTML = `
            <i class="fas ${getFileIcon(file.type)}"></i>
            <p class="file-name">${file.name}</p>
            <small class="text-muted">${formatFileSize(file.size)}</small>
            <button type="button" class="btn btn-sm btn-secondary" onclick="resetFileUpload(this)">
                Change file
            </button>
        `;
    }
}

function getFileIcon(mimeType) {
    if (mimeType.startsWith('image/')) return 'fa-image';
    if (mimeType === 'application/pdf') return 'fa-file-pdf';
    if (mimeType.includes('word')) return 'fa-file-word';
    return 'fa-file';
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function removeFile(btn) {
    const previewContainer = btn.closest('.file-preview');
    const formGroup = btn.closest('.form-group');
    const input = formGroup?.querySelector('input[type="file"]');
    
    if (input) input.value = '';
    if (previewContainer) previewContainer.style.display = 'none';
}

function resetFileUpload(btn) {
    const area = btn.closest('.file-upload-area');
    const input = area?.querySelector('input[type="file"]');
    const placeholder = area?.querySelector('.upload-placeholder');
    
    if (input) input.value = '';
    if (placeholder) {
        placeholder.innerHTML = `
            <i class="fas fa-cloud-upload-alt"></i>
            <p>Drag & drop your file here or <span>browse</span></p>
            <span class="file-types">Supported: PDF, DOC, DOCX, PNG, JPG (Max 16MB)</span>
        `;
    }
}

/**
 * Form Validation
 */
function initFormValidation() {
    const forms = document.querySelectorAll('form[data-validate]');
    
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const requiredFields = form.querySelectorAll('[required]');
            let isValid = true;
            
            requiredFields.forEach(field => {
                removeFieldError(field);
                
                if (!field.value.trim()) {
                    isValid = false;
                    showFieldError(field, 'This field is required');
                }
            });
            
            // Email validation
            const emailFields = form.querySelectorAll('input[type="email"]');
            emailFields.forEach(field => {
                if (field.value && !isValidEmail(field.value)) {
                    isValid = false;
                    showFieldError(field, 'Please enter a valid email address');
                }
            });
            
            // Password confirmation
            const password = form.querySelector('input[name="password"]');
            const confirmPassword = form.querySelector('input[name="confirm_password"]');
            if (password && confirmPassword) {
                if (password.value !== confirmPassword.value) {
                    isValid = false;
                    showFieldError(confirmPassword, 'Passwords do not match');
                }
            }
            
            if (!isValid) {
                e.preventDefault();
            }
        });
    });
}

function showFieldError(field, message) {
    field.classList.add('error');
    const errorEl = document.createElement('span');
    errorEl.className = 'field-error';
    errorEl.textContent = message;
    field.parentNode.appendChild(errorEl);
    
    // Add error styles
    field.style.borderColor = '#ef4444';
}

function removeFieldError(field) {
    field.classList.remove('error');
    field.style.borderColor = '';
    const errorEl = field.parentNode.querySelector('.field-error');
    if (errorEl) errorEl.remove();
}

function isValidEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

/**
 * Signature Canvas
 */
function initSignatureCanvas() {
    const canvas = document.getElementById('signatureCanvas');
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    let isDrawing = false;
    let lastX = 0;
    let lastY = 0;
    
    // Set canvas size
    canvas.width = canvas.offsetWidth;
    canvas.height = canvas.offsetHeight || 200;
    
    // Set drawing styles
    ctx.strokeStyle = '#111827';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    
    function getCoordinates(e) {
        const rect = canvas.getBoundingClientRect();
        const scaleX = canvas.width / rect.width;
        const scaleY = canvas.height / rect.height;
        
        if (e.touches) {
            return {
                x: (e.touches[0].clientX - rect.left) * scaleX,
                y: (e.touches[0].clientY - rect.top) * scaleY
            };
        }
        return {
            x: (e.clientX - rect.left) * scaleX,
            y: (e.clientY - rect.top) * scaleY
        };
    }
    
    function startDrawing(e) {
        isDrawing = true;
        const coords = getCoordinates(e);
        lastX = coords.x;
        lastY = coords.y;
    }
    
    function draw(e) {
        if (!isDrawing) return;
        e.preventDefault();
        
        const coords = getCoordinates(e);
        
        ctx.beginPath();
        ctx.moveTo(lastX, lastY);
        ctx.lineTo(coords.x, coords.y);
        ctx.stroke();
        
        lastX = coords.x;
        lastY = coords.y;
    }
    
    function stopDrawing() {
        isDrawing = false;
        updateSignatureData();
    }
    
    function updateSignatureData() {
        const signatureInput = document.getElementById('signatureData');
        if (signatureInput && !isCanvasEmpty(canvas)) {
            signatureInput.value = canvas.toDataURL('image/png');
        }
    }
    
    function isCanvasEmpty(canvas) {
        const ctx = canvas.getContext('2d');
        const pixelBuffer = new Uint32Array(
            ctx.getImageData(0, 0, canvas.width, canvas.height).data.buffer
        );
        return !pixelBuffer.some(color => color !== 0);
    }
    
    // Mouse events
    canvas.addEventListener('mousedown', startDrawing);
    canvas.addEventListener('mousemove', draw);
    canvas.addEventListener('mouseup', stopDrawing);
    canvas.addEventListener('mouseout', stopDrawing);
    
    // Touch events
    canvas.addEventListener('touchstart', startDrawing);
    canvas.addEventListener('touchmove', draw);
    canvas.addEventListener('touchend', stopDrawing);
    
    // Clear button
    const clearBtn = document.getElementById('clearSignature');
    if (clearBtn) {
        clearBtn.addEventListener('click', function() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            const signatureInput = document.getElementById('signatureData');
            if (signatureInput) signatureInput.value = '';
        });
    }
}

/**
 * Progress Steps Animation
 */
function initProgressSteps() {
    const steps = document.querySelectorAll('.progress-steps .step');
    
    steps.forEach((step, index) => {
        step.style.animationDelay = `${index * 0.1}s`;
    });
}

/**
 * Search & Filter
 */
function initSearchFilter() {
    const searchInput = document.querySelector('.search-input');
    const filterBtns = document.querySelectorAll('.filter-btn');
    
    // Filter buttons
    filterBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            // Remove active from siblings
            this.closest('.filter-buttons')
                ?.querySelectorAll('.filter-btn')
                .forEach(b => b.classList.remove('active'));
            
            // Add active to clicked
            this.classList.add('active');
            
            // Get filter value
            const filter = this.dataset.filter;
            filterItems(filter);
        });
    });
    
    // Search input
    if (searchInput) {
        let debounceTimer;
        searchInput.addEventListener('input', function() {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                const query = this.value.toLowerCase();
                searchItems(query);
            }, 300);
        });
    }
}

function filterItems(filter) {
    const items = document.querySelectorAll('[data-status]');
    
    items.forEach(item => {
        if (filter === 'all' || item.dataset.status === filter) {
            item.style.display = '';
        } else {
            item.style.display = 'none';
        }
    });
}

function searchItems(query) {
    const items = document.querySelectorAll('.searchable-item');
    
    items.forEach(item => {
        const text = item.textContent.toLowerCase();
        if (text.includes(query)) {
            item.style.display = '';
        } else {
            item.style.display = 'none';
        }
    });
}

/**
 * Notifications
 */
function initNotifications() {
    const markAllBtn = document.querySelector('.mark-all-read');
    
    if (markAllBtn) {
        markAllBtn.addEventListener('click', function() {
            fetch('/api/notifications/mark-all-read', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    document.querySelectorAll('.notification-item.unread')
                        .forEach(item => item.classList.remove('unread'));
                    
                    const badge = document.querySelector('.notification-badge');
                    if (badge) badge.remove();
                }
            })
            .catch(err => console.error('Error marking notifications as read:', err));
        });
    }
}

/**
 * Password Toggle
 */
function initPasswordToggle() {
    const toggleBtns = document.querySelectorAll('.password-toggle');
    
    toggleBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const input = this.parentElement.querySelector('input');
            const icon = this.querySelector('i');
            
            if (input.type === 'password') {
                input.type = 'text';
                icon.classList.remove('fa-eye');
                icon.classList.add('fa-eye-slash');
            } else {
                input.type = 'password';
                icon.classList.remove('fa-eye-slash');
                icon.classList.add('fa-eye');
            }
        });
    });
}

/**
 * Dynamic Content Loading
 */
function initDynamicContent() {
    // Confirm delete actions
    document.querySelectorAll('[data-confirm]').forEach(element => {
        element.addEventListener('click', function(e) {
            const message = this.dataset.confirm || 'Are you sure you want to proceed?';
            if (!confirm(message)) {
                e.preventDefault();
            }
        });
    });
    
    // Initialize tooltips
    document.querySelectorAll('[data-tooltip]').forEach(element => {
        element.addEventListener('mouseenter', function() {
            const tooltip = document.createElement('div');
            tooltip.className = 'tooltip';
            tooltip.textContent = this.dataset.tooltip;
            document.body.appendChild(tooltip);
            
            const rect = this.getBoundingClientRect();
            tooltip.style.top = `${rect.top - tooltip.offsetHeight - 5}px`;
            tooltip.style.left = `${rect.left + (rect.width - tooltip.offsetWidth) / 2}px`;
        });
        
        element.addEventListener('mouseleave', function() {
            document.querySelector('.tooltip')?.remove();
        });
    });
    
    // Add tooltip styles
    const style = document.createElement('style');
    style.textContent = `
        .tooltip {
            position: fixed;
            background: #111827;
            color: white;
            padding: 0.5rem 0.75rem;
            border-radius: 4px;
            font-size: 0.75rem;
            z-index: 1000;
            pointer-events: none;
        }
    `;
    document.head.appendChild(style);
}

/**
 * Utility Functions
 */

// Format currency
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-PH', {
        style: 'currency',
        currency: 'PHP'
    }).format(amount);
}

// Format date
function formatDate(date) {
    return new Intl.DateTimeFormat('en-PH', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    }).format(new Date(date));
}

// Show toast notification
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
        <i class="fas ${type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : 'fa-info-circle'}"></i>
        <span>${message}</span>
    `;
    
    // Add toast styles
    toast.style.cssText = `
        position: fixed;
        bottom: 20px;
        right: 20px;
        background: ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#3b82f6'};
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 8px;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        z-index: 1000;
        animation: slideIn 0.3s ease;
    `;
    
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Add animation keyframes
const animationStyles = document.createElement('style');
animationStyles.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(animationStyles);

/**
 * OCR Preview Animation
 */
function animateOCRExtraction() {
    const ocrFields = document.querySelectorAll('.ocr-field');
    
    ocrFields.forEach((field, index) => {
        field.style.opacity = '0';
        field.style.transform = 'translateY(10px)';
        
        setTimeout(() => {
            field.style.transition = 'all 0.3s ease';
            field.style.opacity = '1';
            field.style.transform = 'translateY(0)';
        }, index * 100);
    });
}

/**
 * Form Character Counter
 */
function initCharacterCounter(inputId, maxLength) {
    const input = document.getElementById(inputId);
    if (!input) return;
    
    const counter = document.createElement('span');
    counter.className = 'char-counter';
    counter.style.cssText = `
        display: block;
        text-align: right;
        font-size: 0.75rem;
        color: #9ca3af;
        margin-top: 0.25rem;
    `;
    input.parentNode.appendChild(counter);
    
    function updateCounter() {
        const remaining = maxLength - input.value.length;
        counter.textContent = `${input.value.length} / ${maxLength}`;
        counter.style.color = remaining < 50 ? '#f59e0b' : remaining < 20 ? '#ef4444' : '#9ca3af';
    }
    
    input.addEventListener('input', updateCounter);
    updateCounter();
}

/**
 * Interview Scheduling - Date/Time Picker Enhancement
 */
function initDateTimePicker() {
    const dateInput = document.querySelector('input[type="date"]');
    const timeInput = document.querySelector('input[type="time"]');
    
    if (dateInput) {
        // Set minimum date to today
        const today = new Date().toISOString().split('T')[0];
        dateInput.setAttribute('min', today);
    }
    
    if (timeInput) {
        // Default time slot suggestions
        timeInput.addEventListener('focus', function() {
            // Could add time slot suggestions UI here
        });
    }
}

/**
 * Table Sorting
 */
function initTableSort() {
    const sortableHeaders = document.querySelectorAll('th[data-sortable]');
    
    sortableHeaders.forEach(header => {
        header.style.cursor = 'pointer';
        header.addEventListener('click', function() {
            const table = this.closest('table');
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));
            const columnIndex = Array.from(this.parentNode.children).indexOf(this);
            const isAscending = this.dataset.sort !== 'asc';
            
            rows.sort((a, b) => {
                const aVal = a.children[columnIndex].textContent.trim();
                const bVal = b.children[columnIndex].textContent.trim();
                
                // Check if numeric
                const aNum = parseFloat(aVal);
                const bNum = parseFloat(bVal);
                
                if (!isNaN(aNum) && !isNaN(bNum)) {
                    return isAscending ? aNum - bNum : bNum - aNum;
                }
                
                return isAscending 
                    ? aVal.localeCompare(bVal) 
                    : bVal.localeCompare(aVal);
            });
            
            // Update sort indicators
            sortableHeaders.forEach(h => {
                h.dataset.sort = '';
                const icon = h.querySelector('.sort-icon');
                if (icon) icon.remove();
            });
            
            this.dataset.sort = isAscending ? 'asc' : 'desc';
            const icon = document.createElement('i');
            icon.className = `fas fa-sort-${isAscending ? 'up' : 'down'} sort-icon`;
            icon.style.marginLeft = '0.5rem';
            this.appendChild(icon);
            
            // Reorder rows
            rows.forEach(row => tbody.appendChild(row));
        });
    });
}

/**
 * Print Report
 */
function printReport() {
    window.print();
}

/**
 * Export to CSV
 */
function exportTableToCSV(tableId, filename) {
    const table = document.getElementById(tableId);
    if (!table) return;
    
    const rows = table.querySelectorAll('tr');
    const csv = [];
    
    rows.forEach(row => {
        const cols = row.querySelectorAll('td, th');
        const rowData = [];
        cols.forEach(col => {
            let text = col.textContent.trim();
            // Escape quotes
            text = text.replace(/"/g, '""');
            rowData.push(`"${text}"`);
        });
        csv.push(rowData.join(','));
    });
    
    const csvContent = csv.join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = filename || 'export.csv';
    link.click();
}

/**
 * Lazy Load Images
 */
function initLazyLoad() {
    const images = document.querySelectorAll('img[data-src]');
    
    const imageObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const img = entry.target;
                img.src = img.dataset.src;
                img.removeAttribute('data-src');
                observer.unobserve(img);
            }
        });
    });
    
    images.forEach(img => imageObserver.observe(img));
}

// Initialize lazy loading
initLazyLoad();
initDateTimePicker();
initTableSort();
