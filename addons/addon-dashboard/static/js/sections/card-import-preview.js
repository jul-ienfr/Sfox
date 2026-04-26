/**
 * Card Import Preview Modal
 * Phase Frontend 1: Preview and edit card data before import
 * 
 * Features:
 * - Table view with editable cells
 * - Column mapping dropdowns
 * - Visual validation (green/red rows)
 * - Pagination for large datasets
 */

class ImportPreviewModal {
    constructor(options = {}) {
        this.onConfirm = options.onConfirm || (() => {});
        this.onCancel = options.onCancel || (() => {});
        this.onMappingChange = options.onMappingChange || (() => {});
        this.maxPreviewRows = options.maxPreviewRows || 100;
        
        this.currentData = [];
        this.detectedFields = [];
        this.fieldMapping = {};
        this.validationResults = [];
        
        this.modal = null;
        this.table = null;
        this.currentPage = 1;
        this.rowsPerPage = 20;
    }
    
    show(analysisResult) {
        this.currentData = analysisResult.sample_rows || [];
        this.detectedFields = analysisResult.detected_fields || [];
        
        // Auto-detect field mapping
        this.detectFieldMapping();
        
        this.render();
        this.attachEventListeners();
        
        // Validate initial data
        this.validateAllRows();
    }
    
    detectFieldMapping() {
        // Try to map detected fields to standard card fields
        const standardFields = ['number', 'expiry', 'cvv', 'name', 'address', 'zip', 'country'];
        const fieldAliases = {
            'card': ['card', 'numero', 'number', 'cc', 'pan', 'num', 'carte'],
            'expiry': ['expiry', 'exp', 'expiration', 'date', 'valid', 'validite'],
            'cvv': ['cvv', 'cvc', 'sec', 'security', 'code'],
            'name': ['name', 'nom', 'holder', 'titulaire', 'proprietaire'],
            'address': ['address', 'addr', 'adresse', 'voie'],
            'zip': ['zip', 'postal', 'code', 'cp'],
            'country': ['country', 'pays']
        };
        
        this.fieldMapping = {};
        
        for (const [standardField, aliases] of Object.entries(fieldAliases)) {
            for (const detected of this.detectedFields) {
                const normalized = detected.toLowerCase().replace(/[^a-z0-9]/g, '');
                if (aliases.some(alias => normalized.includes(alias))) {
                    this.fieldMapping[detected] = standardField;
                    break;
                }
            }
        }
        
        // Map remaining fields to their original name
        for (const field of this.detectedFields) {
            if (!this.fieldMapping[field]) {
                this.fieldMapping[field] = field;
            }
        }
    }
    
