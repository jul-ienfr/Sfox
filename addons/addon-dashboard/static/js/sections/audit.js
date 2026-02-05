/**
 * Audit Logs & Compliance Section - Dashboard Integration
 * Journalisation et conformité des actions
 */

export class AuditSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.logs = [];
        this.stats = {};
        this.currentPage = 1;
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadLogs();
        await this.loadStats();
        this.setupEventListeners();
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
            const response = await fetch('/api/audit/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
            this.updateAuditStatus();
            this.toggleRemoteLogging();
        } catch (error) {
            console.error('Erreur chargement config audit:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('audit-form');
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
        const status = document.getElementById('audit-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    toggleRemoteLogging() {
        const enabled = document.querySelector('[name="enable_remote_logging"]')?.checked;
        this.container.querySelector('.remote-logging-group')?.classList.toggle('hidden', !enabled);
    }

    async loadStats() {
        try {
            const response = await fetch('/api/audit/stats');
            const data = await response.json();
            this.stats = data;
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement stats audit:', error);
        }
    }

    updateStats() {
        document.getElementById('total-logs').textContent = this.stats.total_logs || 0;
        document.getElementById('warnings-24h').textContent = this.stats.warnings_24h || 0;
        document.getElementById('errors-24h').textContent = this.stats.errors_24h || 0;
        document.getElementById('compliance-score').textContent = (this.stats.compliance_score || 0) + '%';

        // Data management stats
        document.getElementById('logs-size').textContent = 
            this.formatBytes(this.stats.logs_size || 0);
        document.getElementById('logs-files').textContent = this.stats.logs_files || 0;
        document.getElementById('oldest-log').textContent = 
            this.stats.oldest_log ? new Date(this.stats.oldest_log).toLocaleDateString('fr-FR') : 'N/A';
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
            const level = document.getElementById('level-filter')?.value || '';
            const category = document.getElementById('category-filter')?.value || '';
            const search = document.getElementById('logs-search')?.value || '';
            const dateFrom = document.getElementById('date-from')?.value || '';
            const dateTo = document.getElementById('date-to')?.value || '';

            const params = new URLSearchParams({
                page,
                level,
                category,
                search,
                date_from: dateFrom,
                date_to: dateTo
            });

            const response = await fetch(`/api/audit/logs?${params}`);
            const data = await response.json();
            this.logs = data.logs || [];
            this.renderLogs();
            this.updatePagination(data.page || 1, data.total_pages || 1);
        } catch (error) {
            console.error('Erreur chargement logs:', error);
        }
    }

    renderLogs() {
        const list = document.getElementById('logs-list');

        if (this.logs.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun log trouvé</div>';
            return;
        }

        list.innerHTML = this.logs.map(log => `
            <div class="log-item ${log.level}" data-log-id="${log.id}">
                <div class="log-icon">${this.getLogIcon(log.level)}</div>
                <div class="log-content">
                    <div class="log-header">
                        <span class="log-level ${log.level}">${log.level.toUpperCase()}</span>
                        <span class="log-category">${log.category}</span>
                        <span class="log-timestamp">${new Date(log.timestamp).toLocaleString('fr-FR')}</span>
                    </div>
                    <div class="log-message">${log.message}</div>
                    ${log.user ? `<div class="log-user">Utilisateur: ${log.user}</div>` : ''}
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
        document.getElementById('page-info').textContent = `Page ${page} / ${totalPages}`;
        document.getElementById('logs-prev').disabled = page <= 1;
        document.getElementById('logs-next').disabled = page >= totalPages;
        
        this.currentPage = page;
        this.totalPages = totalPages;
    }

    setupEventListeners() {
        // Toggle audit
        document.getElementById('toggle-audit')?.addEventListener('click', () => {
            this.toggleAudit();
        });

        // Save config
        document.getElementById('audit-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Remote logging toggle
        document.querySelector('[name="enable_remote_logging"]')?.addEventListener('change', () => {
            this.toggleRemoteLogging();
        });

        // Apply filters
        document.getElementById('apply-filters')?.addEventListener('click', () => {
            this.loadLogs(1);
        });

        // Clear filters
        document.getElementById('clear-filters')?.addEventListener('click', () => {
            document.getElementById('level-filter').value = '';
            document.getElementById('category-filter').value = '';
            document.getElementById('logs-search').value = '';
            document.getElementById('date-from').value = '';
            document.getElementById('date-to').value = '';
            this.loadLogs(1);
        });

        // Pagination
        document.getElementById('logs-prev')?.addEventListener('click', () => {
            if (this.currentPage > 1) this.loadLogs(this.currentPage - 1);
        });

        document.getElementById('logs-next')?.addEventListener('click', () => {
            if (this.currentPage < this.totalPages) this.loadLogs(this.currentPage + 1);
        });

        // Export logs
        document.getElementById('export-logs')?.addEventListener('click', () => {
            this.exportLogs();
        });

        // Compliance check
        document.getElementById('run-compliance-check')?.addEventListener('click', () => {
            this.runComplianceCheck();
        });

        // Data management
        document.getElementById('archive-old-logs')?.addEventListener('click', () => {
            this.archiveOldLogs();
        });

        document.getElementById('cleanup-logs')?.addEventListener('click', () => {
            this.cleanupLogs();
        });

        document.getElementById('purge-logs')?.addEventListener('click', () => {
            this.purgeLogs();
        });

        // Close modal
        document.getElementById('close-log-modal')?.addEventListener('click', () => {
            this.hideLogModal();
        });

        // View log details
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action="view-log"]');
            if (action) {
                const item = action.closest('[data-log-id]');
                const logId = item?.dataset.logId;
                this.viewLogDetails(logId);
            }
        });
    }

    async toggleAudit() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/audit/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateAuditStatus();
                this.showToast(`Audit ${isActive ? 'désactivé' : 'activé'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle audit:', error);
        }
    }

    async saveConfig() {
        const form = document.getElementById('audit-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        // Handle checkboxes
        ['log_api_calls', 'log_user_actions', 'log_config_changes', 'log_security_events', 
         'enable_encryption', 'enable_remote_logging'].forEach(key => {
            config[key] = form.elements[key].checked;
        });

        try {
            const response = await fetch('/api/audit/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.config = config;
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async viewLogDetails(logId) {
        const log = this.logs.find(l => l.id === logId);
        if (!log) return;

        const modal = document.getElementById('log-detail-modal');
        const content = document.getElementById('log-detail-content');

        content.innerHTML = `
            <div class="log-detail-section">
                <div class="detail-row">
                    <span class="detail-label">Niveau:</span>
                    <span class="detail-value ${log.level}">${log.level.toUpperCase()}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">Catégorie:</span>
                    <span class="detail-value">${log.category}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">Timestamp:</span>
                    <span class="detail-value">${new Date(log.timestamp).toLocaleString('fr-FR')}</span>
                </div>
                ${log.user ? `
                <div class="detail-row">
                    <span class="detail-label">Utilisateur:</span>
                    <span class="detail-value">${log.user}</span>
                </div>
                ` : ''}
                <div class="detail-row">
                    <span class="detail-label">Message:</span>
                    <span class="detail-value">${log.message}</span>
                </div>
                ${log.data ? `
                <div class="detail-row full">
                    <span class="detail-label">Données:</span>
                    <pre class="detail-data">${JSON.stringify(log.data, null, 2)}</pre>
                </div>
                ` : ''}
                ${log.stack_trace ? `
                <div class="detail-row full">
                    <span class="detail-label">Stack Trace:</span>
                    <pre class="detail-stack">${log.stack_trace}</pre>
                </div>
                ` : ''}
            </div>
        `;

        modal.classList.remove('hidden');
    }

    hideLogModal() {
        document.getElementById('log-detail-modal').classList.add('hidden');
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

            this.showToast('Export terminé', 'success');
        } catch (error) {
            console.error('Erreur export:', error);
            this.showToast('Erreur export', 'error');
        }
    }

    async runComplianceCheck() {
        try {
            const response = await fetch('/api/audit/compliance-check', { method: 'POST' });
            const data = await response.json();
            
            if (response.ok) {
                this.showToast(`Score de conformité: ${data.score}%`, 'success');
                await this.loadStats();
            }
        } catch (error) {
            console.error('Erreur compliance check:', error);
        }
    }

    async archiveOldLogs() {
        if (!confirm('Archiver les logs plus anciens que la période de rétention ?')) return;

        try {
            const response = await fetch('/api/audit/archive', { method: 'POST' });
            if (response.ok) {
                await this.loadStats();
                this.showToast('Logs archivés', 'success');
            }
        } catch (error) {
            console.error('Erreur archivage:', error);
        }
    }

    async cleanupLogs() {
        if (!confirm('Nettoyer les logs obsolètes ?')) return;

        try {
            const response = await fetch('/api/audit/cleanup', { method: 'POST' });
            if (response.ok) {
                await this.loadStats();
                await this.loadLogs(1);
                this.showToast('Nettoyage effectué', 'success');
            }
        } catch (error) {
            console.error('Erreur nettoyage:', error);
        }
    }

    async purgeLogs() {
        if (!confirm('⚠️ ATTENTION: Supprimer TOUS les logs ? Cette action est irréversible.')) return;

        try {
            const response = await fetch('/api/audit/purge', { method: 'POST' });
            if (response.ok) {
                await this.loadStats();
                await this.loadLogs(1);
                this.showToast('Logs purgés', 'success');
            }
        } catch (error) {
            console.error('Erreur purge:', error);
        }
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }
}

window.AuditSection = AuditSection;
