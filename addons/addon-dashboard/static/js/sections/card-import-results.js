/**
 * Card Import Results Modal
 * Phase Frontend 1: Display import results with export options
 * 
 * Features:
 * - Summary statistics
 * - Error list with details
 * - Export CSV/PDF buttons
 * - Retry options
 */

class ImportResultsModal {
    constructor(options = {}) {
        this.onRetry = options.onRetry || (() => {});
        this.onClose = options.onClose || (() => {});
        this.onExport = options.onExport || (() => {});
        
        this.modal = null;
        this.result = null;
    }
    
    show(result) {
        this.result = result;
        this.render();
        this.attachEventListeners();
    }
    
    render() {
        const overlay = document.createElement('div');
        overlay.className = 'modal-overlay card-import-results-modal';
        overlay.innerHTML = `
            <div class="modal-container">
                <div class="modal-header">
                    <h2>Résultats de l'import</h2>
                    <button type="button" class="btn btn-icon btn-close" data-action="close">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <line x1="18" y1="6" x2="6" y2="18"/>
                            <line x1="6" y1="6" x2="18" y2="18"/>
                        </svg>
                    </button>
                </div>
                
                <div class="modal-body">
                    <div class="results-summary">
                        <div class="summary-card summary-imported">
                            <div class="summary-icon">
                                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <polyline points="20 6 9 17 4 12"/>
                                </svg>
                            </div>
                            <div class="summary-content">
                                <div class="summary-label">Cartes importées</div>
                                <div class="summary-value" data-imported>${this.result.imported || 0}</div>
                            </div>
                        </div>
                        
                        <div class="summary-card summary-skipped">
                            <div class="summary-icon">
                                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <circle cx="12" cy="12" r="10"/>
                                    <line x1="12" y1="8" x2="12" y2="12"/>
                                    <line x1="12" y1="16" x2="12.01" y2="16"/>
                                </svg>
                            </div>
                            <div class="summary-content">
                                <div class="summary-label">Ignorées</div>
                                <div class="summary-value" data-skipped>${this.result.skipped || 0}</div>
                            </div>
                        </div>
                        
                        <div class="summary-card summary-errors ${this.hasErrors() ? 'has-errors' : ''}">
                            <div class="summary-icon">
                                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <circle cx="12" cy="12" r="10"/>
                                    <line x1="15" y1="9" x2="9" y2="15"/>
                                    <line x1="9" y1="9" x2="15" y2="15"/>
                                </svg>
                            </div>
                            <div class="summary-content">
                                <div class="summary-label">Erreurs</div>
                                <div class="summary-value" data-errors>${this.getErrorCount()}</div>
                            </div>
                        </div>
                        
                        <div class="summary-card summary-duration">
                            <div class="summary-icon">
                                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <circle cx="12" cy="12" r="10"/>
                                    <polyline points="12 6 12 12 16 14"/>
                                </svg>
                            </div>
                            <div class="summary-content">
                                <div class="summary-label">Durée</div>
                                <div class="summary-value">${this.formatDuration(this.result.duration_ms || 0)}</div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="results-details">
                        <div class="details-header">
                            <h3>Détails de l'import</h3>
                        </div>
                        
                        <div class="details-grid">
                            <div class="detail-item">
                                <span class="detail-label">Fichier</span>
                                <span class="detail-value">${this.result.file_name || '-'}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Format</span>
                                <span class="detail-value">${this.formatBadge(this.result.format_detected)}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Confiance</span>
                                <span class="detail-value">${this.formatConfidence(this.result.confidence)}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">ID Import</span>
                                <span class="detail-value code">${this.result.import_id || '-'}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Lignes détectées</span>
                                <span class="detail-value">${this.result.metadata?.row_count || '-'}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Encodage</span>
                                <span class="detail-value">${this.result.metadata?.encoding || '-'}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Séparateur</span>
                                <span class="detail-value">${this.formatSeparator(this.result.metadata?.separator)}</span>
                            </div>
                            <div class="detail-item">
                                <span class="detail-label">Qualité</span>
                                <span class="detail-value">${this.formatQuality(this.result.quality_score)}</span>
                            </div>
                        </div>
                    </div>
                    
                    ${this.hasErrors() ? this.renderErrorsSection() : ''}
                    
                    ${this.hasWarnings() ? this.renderWarningsSection() : ''}
                    
                    ${this.hasAlerts() ? this.renderAlertsSection() : ''}
                </div>
                
                <div class="modal-footer">
                    <div class="footer-actions">
                        <div class="export-actions">
                            <button type="button" class="btn btn-secondary" data-action="export-csv">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                                    <polyline points="7 10 12 15 17 10"/>
                                    <line x1="12" y1="15" x2="12" y2="3"/>
                                </svg>
                                Export CSV
                            </button>
                            <button type="button" class="btn btn-secondary" data-action="export-pdf">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                                    <polyline points="14 2 14 8 20 8"/>
                                    <line x1="16" y1="13" x2="8" y2="13"/>
                                    <line x1="16" y1="17" x2="8" y2="17"/>
                                    <polyline points="10 9 9 9 8 9"/>
                                </svg>
                                Export PDF
                            </button>
                        </div>
                        
                        <div class="action-actions">
                            ${this.hasErrors() ? `
                                <button type="button" class="btn btn-warning" data-action="retry-errors">
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="1 4 1 10 7 10"/>
                                        <polyline points="23 20 23 14 17 14"/>
                                        <path d="M20.49 9A9 9 0 0 0 5.64 5.64L1 10m22 4l-4.64 4.36A9 9 0 0 1 3.51 15"/>
                                    </svg>
                                    Réessayer les erreurs
                                </button>
                            ` : ''}
                            
                            <button type="button" class="btn btn-primary" data-action="close">
                                Fermer
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(overlay);
        this.modal = overlay;
    }
    
    renderErrorsSection() {
        const errors = this.result.errors || [];
        const displayErrors = errors.slice(0, 20); // Show first 20
        
        return `
            <div class="results-section results-errors">
                <div class="section-header">
                    <h3>Erreurs</h3>
                    <span class="badge badge-danger">${errors.length}</span>
                </div>
                
                <div class="errors-list">
                    ${displayErrors.map((error, index) => `
                        <div class="error-item">
                            <span class="error-number">#${index + 1}</span>
                            <span class="error-message">${this.escapeHtml(error)}</span>
                        </div>
                    `).join('')}
                    
                    ${errors.length > 20 ? `
                        <div class="errors-more">
                            ... et ${errors.length - 20} autres erreurs
                        </div>
                    ` : ''}
                </div>
            </div>
        `;
    }
    
    renderWarningsSection() {
        const warnings = this.result.warnings || [];
        
        return `
            <div class="results-section results-warnings">
                <div class="section-header">
                    <h3>Avertissements</h3>
                    <span class="badge badge-warning">${warnings.length}</span>
                </div>
                
                <div class="warnings-list">
                    ${warnings.map((warning, index) => `
                        <div class="warning-item">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <circle cx="12" cy="12" r="10"/>
                                <line x1="12" y1="8" x2="12" y2="12"/>
                                <line x1="12" y1="16" x2="12.01" y2="16"/>
                            </svg>
                            <span>${this.escapeHtml(warning)}</span>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }
    
    renderAlertsSection() {
        const alerts = this.result.alerts || [];
        
        return `
            <div class="results-section results-alerts">
                <div class="section-header">
                    <h3>Alertes</h3>
                    <span class="badge badge-info">${alerts.length}</span>
                </div>
                
                <div class="alerts-list">
                    ${alerts.map(alert => `
                        <div class="alert-item alert-item-${alert.severity || 'info'}">
                            <div class="alert-header">
                                <span class="alert-title">${this.escapeHtml(alert.title || alert.type || 'Alerte')}</span>
                                <span class="badge badge-${alert.severity || 'info'}">${alert.severity || 'Info'}</span>
                            </div>
                            <p class="alert-message">${this.escapeHtml(alert.message || '')}</p>
                            ${alert.suggestion ? `
                                <p class="alert-suggestion">
                                    <strong>Suggestion:</strong> ${this.escapeHtml(alert.suggestion)}
                                </p>
                            ` : ''}
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }
    
    attachEventListeners() {
        // Close button
        this.modal.querySelectorAll('[data-action="close"]').forEach(btn => {
            btn.addEventListener('click', () => this.close());
        });
        
        // Export CSV
        this.modal.querySelector('[data-action="export-csv"]')?.addEventListener('click', () => {
            this.exportResults('csv');
        });
        
        // Export PDF
        this.modal.querySelector('[data-action="export-pdf"]')?.addEventListener('click', () => {
            this.exportResults('pdf');
        });
        
        // Retry errors
        this.modal.querySelector('[data-action="retry-errors"]')?.addEventListener('click', () => {
            this.retryErrors();
        });
        
        // Close on overlay click
        this.modal.addEventListener('click', (e) => {
            if (e.target === this.modal) {
                this.close();
            }
        });
        
        // Keyboard shortcuts
        document.addEventListener('keydown', this.handleKeydown.bind(this));
    }
    
    handleKeydown(e) {
        if (e.key === 'Escape') {
            this.close();
        }
    }
    
    exportResults(format) {
        if (format === 'csv') {
            this.exportCSV();
        } else if (format === 'pdf') {
            this.exportPDF();
        }
        this.onExport(format);
    }
    
    exportCSV() {
        // Generate CSV report
        const rows = [
            ['Métrique', 'Valeur'],
            ['Fichier', this.result.file_name || ''],
            ['Format', this.result.format_detected || ''],
            ['Cartes importées', this.result.imported || 0],
            ['Cartes ignorées', this.result.skipped || 0],
            ['Erreurs', this.getErrorCount()],
            ['Durée (ms)', this.result.duration_ms || 0],
            ['ID Import', this.result.import_id || ''],
            [],
            ['Erreurs détaillées'],
            ...(this.result.errors || []).map((e, i) => [`#${i + 1}`, e])
        ];
        
        const csv = rows.map(row => 
            row.map(cell => `"${String(cell).replace(/"/g, '""')}"`).join(',')
        ).join('\n');
        
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `import_results_${this.result.import_id || Date.now()}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    }
    
    exportPDF() {
        // For PDF, we'll trigger the backend export
        const importId = this.result.import_id;
        if (importId) {
            window.open(`/api/card-checker/cards/import/report?import_id=${importId}&format=pdf`, '_blank');
        } else {
            alert('ID d\'import non disponible pour l\'export PDF');
        }
    }
    
    retryErrors() {
        this.close();
        this.onRetry(this.result);
    }
    
    close() {
        document.removeEventListener('keydown', this.handleKeydown.bind(this));
        if (this.modal && this.modal.parentNode) {
            this.modal.parentNode.removeChild(this.modal);
        }
        this.modal = null;
        this.onClose();
    }
    
    hasErrors() {
        return this.getErrorCount() > 0;
    }
    
    hasWarnings() {
        return this.result.warnings && this.result.warnings.length > 0;
    }
    
    hasAlerts() {
        return this.result.alerts && this.result.alerts.length > 0;
    }
    
    getErrorCount() {
        if (Array.isArray(this.result.errors)) {
            return this.result.errors.length;
        }
        return 0;
    }
    
    formatBadge(format) {
        const colors = {
            'emoji_kv': 'purple',
            'csv_comma': 'blue',
            'csv_pipe': 'blue',
            'csv_semicolon': 'blue',
            'json': 'green',
            'excel': 'green'
        };
        
        const color = colors[format] || 'gray';
        const name = format.replace('_', ' ');
        
        return `<span class="badge badge-${color}">${name}</span>`;
    }
    
    formatConfidence(confidence) {
        if (typeof confidence !== 'number') return '-';
        
        const percentage = Math.round(confidence * 100);
        let color = 'secondary';
        let label = 'Faible';
        
        if (confidence >= 0.8) {
            color = 'success';
            label = 'Élevée';
        } else if (confidence >= 0.5) {
            color = 'warning';
            label = 'Moyenne';
        }
        
        return `<span class="badge badge-${color}">${percentage}% (${label})</span>`;
    }
    
    formatSeparator(separator) {
        if (!separator) return '-';
        
        const names = {
            ',': 'Virgule (,)',
            '|': 'Pipe (|)',
            ';': 'Point-virgule (;)',
            '\t': 'Tabulation',
            ' ': 'Espace'
        };
        
        return names[separator] || `"${separator}"`;
    }
    
    formatQuality(score) {
        if (typeof score !== 'number') return '-';
        
        const percentage = Math.round(score * 100);
        let color = 'danger';
        let label = 'Faible';
        
        if (score >= 0.8) {
            color = 'success';
            label = 'Excellente';
        } else if (score >= 0.6) {
            color = 'success';
            label = 'Bonne';
        } else if (score >= 0.4) {
            color = 'warning';
            label = 'Moyenne';
        }
        
        return `<span class="badge badge-${color}">${label} (${percentage}%)</span>`;
    }
    
    formatDuration(ms) {
        const seconds = Math.floor(ms / 1000);
        const minutes = Math.floor(seconds / 60);
        
        if (minutes > 0) {
            return `${minutes}m ${seconds % 60}s`;
        }
        return `${seconds}s`;
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = ImportResultsModal;
}