    render() {
        // Create modal overlay
        const overlay = document.createElement('div');
        overlay.className = 'modal-overlay card-import-preview-modal';
        overlay.innerHTML = `
            <div class="modal-container modal-large">
                <div class="modal-header">
                    <h2>Prévisualisation de l'import</h2>
                    <button type="button" class="btn btn-icon btn-close" data-action="close">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <line x1="18" y1="6" x2="6" y2="18"/>
                            <line x1="6" y1="6" x2="18" y2="18"/>
                        </svg>
                    </button>
                </div>
                
                <div class="modal-body">
                    <div class="preview-toolbar">
                        <div class="preview-info">
                            <span class="preview-count">${this.currentData.length} lignes détectées</span>
                            <span class="preview-fields">${this.detectedFields.length} colonnes</span>
                        </div>
                        <div class="preview-actions">
                            <button type="button" class="btn btn-sm btn-secondary" data-action="toggle-all-invalid">
                                Afficher uniquement les erreurs
                            </button>
                            <button type="button" class="btn btn-sm btn-secondary" data-action="auto-fix">
                                Corrections automatiques
                            </button>
                            <button type="button" class="btn btn-sm btn-secondary" data-action="export-preview">
                                Exporter la prévisualisation
                            </button>
                        </div>
                    </div>
                    
                    <div class="preview-table-container">
                        <table class="preview-table" data-preview-table>
                            <thead>
                                <tr>
                                    <th class="row-number">#</th>
                                    ${this.detectedFields.map((field, index) => `
                                        <th data-field="${field}" data-index="${index}">
                                            <div class="th-content">
                                                <span class="field-name">${field}</span>
                                                <select class="field-mapping" data-mapping="${field}">
                                                    <option value="">Non mappé</option>
                                                    <option value="number">Numéro</option>
                                                    <option value="expiry">Expiration</option>
                                                    <option value="cvv">CVV</option>
                                                    <option value="name">Titulaire</option>
                                                    <option value="address">Adresse</option>
                                                    <option value="zip">Code postal</option>
                                                    <option value="country">Pays</option>
                                                    <option value="${field}">Garder "${field}"</option>
                                                </select>
                                            </div>
                                        </th>
                                    `).join('')}
                                    <th class="validation-header">Statut</th>
                                </tr>
                            </thead>
                            <tbody data-preview-body>
                                <!-- Rows will be rendered here -->
                            </tbody>
                        </table>
                    </div>
                    
                    <div class="preview-pagination">
                        <div class="pagination-info">
                            Affichage de <span data-pagination-start>1</span> à <span data-pagination-end>${Math.min(this.rowsPerPage, this.currentData.length)}</span>
                            sur ${this.currentData.length} lignes
                        </div>
                        <div class="pagination-controls">
                            <button type="button" class="btn btn-sm btn-secondary" data-action="prev-page" ${this.currentPage === 1 ? 'disabled' : ''}>
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <polyline points="15 18 9 12 15 6"/>
                                </svg>
                                Précédent
                            </button>
                            <span class="page-indicator">Page <span data-current-page>1</span> / <span data-total-pages>${Math.ceil(this.currentData.length / this.rowsPerPage)}</span></span>
                            <button type="button" class="btn btn-sm btn-secondary" data-action="next-page" ${this.currentPage * this.rowsPerPage >= this.currentData.length ? 'disabled' : ''}>
                                Suivant
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <polyline points="9 18 15 12 9 6"/>
                                </svg>
                            </button>
                        </div>
                    </div>
                    
                    <div class="preview-summary">
                        <div class="summary-stats">
                            <div class="stat-item stat-valid">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <polyline points="20 6 9 17 4 12"/>
                                </svg>
                                <span data-valid-count>0</span> valides
                            </div>
                            <div class="stat-item stat-warning">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <circle cx="12" cy="12" r="10"/>
                                    <line x1="12" y1="8" x2="12" y2="12"/>
                                    <line x1="12" y1="16" x2="12.01" y2="16"/>
                                </svg>
                                <span data-warning-count>0</span> avertissements
                            </div>
                            <div class="stat-item stat-invalid">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <circle cx="12" cy="12" r="10"/>
                                    <line x1="15" y1="9" x2="9" y2="15"/>
                                    <line x1="9" y1="9" x2="15" y2="15"/>
                                </svg>
                                <span data-invalid-count>0</span> erreurs
                            </div>
                        </div>
                    </div>
                </div>
                
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-action="cancel">Annuler</button>
                    <button type="button" class="btn btn-primary" data-action="confirm">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="20 6 9 17 4 12"/>
                        </svg>
                        Importer <span data-confirm-count>0</span> cartes
                    </button>
                </div>
            </div>
        `;
        
        document.body.appendChild(overlay);
        this.modal = overlay;
        
        // Initialize field mappings
        this.initFieldMappings();
        
        // Render table rows
        this.renderTableRows();
    }
    
    initFieldMappings() {
        const selects = this.modal.querySelectorAll('.field-mapping');
        selects.forEach(select => {
            const field = select.dataset.mapping;
            const mappedTo = this.fieldMapping[field];
            if (mappedTo) {
                select.value = mappedTo;
            }
        });
    }
    
