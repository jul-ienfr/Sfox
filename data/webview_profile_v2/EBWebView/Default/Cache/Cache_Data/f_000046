/**
 * Audit Logs & Compliance Section - Dashboard Integration
 * Journalisation et conformité des actions
 * 
 * Hérite de SectionBase pour les fonctionnalités communes
 */

class AuditSection extends SectionBase {
    constructor(container) {
        super(container, 'audit', {
            autoRefresh: false
        });
        this.config = {};
        this.logs = [];
        this.stats = {};
        this.currentPage = 1;
        this.totalPages = 1;
    }

    async init() {
        await this.render();
        await this.loadData();
        this.setupEventListeners();
    }

    /**
     * Charge toutes les données
     */
    async loadData() {
        await Promise.all([
            this.loadConfig(),
            this.loadLogs(),
            this.loadStats()
        ]);
    }

    async render() {
        this.container.innerHTML = `
            <div class="audit-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📋 Audit Logs & Conformité</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="export-logs">
                                <i class="icon-download"></i> Exporter
                            </button>
                            <button class="btn-primary" id="toggle-audit">
                                <i class="icon-power"></i> <span id="audit-status">Désactivé</span>
                            </button>
                        </div>
                    </div>

                    <!-- Stats Overview -->
                    <div class="audit-stats">
                        <div class="stat-card">
                            <div class="stat-label">Événements Loggés</div>
                            <div class="stat-value" id="total-logs">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Warnings (24h)</div>
                            <div class="stat-value warning" id="warnings-24h">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Erreurs (24h)</div>
                            <div class="stat-value error" id="errors-24h">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Score Conformité</div>
                            <div class="stat-value" id="compliance-score">--%</div>
                        </div>
                    </div>

                    <!-- Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration</h4>
                        </div>
                        <form id="audit-form" class="form-grid">
                            <div class="form-group">
                                <label>Niveau de logging</label>
                                <select name="log_level">
                                    <option value="info">Info</option>
                                    <option value="warning">Warning</option>
                                    <option value="error">Error</option>
                                    <option value="critical">Critical</option>
                                    <option value="debug">Debug</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Rétention (jours)</label>
                                <input type="number" name="retention_days" value="90" min="1" max="365">
                            </div>

                            <div class="form-group">
                                <label>Taille max fichier (MB)</label>
                                <input type="number" name="max_file_size" value="100" min="1" max="1000">
                            </div>

                            <div class="form-group">
                                <label>Rotation fichiers</label>
                                <select name="rotation_mode">
                                    <option value="daily">Quotidienne</option>
                                    <option value="weekly">Hebdomadaire</option>
                                    <option value="monthly">Mensuelle</option>
                                    <option value="size">Par taille</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="log_api_calls" checked>
                                    Logger les appels API
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="log_user_actions" checked>
                                    Logger les actions utilisateur
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="log_config_changes" checked>
                                    Logger les changements de config
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="log_security_events" checked>
                                    Logger les événements de sécurité
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_encryption">
                                    Chiffrer les logs sensibles
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_remote_logging">
                                    Envoi vers serveur distant
                                </label>
                            </div>

                            <div class="form-group remote-logging-group hidden">
                                <label>URL du serveur</label>
                                <input type="url" name="remote_url" placeholder="https://logs.example.com">
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                        </form>
                    </div>

                    <!-- Filters & Search -->
                    <div class="logs-filters">
                        <div class="subsection-header">
                            <h4>🔍 Journaux d'Audit</h4>
                        </div>
                        <div class="filters-bar">
                            <select id="level-filter" class="filter-select">
                                <option value="">Tous les niveaux</option>
                                <option value="debug">🔧 Debug</option>
                                <option value="info">ℹ️ Info</option>
                                <option value="warning">⚠️ Warning</option>
                                <option value="error">❌ Error</option>
                                <option value="critical">🔴 Critical</option>
                            </select>

                            <select id="category-filter" class="filter-select">
                                <option value="">Toutes catégories</option>
                                <option value="api">API</option>
                                <option value="user">Utilisateur</option>
                                <option value="config">Configuration</option>
                                <option value="security">Sécurité</option>
                                <option value="checkout">Checkout</option>
                                <option value="system">Système</option>
                            </select>

                            <input type="text" id="logs-search" placeholder="Rechercher dans les logs..." class="search-input">

                            <div class="date-range">
                                <input type="date" id="date-from" class="date-input">
                                <span>à</span>
                                <input type="date" id="date-to" class="date-input">
                            </div>

                            <button class="btn-secondary" id="apply-filters">🔍 Filtrer</button>
                            <button class="btn-secondary" id="clear-filters">🗑️ Effacer</button>
                        </div>
                    </div>

                    <!-- Logs List -->
                    <div class="logs-panel">
                        <div class="logs-list" id="logs-list">
                            <div class="loading">Chargement des logs...</div>
                        </div>
                        <div class="pagination" id="logs-pagination">
                            <button class="btn-secondary" id="logs-prev" disabled>← Précédent</button>
                            <span class="page-info" id="page-info">Page 1</span>
                            <button class="btn-secondary" id="logs-next">Suivant →</button>
                        </div>
                    </div>

                    <!-- Compliance Checklist -->
                    <div class="compliance-panel">
                        <div class="subsection-header">
                            <h4>✅ Checklist Conformité RGPD</h4>
                        </div>
                        <div class="compliance-list" id="compliance-list">
                            <div class="compliance-item">
                                <div class="compliance-check">
                                    <input type="checkbox" id="check-consent" disabled checked>
                                    <label for="check-consent">Consentement utilisateur</label>
                                </div>
                                <span class="compliance-status ok">✓</span>
                            </div>
                            <div class="compliance-item">
                                <div class="compliance-check">
                                    <input type="checkbox" id="check-data-minimization" disabled checked>
                                    <label for="check-data-minimization">Minimisation des données</label>
                                </div>
                                <span class="compliance-status ok">✓</span>
                            </div>
                            <div class="compliance-item">
                                <div class="compliance-check">
                                    <input type="checkbox" id="check-encryption" disabled>
                                    <label for="check-encryption">Chiffrement des données</label>
                                </div>
                                <span class="compliance-status warning">⚠</span>
                            </div>
                            <div class="compliance-item">
                                <div class="compliance-check">
                                    <input type="checkbox" id="check-access-control" disabled checked>
                                    <label for="check-access-control">Contrôle d'accès</label>
                                </div>
                                <span class="compliance-status ok">✓</span>
                            </div>
                            <div class="compliance-item">
                                <div class="compliance-check">
                                    <input type="checkbox" id="check-audit-trail" disabled checked>
                                    <label for="check-audit-trail">Traçabilité des actions</label>
                                </div>
                                <span class="compliance-status ok">✓</span>
                            </div>
                            <div class="compliance-item">
                                <div class="compliance-check">
                                    <input type="checkbox" id="check-data-retention" disabled checked>
                                    <label for="check-data-retention">Politique de rétention</label>
                                </div>
                                <span class="compliance-status ok">✓</span>
                            </div>
                        </div>
                        <button class="btn-secondary" id="run-compliance-check">🔍 Vérifier la Conformité</button>
                    </div>

                    <!-- Data Management -->
                    <div class="data-management-panel">
                        <div class="subsection-header">
                            <h4>🗂️ Gestion des Logs</h4>
                        </div>
                        <div class="data-stats">
                            <div class="data-stat">
                                <span class="stat-label">Taille totale:</span>
                                <span class="stat-value" id="logs-size">-- MB</span>
                            </div>
                            <div class="data-stat">
                                <span class="stat-label">Fichiers logs:</span>
                                <span class="stat-value" id="logs-files">--</span>
                            </div>
                            <div class="data-stat">
                                <span class="stat-label">Plus ancien log:</span>
                                <span class="stat-value" id="oldest-log">--</span>
                            </div>
                        </div>
                        <div class="data-actions">
                            <button class="btn-secondary" id="archive-old-logs">📦 Archiver anciens logs</button>
                            <button class="btn-secondary" id="cleanup-logs">🧹 Nettoyer</button>
                            <button class="btn-danger" id="purge-logs">🗑️ Purger tous les logs</button>
                        </div>
                    </div>

                    <!-- Log Detail Modal -->
                    <div id="log-detail-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4>Détail du Log</h4>
                                <button class="modal-close" id="close-log-modal">&times;</button>
                            </div>
                            <div class="log-detail" id="log-detail-content">
                                <!-- Log details will be inserted here -->
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/audit/config');
            this.config = data.config || {};
            this.populateForm();
            this.updateAuditStatus();
            this.toggleRemoteLogging();
        } catch (error) {
            console.error('Erreur chargement config audit:', error);
        }
    }

    populateForm() {
        const form = this.$('#audit-form');
        if (!form) return;
        
        Object.keys(this.config).forEach(key => {
            const field = form.elements[key];
            if (field) {
                if (field.type === 'checkbox') {
                    field.checked = this.config[key];
                } else {
                    field.value = this.config[key];
                }
            }
        });
    }

    updateAuditStatus() {
        const status = this.$('#audit-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    toggleRemoteLogging() {
        const enabled = this.$('[name="enable_remote_logging"]')?.checked;
        this.$('.remote-logging-group')?.classList.toggle('hidden', !enabled);
    }

    async loadStats() {
        try {
            const data = await this.apiGet('/api/audit/stats');
            this.stats = data;
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement stats audit:', error);
        }
    }

    updateStats() {
        const totalLogs = this.$('#total-logs');
        const warnings24h = this.$('#warnings-24h');
        const errors24h = this.$('#errors-24h');
        const complianceScore = this.$('#compliance-score');
        
        if (totalLogs) totalLogs.textContent = this.stats.total_logs || 0;
        if (warnings24h) warnings24h.textContent = this.stats.warnings_24h || 0;
        if (errors24h) errors24h.textContent = this.stats.errors_24h || 0;
        if (complianceScore) complianceScore.textContent = (this.stats.compliance_score || 0) + '%';

        // Data management stats
        const logsSize = this.$('#logs-size');
        const logsFiles = this.$('#logs-files');
        const oldestLog = this.$('#oldest-log');
        
        if (logsSize) logsSize.textContent = this.formatBytes(this.stats.logs_size || 0);
        if (logsFiles) logsFiles.textContent = this.stats.logs_files || 0;
        if (oldestLog) {
            oldestLog.textContent = this.stats.oldest_log 
                ? this.formatDate(this.stats.oldest_log, { hour: undefined, minute: undefined }) 
                : 'N/A';
        }
    }

    formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    async loadLogs(page = 1) {
        try {
            const level = this.$('#level-filter')?.value || '';
            const category = this.$('#category-filter')?.value || '';
            const search = this.$('#logs-search')?.value || '';
            const dateFrom = this.$('#date-from')?.value || '';
            const dateTo = this.$('#date-to')?.value || '';

            const params = new URLSearchParams({
                page,
                level,
                category,
                search,
                date_from: dateFrom,
                date_to: dateTo
            });

            const data = await this.apiGet(`/api/audit/logs?${params}`);
            this.logs = data.logs || [];
            this.renderLogs();
            this.updatePagination(data.page || 1, data.total_pages || 1);
        } catch (error) {
            console.error('Erreur chargement logs:', error);
        }
    }

    renderLogs() {
        const list = this.$('#logs-list');
        if (!list) return;

        if (this.logs.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun log trouvé</div>';
            return;
        }

        list.innerHTML = this.logs.map(log => `
            <div class="log-item ${log.level}" data-log-id="${log.id}">
                <div class="log-icon">${this.getLogIcon(log.level)}</div>
                <div class="log-content">
                    <div class="log-header">
                        <span class="log-level ${log.level}">${this.escapeHtml(log.level.toUpperCase())}</span>
                        <span class="log-category">${this.escapeHtml(log.category)}</span>
                        <span class="log-timestamp">${this.formatDate(log.timestamp)}</span>
                    </div>
                    <div class="log-message">${this.escapeHtml(log.message)}</div>
                    ${log.user ? `<div class="log-user">Utilisateur: ${this.escapeHtml(log.user)}</div>` : ''}
                </div>
                <div class="log-actions">
                    <button class="btn-secondary btn-sm" data-action="view-log">👁️ Détails</button>
                </div>
            </div>
        `).join('');
    }

    getLogIcon(level) {
        const icons = {
            'debug': '🔧',
            'info': 'ℹ️',
            'warning': '⚠️',
            'error': '❌',
            'critical': '🔴'
        };
        return icons[level] || '📝';
    }

    updatePagination(page, totalPages) {
        const pageInfo = this.$('#page-info');
        const prevBtn = this.$('#logs-prev');
        const nextBtn = this.$('#logs-next');
        
        if (pageInfo) pageInfo.textContent = `Page ${page} / ${totalPages}`;
        if (prevBtn) prevBtn.disabled = page <= 1;
        if (nextBtn) nextBtn.disabled = page >= totalPages;
        
        this.currentPage = page;
        this.totalPages = totalPages;
    }

    setupEventListeners() {
        // Toggle audit
        this.$('#toggle-audit')?.addEventListener('click', () => {
            this.toggleAudit();
        });

        // Save config
        this.$('#audit-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Remote logging toggle
        this.$('[name="enable_remote_logging"]')?.addEventListener('change', () => {
            this.toggleRemoteLogging();
        });

        // Apply filters
        this.$('#apply-filters')?.addEventListener('click', () => {
            this.loadLogs(1);
        });

        // Clear filters
        this.$('#clear-filters')?.addEventListener('click', () => {
            const levelFilter = this.$('#level-filter');
            const categoryFilter = this.$('#category-filter');
            const logsSearch = this.$('#logs-search');
            const dateFrom = this.$('#date-from');
            const dateTo = this.$('#date-to');
            
            if (levelFilter) levelFilter.value = '';
            if (categoryFilter) categoryFilter.value = '';
            if (logsSearch) logsSearch.value = '';
            if (dateFrom) dateFrom.value = '';
            if (dateTo) dateTo.value = '';
            
            this.loadLogs(1);
        });

        // Pagination
        this.$('#logs-prev')?.addEventListener('click', () => {
            if (this.currentPage > 1) this.loadLogs(this.currentPage - 1);
        });

        this.$('#logs-next')?.addEventListener('click', () => {
            if (this.currentPage < this.totalPages) this.loadLogs(this.currentPage + 1);
        });

        // Export logs
        this.$('#export-logs')?.addEventListener('click', () => {
            this.exportLogs();
        });

        // Compliance check
        this.$('#run-compliance-check')?.addEventListener('click', () => {
            this.runComplianceCheck();
        });

        // Data management
        this.$('#archive-old-logs')?.addEventListener('click', () => {
            this.archiveOldLogs();
        });

        this.$('#cleanup-logs')?.addEventListener('click', () => {
            this.cleanupLogs();
        });

        this.$('#purge-logs')?.addEventListener('click', () => {
            this.purgeLogs();
        });

        // Close modal
        this.$('#close-log-modal')?.addEventListener('click', () => {
            this.hideLogModal();
        });

        // View log details - using delegate from SectionBase
        this.delegate('click', '[data-action="view-log"]', (e, target) => {
            const item = target.closest('[data-log-id]');
            const logId = item?.dataset.logId;
            if (logId) {
                this.viewLogDetails(logId);
            }
        });
    }

    async toggleAudit() {
        const isActive = this.config.active;

        try {
            await this.apiPost('/api/audit/toggle', { active: !isActive });
            this.config.active = !isActive;
            this.updateAuditStatus();
            this.showSuccess(`Audit ${isActive ? 'désactivé' : 'activé'}`);
        } catch (error) {
            console.error('Erreur toggle audit:', error);
        }
    }

    async saveConfig() {
        const form = this.$('#audit-form');
        if (!form) return;
        
        const config = this.getFormData(form);

        try {
            await this.apiPost('/api/audit/config', config);
            this.config = config;
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    viewLogDetails(logId) {
        const log = this.logs.find(l => l.id === logId);
        if (!log) return;

        const modal = this.$('#log-detail-modal');
        const content = this.$('#log-detail-content');

        if (!content) return;

        content.innerHTML = `
            <div class="log-detail-section">
                <div class="detail-row">
                    <span class="detail-label">Niveau:</span>
                    <span class="detail-value ${log.level}">${this.escapeHtml(log.level.toUpperCase())}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">Catégorie:</span>
                    <span class="detail-value">${this.escapeHtml(log.category)}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">Timestamp:</span>
                    <span class="detail-value">${this.formatDate(log.timestamp)}</span>
                </div>
                ${log.user ? `
                <div class="detail-row">
                    <span class="detail-label">Utilisateur:</span>
                    <span class="detail-value">${this.escapeHtml(log.user)}</span>
                </div>
                ` : ''}
                <div class="detail-row">
                    <span class="detail-label">Message:</span>
                    <span class="detail-value">${this.escapeHtml(log.message)}</span>
                </div>
                ${log.data ? `
                <div class="detail-row full">
                    <span class="detail-label">Données:</span>
                    <pre class="detail-data">${this.escapeHtml(JSON.stringify(log.data, null, 2))}</pre>
                </div>
                ` : ''}
                ${log.stack_trace ? `
                <div class="detail-row full">
                    <span class="detail-label">Stack Trace:</span>
                    <pre class="detail-stack">${this.escapeHtml(log.stack_trace)}</pre>
                </div>
                ` : ''}
            </div>
        `;

        modal?.classList.remove('hidden');
    }

    hideLogModal() {
        this.$('#log-detail-modal')?.classList.add('hidden');
    }

    async exportLogs() {
        try {
            const response = await fetch('/api/audit/export');
            const blob = await response.blob();
            
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `audit_logs_${new Date().toISOString().slice(0, 10)}.csv`;
            a.click();
            window.URL.revokeObjectURL(url);

            this.showSuccess('Export terminé');
        } catch (error) {
            console.error('Erreur export:', error);
            this.showToastError('Erreur export');
        }
    }

    async runComplianceCheck() {
        try {
            const data = await this.apiPost('/api/audit/compliance-check', {});
            this.showSuccess(`Score de conformité: ${data.score}%`);
            await this.loadStats();
        } catch (error) {
            console.error('Erreur compliance check:', error);
        }
    }

    async archiveOldLogs() {
        if (!confirm('Archiver les logs plus anciens que la période de rétention ?')) return;

        try {
            await this.apiPost('/api/audit/archive', {});
            await this.loadStats();
            this.showSuccess('Logs archivés');
        } catch (error) {
            console.error('Erreur archivage:', error);
        }
    }

    async cleanupLogs() {
        if (!confirm('Nettoyer les logs obsolètes ?')) return;

        try {
            await this.apiPost('/api/audit/cleanup', {});
            await this.loadStats();
            await this.loadLogs(1);
            this.showSuccess('Nettoyage effectué');
        } catch (error) {
            console.error('Erreur nettoyage:', error);
        }
    }

    async purgeLogs() {
        if (!confirm('⚠️ ATTENTION: Supprimer TOUS les logs ? Cette action est irréversible.')) return;

        try {
            await this.apiPost('/api/audit/purge', {});
            await this.loadStats();
            await this.loadLogs(1);
            this.showSuccess('Logs purgés');
        } catch (error) {
            console.error('Erreur purge:', error);
        }
    }
}

window.AuditSection = AuditSection;
