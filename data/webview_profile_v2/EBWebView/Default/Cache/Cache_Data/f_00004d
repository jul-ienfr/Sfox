/**
 * Database Section - SQLite Database Management
 * Extends SectionBase for common functionality
 */

class DatabaseSection extends SectionBase {
    constructor(container) {
        super(container, 'database', {
            autoRefresh: true,
            refreshInterval: 60000
        });
        
        this.dbStatus = null;
        this.stats = {};
        this.backups = [];
        this.runs = [];
        this.config = {};
        this.operationLogs = [];
        this.currentPage = 1;
        this.runsPerPage = 10;
        this.totalRuns = 0;
        this.runFilters = { status: '', site: '' };
    }

    async onInit() {
        await this.loadData();
    }

    async loadData() {
        await Promise.all([
            this.loadStatus(),
            this.loadStats(),
            this.loadBackups(),
            this.loadConfig(),
            this.loadRuns()
        ]);
    }

    async loadStatus() {
        try {
            const data = await this.apiGet('/api/database/status');
            this.dbStatus = data.status || data || {};
        } catch (error) {
            console.error('Erreur chargement status DB:', error);
            this.dbStatus = { status: 'unknown' };
        }
    }

    async loadStats() {
        try {
            const data = await this.apiGet('/api/database/stats');
            this.stats = data.stats || data || {};
        } catch (error) {
            console.error('Erreur chargement stats:', error);
            this.stats = {};
        }
    }