    renderTableRows(showOnlyInvalid = false) {
        const tbody = this.modal.querySelector('[data-preview-body]');
        
        // Calculate pagination
        const startIndex = (this.currentPage - 1) * this.rowsPerPage;
        const endIndex = Math.min(startIndex + this.rowsPerPage, this.currentData.length);
        
        let rowsToRender = this.currentData.slice(startIndex, endIndex);
        
        // Filter by validation status if needed
        if (showOnlyInvalid) {
            rowsToRender = rowsToRender.filter((_, index) => {
                const globalIndex = startIndex + index;
                return this.validationResults[globalIndex]?.status === 'invalid';
            });
        }
        
        tbody.innerHTML = rowsToRender.map((row, displayIndex) => {
            const globalIndex = startIndex + displayIndex;
            const validation = this.validationResults[globalIndex] || { status: 'unknown', errors: [] };
            const rowClass = validation.status === 'valid' ? 'row-valid' : 
                           validation.status === 'warning' ? 'row-warning' : 
                           validation.status === 'invalid' ? 'row-invalid' : '';
            
            return `
                <tr data-row-index="${globalIndex}" class="${rowClass}">
                    <td class="row-number">${globalIndex + 1}</td>
                    ${this.detectedFields.map(field => `
                        <td data-field="${field}" contenteditable="true">
                            ${this.escapeHtml(row[field] || '')}
                        </td>
                    `).join('')}
                    <td class="validation-cell">
                        ${this.renderValidationStatus(validation)}
                    </td>
                </tr>
            `;
        }).join('');
        
        // Update pagination info
        this.modal.querySelector('[data-pagination-start]').textContent = startIndex + 1;
        this.modal.querySelector('[data-pagination-end]').textContent = endIndex;
        this.modal.querySelector('[data-current-page]').textContent = this.currentPage;
        this.modal.querySelector('[data-total-pages]').textContent = Math.ceil(this.currentData.length / this.rowsPerPage);
        
        // Update button states
        this.modal.querySelector('[data-action="prev-page"]').disabled = this.currentPage === 1;
        this.modal.querySelector('[data-action="next-page"]').disabled = endIndex >= this.currentData.length;
    }
    
    renderValidationStatus(validation) {
        if (validation.status === 'valid') {
            return `
                <span class="validation-badge badge-success" title="Carte valide">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="20 6 9 17 4 12"/>
                    </svg>
                </span>
            `;
        }
        
        if (validation.status === 'warning') {
            return `
                <span class="validation-badge badge-warning" title="${validation.errors.join(', ')}">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="10"/>
                        <line x1="12" y1="8" x2="12" y2="12"/>
                        <line x1="12" y1="16" x2="12.01" y2="16"/>
                    </svg>
                    ${validation.errors.length}
                </span>
            `;
        }
        
        if (validation.status === 'invalid') {
            return `
                <span class="validation-badge badge-danger" title="${validation.errors.join(', ')}">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="10"/>
                        <line x1="15" y1="9" x2="9" y2="15"/>
                        <line x1="9" y1="9" x2="15" y2="15"/>
                    </svg>
                    ${validation.errors.length}
                </span>
            `;
        }
        
        return `<span class="validation-badge badge-secondary">?</span>`;
    }
    
    validateAllRows() {
        this.validationResults = this.currentData.map((row, index) => {
            return this.validateRow(row, index);
        });
        
        // Update stats
        const validCount = this.validationResults.filter(v => v.status === 'valid').length;
        const warningCount = this.validationResults.filter(v => v.status === 'warning').length;
        const invalidCount = this.validationResults.filter(v => v.status === 'invalid').length;
        
        this.modal.querySelector('[data-valid-count]').textContent = validCount;
        this.modal.querySelector('[data-warning-count]').textContent = warningCount;
        this.modal.querySelector('[data-invalid-count]').textContent = invalidCount;
        this.modal.querySelector('[data-confirm-count]').textContent = validCount + warningCount;
        
        // Re-render table
        this.renderTableRows();
    }
    
    validateRow(row, index) {
        const errors = [];
        const warnings = [];
        
        // Find mapped fields
        const numberField = this.getMappedFieldName('number');
        const expiryField = this.getMappedFieldName('expiry');
        const cvvField = this.getMappedFieldName('cvv');
        
        // Validate card number
        if (numberField && row[numberField]) {
            const number = String(row[numberField]).replace(/\D/g, '');
            if (number.length < 13 || number.length > 19) {
                errors.push('Numéro invalide');
            } else if (!this.luhnCheck(number)) {
                warnings.push('Checksum Luhn invalide');
            }
        } else if (numberField) {
            errors.push('Numéro manquant');
        }
        
        // Validate expiry
        if (expiryField && row[expiryField]) {
            const expiry = this.parseExpiry(row[expiryField]);
            if (!expiry) {
                errors.push('Date invalide');
            } else if (this.isExpired(expiry)) {
                errors.push('Carte expirée');
            }
        } else if (expiryField) {
            errors.push('Expiration manquante');
        }
        
        // Validate CVV
        if (cvvField && row[cvvField]) {
            const cvv = String(row[cvvField]).trim();
            if (cvv.length < 3 || cvv.length > 4) {
                warnings.push('CVV suspect');
            }
        } else if (cvvField) {
            warnings.push('CVV manquant');
        }
        
        // Determine status
        let status = 'valid';
        if (errors.length > 0) {
            status = 'invalid';
        } else if (warnings.length > 0) {
            status = 'warning';
        }
        
        return { status, errors, warnings };
    }
    
    getMappedFieldName(targetField) {
        for (const [source, mapped] of Object.entries(this.fieldMapping)) {
            if (mapped === targetField) {
                return source;
            }
        }
        return null;
    }
    
    luhnCheck(number) {
        let sum = 0;
        let isEven = false;
        
        for (let i = number.length - 1; i >= 0; i--) {
            let digit = parseInt(number.charAt(i), 10);
            
            if (isEven) {
                digit *= 2;
                if (digit > 9) {
                    digit -= 9;
                }
            }
            
            sum += digit;
            isEven = !isEven;
        }
        
        return sum % 10 === 0;
    }
    
    parseExpiry(value) {
        // Try various formats
        const patterns = [
            /(\d{2})\/(\d{2,4})/,           // MM/YY or MM/YYYY
            /(\d{2})-(\d{2,4})/,           // MM-YY or MM-YYYY
            /(\d{4})/,                     // MMYY
            /(\d{2})(\d{2})/               # MMYY (no separator)
        ];
        
        for (const pattern of patterns) {
            const match = String(value).match(pattern);
            if (match) {
                let month = parseInt(match[1], 10);
                let year = parseInt(match[2], 10);
                
                // Handle 2-digit years
                if (year < 100) {
                    year += 2000;
                }
                
                if (month >= 1 && month <= 12 && year >= 2000 && year <= 2100) {
                    return { month, year };
                }
            }
        }
        
        return null;
    }
    
    isExpired(expiry) {
        const now = new Date();
        const currentYear = now.getFullYear();
        const currentMonth = now.getMonth() + 1;
        
        return expiry.year < currentYear || 
               (expiry.year === currentYear && expiry.month < currentMonth);
    }
    