    async loadBackups() {
        try {
            const data = await this.apiGet('/api/database/backups');
            this.backups = data.backups || [];
        } catch (error) {
            console.error('Erreur chargement backups:', error);
            this.backups = [];
        }
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/database/config');
            this.config = data.config || {};
        } catch (error) {
            console.error('Erreur chargement config:', error);
            this.config = {};
        }
    }

    async loadRuns() {
        try {
            const params = new URLSearchParams({
                page: this.currentPage,
                per_page: this.runsPerPage,
                ...this.runFilters
            });
            const data = await this.apiGet(`/api/database/runs?${params}`);
            this.runs = data.runs || [];
            this.totalRuns = data.total || this.runs.length;
        } catch (error) {
            console.error('Erreur chargement runs:', error);
            this.runs = [];
        }
    }

    renderContent() {
        return `
            <div class="database-section">
                <!-- Status & Actions -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🗄️ Base de Données SQLite</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.databaseSection.refresh()">🔄 Rafraîchir</button>
                        </div>
                    </div>
                    <div class="card-body">
                        ${this.renderStatusDisplay()}
                    </div>
                </div>

                <!-- Stats Grid -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    
                    <!-- Tables Stats -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📊 Statistiques par Table</div>
                        </div>
                        <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderTablesStats()}
                        </div>
                    </div>

                    <!-- Quick Stats -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📈 Vue d'ensemble</div>
                        </div>
                        <div class="card-body">
                            ${this.renderQuickStats()}
                        </div>
                    </div>
                </div>

                <!-- Operations -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🔧 Opérations</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; flex-wrap: wrap; gap: 0.5rem;">
                            <button class="btn btn-primary" onclick="window.databaseSection.showBackupModal()">💾 Créer Backup</button>
                            <button class="btn btn-secondary" onclick="window.databaseSection.vacuumDatabase()">🧹 Vacuum</button>
                            <button class="btn btn-secondary" onclick="window.databaseSection.checkIntegrity()">🔍 Vérifier Intégrité</button>
                            <button class="btn btn-secondary" onclick="window.databaseSection.exportDatabase()">📤 Exporter</button>
                            <button class="btn btn-secondary" onclick="window.databaseSection.showEtlModal()">⚙️ ETL/Import</button>
                        </div>
                        <div id="operation-logs" style="margin-top: 1rem; max-height: 150px; overflow-y: auto;">
                            ${this.renderLogs()}
                        </div>
                    </div>
                </div>

                <!-- Backups -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">💾 Sauvegardes (${this.backups.length})</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-danger" onclick="window.databaseSection.cleanupBackups()">🗑️ Nettoyer</button>
                        </div>
                    </div>
                    <div class="card-body" style="max-height: 250px; overflow-y: auto;">
                        ${this.renderBackups()}
                    </div>
                </div>

                <!-- Runs Browser -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🏃 Historique des Runs (${this.totalRuns})</div>
                        <div class="card-actions">
                            <select id="filter-status" class="form-control" style="width: 120px;" onchange="window.databaseSection.filterRuns()">
                                <option value="">Tous statuts</option>
                                <option value="success">Succès</option>
                                <option value="failure">Échec</option>
                            </select>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="runs-list" style="max-height: 400px; overflow-y: auto;">
                            ${this.renderRuns()}
                        </div>
                        <div id="runs-pagination" style="margin-top: 1rem; display: flex; justify-content: center; gap: 0.5rem;">
                            ${this.renderPagination()}
                        </div>
                    </div>
                </div>

                <!-- Query Builder -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🔎 Explorateur SQL</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>Requête SQL (SELECT uniquement)</label>
                            <textarea id="sql-query" class="form-control" rows="3" placeholder="SELECT * FROM runs LIMIT 10"></textarea>
                        </div>
                        <button class="btn btn-primary" onclick="window.databaseSection.executeQuery()">▶️ Exécuter</button>
                        <div id="query-results" style="margin-top: 1rem; overflow-x: auto;"></div>
                    </div>
                </div>

                <!-- Config -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚙️ Configuration</div>
                    </div>
                    <div class="card-body">
                        ${this.renderConfigForm()}
                    </div>
                </div>
            </div>

            ${this.renderModals()}
        `;
    }

    renderStatusDisplay() {
        const status = this.dbStatus || {};
        const isHealthy = status.status === 'healthy' || status.status === 'ok' || status.connected;
        const statusColor = isHealthy ? 'success' : 'danger';

        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Statut</div>
                    <div style="font-size: 1.2rem; font-weight: bold; color: var(--${statusColor}-color);">
                        ${isHealthy ? '✅ Connecté' : '❌ Erreur'}
                    </div>
                </div>
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Taille</div>
                    <div style="font-size: 1.2rem; font-weight: bold;">${this.formatBytes(status.size || 0)}</div>
                </div>
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Tables</div>
                    <div style="font-size: 1.2rem; font-weight: bold;">${status.tables_count || Object.keys(this.stats).length || 0}</div>
                </div>
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Chemin</div>
                    <div style="font-size: 0.85rem; overflow: hidden; text-overflow: ellipsis;" title="${this.escapeHtml(status.path || '')}">${this.escapeHtml(status.path || 'N/A')}</div>
                </div>
            </div>
        `;
    }

    renderTablesStats() {
        const tables = this.stats.tables || this.stats;
        if (!tables || Object.keys(tables).length === 0) {
            return '<div class="empty-state">Aucune statistique disponible</div>';
        }

        return Object.entries(tables).map(([name, info]) => {
            const count = typeof info === 'number' ? info : (info.count || info.rows || 0);
            return `
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; margin-bottom: 0.25rem;">
                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                        <span>${this.getTableIcon(name)}</span>
                        <span>${this.escapeHtml(name)}</span>
                    </div>
                    <span style="font-weight: bold;">${count.toLocaleString()}</span>
                </div>
            `;
        }).join('');
    }

    renderQuickStats() {
        const stats = this.stats;
        return `
            <div style="display: grid; gap: 0.5rem;">
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Total Runs</span>
                    <span style="font-weight: bold;">${stats.total_runs || this.totalRuns || 0}</span>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Succès</span>
                    <span style="font-weight: bold; color: var(--success-color);">${stats.success_count || 0}</span>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Échecs</span>
                    <span style="font-weight: bold; color: var(--danger-color);">${stats.failure_count || 0}</span>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Dernière activité</span>
                    <span>${stats.last_activity ? this.timeAgo(stats.last_activity) : 'N/A'}</span>
                </div>
            </div>
        `;
    }

    renderBackups() {
        if (this.backups.length === 0) {
            return '<div class="empty-state">Aucune sauvegarde</div>';
        }

        return this.backups.map(backup => `
            <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                <div>
                    <div style="font-weight: 500;">${this.escapeHtml(backup.name || backup.filename)}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${this.formatBytes(backup.size || 0)} • ${this.formatDate(backup.created_at || backup.timestamp)}
                    </div>
                </div>
                <div style="display: flex; gap: 0.5rem;">
                    <button class="btn btn-sm btn-secondary" onclick="window.databaseSection.downloadBackup('${this.escapeHtml(backup.id || backup.filename)}')">📥</button>
                    <button class="btn btn-sm btn-warning" onclick="window.databaseSection.showRestoreModal('${this.escapeHtml(backup.id || backup.filename)}')">🔄</button>
                    <button class="btn btn-sm btn-danger" onclick="window.databaseSection.deleteBackup('${this.escapeHtml(backup.id || backup.filename)}')">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    renderRuns() {
        if (this.runs.length === 0) {
            return '<div class="empty-state">Aucun run trouvé</div>';
        }

        return this.runs.map(run => `
            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                <span style="font-size: 1.2rem;">${this.getStatusIcon(run.status)}</span>
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(this.truncateUrl(run.url || (run.urls || [])[0] || 'N/A'))}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${this.formatDate(run.started_at || run.timestamp)} • ${this.formatDuration(run.duration_ms || 0)}
                    </div>
                </div>
                <span class="badge" style="background: var(--${run.status === 'success' ? 'success' : 'danger'}-color); color: white; padding: 0.25rem 0.5rem; border-radius: 4px;">
                    ${run.status}
                </span>
            </div>
        `).join('');
    }

    renderPagination() {
        const totalPages = Math.ceil(this.totalRuns / this.runsPerPage);
        if (totalPages <= 1) return '';

        const pages = [];
        for (let i = 1; i <= totalPages; i++) {
            if (i === 1 || i === totalPages || (i >= this.currentPage - 2 && i <= this.currentPage + 2)) {
                pages.push(`
                    <button class="btn btn-sm ${i === this.currentPage ? 'btn-primary' : 'btn-secondary'}" 
                            onclick="window.databaseSection.goToPage(${i})">${i}</button>
                `);
            } else if (pages[pages.length - 1] !== '...') {
                pages.push('...');
            }
        }

        return pages.join('');
    }

    renderConfigForm() {
        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                <div class="form-group">
                    <label>Rétention des runs (jours)</label>
                    <input type="number" id="config-retention" class="form-control" value="${this.config.retention_days || 30}" min="1" max="365">
                </div>
                <div class="form-group">
                    <label>Max backups</label>
                    <input type="number" id="config-max-backups" class="form-control" value="${this.config.max_backups || 10}" min="1" max="100">
                </div>
                <div class="form-group">
                    <label>
                        <input type="checkbox" id="config-auto-vacuum" ${this.config.auto_vacuum ? 'checked' : ''}>
                        Auto-vacuum
                    </label>
                </div>
                <div class="form-group">
                    <label>
                        <input type="checkbox" id="config-auto-backup" ${this.config.auto_backup ? 'checked' : ''}>
                        Backup automatique
                    </label>
                </div>
            </div>
            <button class="btn btn-primary" style="margin-top: 1rem;" onclick="window.databaseSection.saveConfig()">
                💾 Sauvegarder Configuration
            </button>
        `;
    }

    renderLogs() {
        if (this.operationLogs.length === 0) {
            return '<div style="color: var(--text-secondary); font-size: 0.85rem;">Aucune opération récente</div>';
        }

        return this.operationLogs.slice(-10).reverse().map(log => `
            <div style="display: flex; gap: 0.5rem; padding: 0.25rem 0; font-size: 0.85rem; border-bottom: 1px solid var(--border-color);">
                <span>${this.getLogIcon(log.type)}</span>
                <span style="flex: 1;">${this.escapeHtml(log.message)}</span>
                <span style="color: var(--text-secondary);">${this.formatTime(log.timestamp)}</span>
            </div>
        `).join('');
    }

    renderModals() {
        return `
            <!-- Backup Modal -->
            <div id="backup-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.databaseSection.hideBackupModal()"></div>
                <div class="modal-content" style="max-width: 400px;">
                    <div class="modal-header">
                        <h3>💾 Créer une Sauvegarde</h3>
                        <button class="modal-close" onclick="window.databaseSection.hideBackupModal()">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom (optionnel)</label>
                            <input type="text" id="backup-name" class="form-control" placeholder="backup_manual">
                        </div>
                        <div class="form-group">
                            <label>
                                <input type="checkbox" id="backup-compress" checked>
                                Compresser (gzip)
                            </label>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.databaseSection.hideBackupModal()">Annuler</button>
                        <button class="btn btn-primary" onclick="window.databaseSection.createBackup()">Créer</button>
                    </div>
                </div>
            </div>

            <!-- Restore Modal -->
            <div id="restore-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.databaseSection.hideRestoreModal()"></div>
                <div class="modal-content" style="max-width: 400px;">
                    <div class="modal-header">
                        <h3>🔄 Restaurer une Sauvegarde</h3>
                        <button class="modal-close" onclick="window.databaseSection.hideRestoreModal()">×</button>
                    </div>
                    <div class="modal-body">
                        <div style="padding: 1rem; background: var(--warning-color); color: white; border-radius: 8px; margin-bottom: 1rem;">
                            ⚠️ Attention : Cette opération remplacera toutes les données actuelles !
                        </div>
                        <div class="form-group">
                            <label>Backup à restaurer</label>
                            <input type="text" id="restore-backup-id" class="form-control" readonly>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.databaseSection.hideRestoreModal()">Annuler</button>
                        <button class="btn btn-danger" onclick="window.databaseSection.restoreBackup()">Restaurer</button>
                    </div>
                </div>
            </div>

            <!-- ETL Modal -->
            <div id="etl-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.databaseSection.hideEtlModal()"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>⚙️ Import / ETL</h3>
                        <button class="modal-close" onclick="window.databaseSection.hideEtlModal()">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Fichier à importer</label>
                            <input type="file" id="etl-file" class="form-control" accept=".json,.csv,.sql">
                        </div>
                        <div class="form-group">
                            <label>Table cible</label>
                            <select id="etl-table" class="form-control">
                                <option value="runs">runs</option>
                                <option value="profiles">profiles</option>
                                <option value="site_configs">site_configs</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>
                                <input type="checkbox" id="etl-replace">
                                Remplacer les données existantes
                            </label>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.databaseSection.hideEtlModal()">Annuler</button>
                        <button class="btn btn-primary" onclick="window.databaseSection.runEtl()">Importer</button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        window.databaseSection = this;
    }

    // === Operations ===

    showBackupModal() {
        this.$('#backup-modal')?.classList.remove('hidden');
    }

    hideBackupModal() {
        this.$('#backup-modal')?.classList.add('hidden');
    }

    async createBackup() {
        const name = this.$('#backup-name')?.value.trim();
        const compress = this.$('#backup-compress')?.checked;

        try {
            this.logOperation('info', 'Création de la sauvegarde...');
            const data = await this.apiPost('/api/database/backup', { name, compress });
            this.hideBackupModal();
            this.showSuccess('Sauvegarde créée');
            this.logOperation('success', `Sauvegarde créée: ${data.filename || name}`);
            await this.loadBackups();
            this.render();
        } catch (error) {
            console.error('Erreur backup:', error);
            this.showToastError('Erreur lors de la sauvegarde');
            this.logOperation('error', `Erreur sauvegarde: ${error.message}`);
        }
    }

    async downloadBackup(id) {
        try {
            window.open(`/api/database/backups/${id}/download`, '_blank');
        } catch (error) {
            console.error('Erreur download:', error);
            this.showToastError('Erreur de téléchargement');
        }
    }

    showRestoreModal(id) {
        this.$('#restore-backup-id').value = id;
        this.$('#restore-modal')?.classList.remove('hidden');
    }

    hideRestoreModal() {
        this.$('#restore-modal')?.classList.add('hidden');
    }

    async restoreBackup() {
        const id = this.$('#restore-backup-id')?.value;
        if (!id) return;

        try {
            this.logOperation('info', 'Restauration en cours...');
            await this.apiPost(`/api/database/backups/${id}/restore`);
            this.hideRestoreModal();
            this.showSuccess('Restauration terminée');
            this.logOperation('success', 'Base restaurée avec succès');
            await this.loadData();
            this.render();
        } catch (error) {
            console.error('Erreur restore:', error);
            this.showToastError('Erreur lors de la restauration');
            this.logOperation('error', `Erreur restauration: ${error.message}`);
        }
    }

    async deleteBackup(id) {
        if (!confirm('Supprimer cette sauvegarde ?')) return;

        try {
            await this.apiDelete(`/api/database/backups/${id}`);
            this.showSuccess('Sauvegarde supprimée');
            await this.loadBackups();
            this.render();
        } catch (error) {
            console.error('Erreur suppression backup:', error);
            this.showToastError('Erreur de suppression');
        }
    }

    async cleanupBackups() {
        if (!confirm('Supprimer les sauvegardes anciennes ?')) return;

        try {
            await this.apiPost('/api/database/backups/cleanup');
            this.showSuccess('Nettoyage effectué');
            await this.loadBackups();
            this.render();
        } catch (error) {
            console.error('Erreur cleanup:', error);
            this.showToastError('Erreur de nettoyage');
        }
    }

    async vacuumDatabase() {
        try {
            this.logOperation('info', 'Vacuum en cours...');
            await this.apiPost('/api/database/vacuum');
            this.showSuccess('Vacuum terminé');
            this.logOperation('success', 'Vacuum terminé avec succès');
            await this.loadStatus();
            this.render();
        } catch (error) {
            console.error('Erreur vacuum:', error);
            this.showToastError('Erreur vacuum');
            this.logOperation('error', `Erreur vacuum: ${error.message}`);
        }
    }

    async exportDatabase() {
        try {
            window.open('/api/database/export', '_blank');
            this.showSuccess('Export lancé');
        } catch (error) {
            console.error('Erreur export:', error);
            this.showToastError('Erreur export');
        }
    }

    showEtlModal() {
        this.$('#etl-modal')?.classList.remove('hidden');
    }

    hideEtlModal() {
        this.$('#etl-modal')?.classList.add('hidden');
    }

    async runEtl() {
        const fileInput = this.$('#etl-file');
        const file = fileInput?.files?.[0];
        const table = this.$('#etl-table')?.value;
        const replace = this.$('#etl-replace')?.checked;

        if (!file) {
            this.showToastError('Veuillez sélectionner un fichier');
            return;
        }

        try {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('table', table);
            formData.append('replace', replace);

            const response = await fetch('/api/database/import', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) throw new Error('Erreur import');

            this.hideEtlModal();
            this.showSuccess('Import terminé');
            this.logOperation('success', `Import dans ${table} terminé`);
            await this.loadStats();
            this.render();
        } catch (error) {
            console.error('Erreur ETL:', error);
            this.showToastError('Erreur lors de l\'import');
            this.logOperation('error', `Erreur import: ${error.message}`);
        }
    }

    async checkIntegrity() {
        try {
            this.logOperation('info', 'Vérification de l\'intégrité...');
            const data = await this.apiGet('/api/database/integrity');
            
            if (data.ok || data.integrity_check === 'ok') {
                this.showSuccess('Base de données intègre');
                this.logOperation('success', 'Intégrité vérifiée: OK');
            } else {
                this.showWarning('Problèmes détectés');
                this.logOperation('warning', `Problèmes: ${data.issues?.join(', ') || 'Voir logs'}`);
            }
        } catch (error) {
            console.error('Erreur integrity check:', error);
            this.showToastError('Erreur vérification');
            this.logOperation('error', `Erreur intégrité: ${error.message}`);
        }
    }

    async executeQuery() {
        const query = this.$('#sql-query')?.value.trim();
        if (!query) {
            this.showToastError('Veuillez entrer une requête');
            return;
        }

        if (!query.toLowerCase().startsWith('select')) {
            this.showToastError('Seules les requêtes SELECT sont autorisées');
            return;
        }

        const resultsContainer = this.$('#query-results');
        if (resultsContainer) {
            resultsContainer.innerHTML = '<div class="loading">Exécution...</div>';
        }

        try {
            const data = await this.apiPost('/api/database/query', { query });
            this.renderQueryResults(data.results || data.rows || []);
        } catch (error) {
            console.error('Erreur query:', error);
            if (resultsContainer) {
                resultsContainer.innerHTML = `<div style="color: var(--danger-color);">Erreur: ${this.escapeHtml(error.message)}</div>`;
            }
        }
    }

    renderQueryResults(results) {
        const container = this.$('#query-results');
        if (!container) return;

        if (!results || results.length === 0) {
            container.innerHTML = '<div class="empty-state">Aucun résultat</div>';
            return;
        }

        const columns = Object.keys(results[0]);
        
        container.innerHTML = `
            <table style="width: 100%; border-collapse: collapse; font-size: 0.85rem;">
                <thead>
                    <tr>
                        ${columns.map(col => `<th style="padding: 0.5rem; border: 1px solid var(--border-color); background: var(--bg-secondary); text-align: left;">${this.escapeHtml(col)}</th>`).join('')}
                    </tr>
                </thead>
                <tbody>
                    ${results.slice(0, 100).map(row => `
                        <tr>
                            ${columns.map(col => `<td style="padding: 0.5rem; border: 1px solid var(--border-color);">${this.truncateValue(row[col])}</td>`).join('')}
                        </tr>
                    `).join('')}
                </tbody>
            </table>
            ${results.length > 100 ? `<div style="margin-top: 0.5rem; color: var(--text-secondary);">... et ${results.length - 100} autres lignes</div>` : ''}
        `;
    }

    async saveConfig() {
        const config = {
            retention_days: parseInt(this.$('#config-retention')?.value || 30),
            max_backups: parseInt(this.$('#config-max-backups')?.value || 10),
            auto_vacuum: this.$('#config-auto-vacuum')?.checked || false,
            auto_backup: this.$('#config-auto-backup')?.checked || false
        };

        try {
            await this.apiPost('/api/database/config', config);
            this.config = config;
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur de sauvegarde');
        }
    }

    filterRuns() {
        this.runFilters.status = this.$('#filter-status')?.value || '';
        this.currentPage = 1;
        this.loadRuns().then(() => {
            const runsList = this.$('#runs-list');
            if (runsList) runsList.innerHTML = this.renderRuns();
            const pagination = this.$('#runs-pagination');
            if (pagination) pagination.innerHTML = this.renderPagination();
        });
    }

    async goToPage(page) {
        this.currentPage = page;
        await this.loadRuns();
        const runsList = this.$('#runs-list');
        if (runsList) runsList.innerHTML = this.renderRuns();
        const pagination = this.$('#runs-pagination');
        if (pagination) pagination.innerHTML = this.renderPagination();
    }

    // === Helpers ===

    getTableIcon(name) {
        const icons = {
            'runs': '🏃',
            'profiles': '👤',
            'site_configs': '⚙️',
            'cards': '💳',
            'sessions': '🔐',
            'logs': '📋'
        };
        return icons[name] || '📁';
    }

    getStatusIcon(status) {
        return status === 'success' ? '✅' : status === 'failure' ? '❌' : '⏳';
    }

    getLogIcon(type) {
        const icons = {
            'success': '✅',
            'error': '❌',
            'warning': '⚠️',
            'info': 'ℹ️'
        };
        return icons[type] || 'ℹ️';
    }

    truncateUrl(url) {
        if (!url) return '';
        return url.length > 50 ? url.substring(0, 47) + '...' : url;
    }

    truncateValue(value) {
        if (value === null || value === undefined) return '<em>null</em>';
        const str = String(value);
        return str.length > 100 ? this.escapeHtml(str.substring(0, 97)) + '...' : this.escapeHtml(str);
    }

    logOperation(type, message) {
        this.operationLogs.push({
            type,
            message,
            timestamp: new Date().toISOString()
        });
        
        const logsContainer = this.$('#operation-logs');
        if (logsContainer) {
            logsContainer.innerHTML = this.renderLogs();
        }
    }

    formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    formatDuration(ms) {
        if (!ms) return 'N/A';
        if (ms < 1000) return `${ms}ms`;
        return `${(ms / 1000).toFixed(1)}s`;
    }

    formatTime(timestamp) {
        if (!timestamp) return '';
        return new Date(timestamp).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }

    async refresh() {
        await this.loadData();
        this.render();
    }

    onDestroy() {
        window.databaseSection = null;
    }
}

window.DatabaseSection = DatabaseSection;