    attachEventListeners() {
        // Close button
        this.modal.querySelector('[data-action="close"]').addEventListener('click', () => this.close());
        this.modal.querySelector('[data-action="cancel"]').addEventListener('click', () => this.cancel());
        
        // Confirm button
        this.modal.querySelector('[data-action="confirm"]').addEventListener('click', () => this.confirm());
        
        // Pagination
        this.modal.querySelector('[data-action="prev-page"]').addEventListener('click', () => this.previousPage());
        this.modal.querySelector('[data-action="next-page"]').addEventListener('click', () => this.nextPage());
        
        // Field mapping changes
        this.modal.querySelectorAll('.field-mapping').forEach(select => {
            select.addEventListener('change', (e) => {
                const field = e.target.dataset.mapping;
                const mappedTo = e.target.value;
                this.fieldMapping[field] = mappedTo;
                this.onMappingChange(this.fieldMapping);
                this.validateAllRows();
            });
        });
        
        // Cell edits
        this.modal.querySelector('[data-preview-table]').addEventListener('blur', (e) => {
            if (e.target.matches('[contenteditable]')) {
                const cell = e.target;
                const rowIndex = parseInt(cell.closest('tr').dataset.rowIndex);
                const field = cell.dataset.field;
                const value = cell.textContent;
                
                // Update data
                this.currentData[rowIndex][field] = value;
                
                // Re-validate
                this.validateAllRows();
            }
        }, true);
        
        // Toggle invalid rows
        this.modal.querySelector('[data-action="toggle-all-invalid"]')?.addEventListener('click', (e) => {
            const isFiltered = e.target.classList.contains('active');
            e.target.classList.toggle('active');
            this.renderTableRows(!isFiltered);
        });
        
        // Auto-fix
        this.modal.querySelector('[data-action="auto-fix"]')?.addEventListener('click', () => this.autoFix());
        
        // Export preview
        this.modal.querySelector('[data-action="export-preview"]')?.addEventListener('click', () => this.exportPreview());
        
        // Close on overlay click
        this.modal.addEventListener('click', (e) => {
            if (e.target === this.modal) {
                this.cancel();
            }
        });
        
        // Keyboard shortcuts
        document.addEventListener('keydown', this.handleKeydown.bind(this));
    }
    
    previousPage() {
        if (this.currentPage > 1) {
            this.currentPage--;
            this.renderTableRows();
        }
    }
    
    nextPage() {
        const maxPage = Math.ceil(this.currentData.length / this.rowsPerPage);
        if (this.currentPage < maxPage) {
            this.currentPage++;
            this.renderTableRows();
        }
    }
    
    autoFix() {
        // Common fixes for card data
        this.currentData = this.currentData.map(row => {
            const fixed = { ...row };
            
            // Clean card number
            for (const [field, mapped] of Object.entries(this.fieldMapping)) {
                if (mapped === 'number' && fixed[field]) {
                    fixed[field] = String(fixed[field]).replace(/\D/g, '');
                }
                
                // Fix common OCR errors
                if (mapped === 'number' && fixed[field]) {
                    fixed[field] = fixed[field]
                        .replace(/O/g, '0')
                        .replace(/I/g, '1')
                        .replace(/S/g, '5')
                        .replace(/B/g, '8');
                }
            }
            
            return fixed;
        });
        
        this.renderTableRows();
        this.validateAllRows();
    }
    
    exportPreview() {
        const csv = [
            this.detectedFields.join(','),
            ...this.currentData.map(row => 
                this.detectedFields.map(field => {
                    const value = String(row[field] || '').replace(/"/g, '""');
                    return `"${value}"`;
                }).join(',')
            )
        ].join('\n');
        
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `import_preview_${Date.now()}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    }
    
    confirm() {
        const result = {
            data: this.currentData,
            mapping: this.fieldMapping,
            validation: this.validationResults
        };
        
        this.close();
        this.onConfirm(result);
    }
    
    cancel() {
        this.close();
        this.onCancel();
    }
    
    close() {
        document.removeEventListener('keydown', this.handleKeydown.bind(this));
        if (this.modal && this.modal.parentNode) {
            this.modal.parentNode.removeChild(this.modal);
        }
        this.modal = null;
    }
    
    handleKeydown(e) {
        if (e.key === 'Escape') {
            this.cancel();
        }
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = ImportPreviewModal;
}
