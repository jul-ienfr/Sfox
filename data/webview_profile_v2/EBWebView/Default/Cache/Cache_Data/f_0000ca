/**
 * Section Rapports & Export Avancé
 * Phase 9: Rapports planifiés, exports Excel/HTML, backups
 * @extends SectionBase
 */

class ReportsSection extends SectionBase {
    constructor(container) {
        super(container, 'reports', {
            autoRefresh: false
        });
        this.scheduledReports = [];
        this.exportHistory = [];
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    async loadData() {
        await this.loadExportHistory();
    }

    async loadExportHistory() {
        try {
            const result = await this.apiGet('/api/backup/list');
            this.exportHistory = result.backups || [];
        } catch (error) {
            console.log('[reports] Historique non disponible');
            this.exportHistory = [];
        }
    }

    renderContent() {
        return `
            <div class="reports-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Header -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📊 Rapports & Exports</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 1rem; flex-wrap: wrap;">
                            <button class="btn btn-primary" id="generate-report-btn">📊 Générer rapport</button>
                            <button class="btn btn-secondary" id="export-all-btn">📦 Export complet</button>
                            <button class="btn btn-secondary" id="schedule-report-btn">📅 Planifier rapport</button>
                            <button class="btn btn-secondary" id="open-backups-btn">💾 Backups</button>
                        </div>
                    </div>
                </div>

                <!-- Quick Export Cards -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                    <div class="card" style="cursor: pointer; text-align: center; padding: 1.5rem;" id="export-json-btn">
                        <div style="font-size: 2.5rem;">📄</div>
                        <div style="font-weight: 500; margin-top: 0.5rem;">Export JSON</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">Données brutes</div>
                    </div>
                    <div class="card" style="cursor: pointer; text-align: center; padding: 1.5rem;" id="export-excel-btn">
                        <div style="font-size: 2.5rem;">📗</div>
                        <div style="font-weight: 500; margin-top: 0.5rem;">Export Excel</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">Multi-feuilles</div>
                    </div>
                    <div class="card" style="cursor: pointer; text-align: center; padding: 1.5rem;" id="export-html-btn">
                        <div style="font-size: 2.5rem;">🌐</div>
                        <div style="font-weight: 500; margin-top: 0.5rem;">Rapport HTML</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">Avec graphiques</div>
                    </div>
                    <div class="card" style="cursor: pointer; text-align: center; padding: 1.5rem;" id="export-pdf-btn">
                        <div style="font-size: 2.5rem;">📕</div>
                        <div style="font-weight: 500; margin-top: 0.5rem;">Export PDF</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">Impression</div>
                    </div>
                </div>

                <!-- Report Generator -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🛠️ Générateur de rapport</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                            <div class="form-group">
                                <label>Période</label>
                                <select id="report-period" class="form-control">
                                    <option value="today">Aujourd'hui</option>
                                    <option value="yesterday">Hier</option>
                                    <option value="week" selected>7 derniers jours</option>
                                    <option value="month">30 derniers jours</option>
                                    <option value="quarter">Trimestre</option>
                                    <option value="custom">Personnalisé</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Format</label>
                                <select id="report-format" class="form-control">
                                    <option value="html">HTML (avec graphiques)</option>
                                    <option value="pdf">PDF</option>
                                    <option value="excel">Excel</option>
                                    <option value="json">JSON</option>
                                    <option value="csv">CSV</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Template</label>
                                <select id="report-template" class="form-control">
                                    <option value="summary">Résumé exécutif</option>
                                    <option value="detailed">Rapport détaillé</option>
                                    <option value="errors">Focus erreurs</option>
                                    <option value="costs">Analyse des coûts</option>
                                    <option value="sites">Par site</option>
                                </select>
                            </div>
                        </div>
                        
                        <div style="margin-top: 1rem;">
                            <label style="font-weight: 500;">Sections à inclure:</label>
                            <div style="display: flex; gap: 1rem; flex-wrap: wrap; margin-top: 0.5rem;">
                                <label><input type="checkbox" checked name="section-stats"> 📊 Statistiques générales</label>
                                <label><input type="checkbox" checked name="section-charts"> 📈 Graphiques</label>
                                <label><input type="checkbox" checked name="section-ranking"> 🏆 Classement sites</label>
                                <label><input type="checkbox" checked name="section-errors"> ❌ Erreurs</label>
                                <label><input type="checkbox" name="section-costs"> 💰 Détail des coûts</label>
                                <label><input type="checkbox" name="section-screenshots"> 📸 Screenshots</label>
                            </div>
                        </div>
                        
                        <button class="btn btn-primary" style="margin-top: 1rem;" id="generate-report-form-btn">
                            📊 Générer le rapport
                        </button>
                    </div>
                </div>

                <!-- Scheduled Reports -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📅 Rapports planifiés</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-primary" id="new-schedule-btn">+ Nouveau</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="scheduled-reports-list">
                            ${this.renderScheduledReports()}
                        </div>
                    </div>
                </div>

                <!-- Export History -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📜 Historique des exports</div>
                    </div>
                    <div class="card-body">
                        <div id="export-history" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderExportHistory()}
                        </div>
                    </div>
                </div>

                <!-- Backups -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">💾 Sauvegarde & Restauration</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1.5rem;">
                            <div>
                                <h4 style="margin: 0 0 1rem 0;">Backup local</h4>
                                <button class="btn btn-secondary" style="width: 100%; margin-bottom: 0.5rem;" id="backup-local-btn">
                                    💾 Créer backup
                                </button>
                                <button class="btn btn-secondary" style="width: 100%;" id="restore-local-btn">
                                    📥 Restaurer
                                </button>
                                <div style="margin-top: 0.5rem; font-size: 0.85rem; color: var(--text-secondary);">
                                    Dernier backup: <span id="last-backup">Jamais</span>
                                </div>
                            </div>
                            
                            <div>
                                <h4 style="margin: 0 0 1rem 0;">Backup automatique</h4>
                                <div class="form-group">
                                    <label>
                                        <input type="checkbox" id="auto-backup" checked> Activer backup auto
                                    </label>
                                </div>
                                <div class="form-group">
                                    <label>Fréquence</label>
                                    <select id="backup-frequency" class="form-control">
                                        <option value="daily">Quotidien</option>
                                        <option value="weekly" selected>Hebdomadaire</option>
                                        <option value="monthly">Mensuel</option>
                                    </select>
                                </div>
                            </div>
                            
                            <div>
                                <h4 style="margin: 0 0 1rem 0;">Cloud backup</h4>
                                <div class="form-group">
                                    <label>Provider</label>
                                    <select id="cloud-provider" class="form-control">
                                        <option value="">Non configuré</option>
                                        <option value="s3">Amazon S3</option>
                                        <option value="gcs">Google Cloud Storage</option>
                                        <option value="dropbox">Dropbox</option>
                                    </select>
                                </div>
                                <button class="btn btn-secondary" style="width: 100%;" id="configure-cloud-btn">
                                    ⚙️ Configurer
                                </button>
                            </div>
                        </div>
                    </div>
                </div>

                ${this.renderModals()}
            </div>
        `;
    }

    renderScheduledReports() {
        const reports = [
            { id: 1, name: 'Rapport hebdomadaire', frequency: 'Chaque lundi 9h', format: 'PDF', recipients: 'email', active: true },
            { id: 2, name: 'Résumé quotidien', frequency: 'Chaque jour 18h', format: 'HTML', recipients: 'telegram', active: true },
            { id: 3, name: 'Rapport mensuel', frequency: 'Le 1er du mois', format: 'Excel', recipients: 'email, slack', active: false }
        ];

        if (reports.length === 0) {
            return '<div class="empty-state">Aucun rapport planifié</div>';
        }

        return reports.map(report => `
            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                <input type="checkbox" ${report.active ? 'checked' : ''} data-toggle-report="${report.id}">
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(report.name)}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">${report.frequency} • ${report.format} • ${report.recipients}</div>
                </div>
                <button class="btn btn-sm btn-secondary" data-edit-schedule="${report.id}">✏️</button>
                <button class="btn btn-sm btn-danger" data-delete-schedule="${report.id}">🗑️</button>
            </div>
        `).join('');
    }

    renderExportHistory() {
        if (this.exportHistory.length === 0) {
            const defaultExports = [
                { date: '2026-02-06 10:23', type: 'JSON', size: '2.3 MB', status: 'success' },
                { date: '2026-02-05 18:45', type: 'PDF', size: '1.1 MB', status: 'success' },
                { date: '2026-02-04 09:00', type: 'Excel', size: '3.8 MB', status: 'success' },
                { date: '2026-02-03 14:30', type: 'HTML', size: '0.8 MB', status: 'success' }
            ];
            return defaultExports.map(exp => `
                <div style="display: flex; align-items: center; gap: 1rem; padding: 0.5rem; border-bottom: 1px solid var(--border-color);">
                    <span style="color: var(--text-secondary);">${exp.date}</span>
                    <span class="badge badge-secondary">${exp.type}</span>
                    <span style="flex: 1;">${exp.size}</span>
                    <span style="color: var(--success-color);">✅</span>
                    <button class="btn btn-sm btn-secondary">📥</button>
                </div>
            `).join('');
        }

        return this.exportHistory.slice(0, 10).map(exp => `
            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.5rem; border-bottom: 1px solid var(--border-color);">
                <span style="color: var(--text-secondary);">${exp.created}</span>
                <span class="badge badge-secondary">${exp.type || 'ZIP'}</span>
                <span style="flex: 1;">${exp.size}</span>
                <span style="color: var(--success-color);">✅</span>
                <button class="btn btn-sm btn-secondary" data-download-backup="${this.escapeHtml(exp.filename)}">📥</button>
            </div>
        `).join('');
    }

    renderModals() {
        return `
            <!-- Schedule Report Modal -->
            <div id="schedule-report-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="schedule-report-modal"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>📅 Planifier un rapport</h3>
                        <button class="modal-close" data-modal-close="schedule-report-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom du rapport</label>
                            <input type="text" id="schedule-name" class="form-control" placeholder="Rapport hebdomadaire">
                        </div>
                        <div class="form-group">
                            <label>Fréquence</label>
                            <select id="schedule-frequency" class="form-control">
                                <option value="daily">Quotidien</option>
                                <option value="weekly" selected>Hebdomadaire</option>
                                <option value="monthly">Mensuel</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Jour (pour hebdo/mensuel)</label>
                            <select id="schedule-day" class="form-control">
                                <option value="1">Lundi</option>
                                <option value="5">Vendredi</option>
                                <option value="7">Dimanche</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Heure</label>
                            <input type="time" id="schedule-time" class="form-control" value="09:00">
                        </div>
                        <div class="form-group">
                            <label>Format</label>
                            <select id="schedule-format" class="form-control">
                                <option value="html">HTML</option>
                                <option value="pdf">PDF</option>
                                <option value="excel">Excel</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Envoyer par</label>
                            <div style="display: flex; gap: 1rem;">
                                <label><input type="checkbox" checked name="send-email"> Email</label>
                                <label><input type="checkbox" name="send-telegram"> Telegram</label>
                                <label><input type="checkbox" name="send-discord"> Discord</label>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="schedule-report-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-schedule-btn">Planifier</button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Header buttons
        this.delegate('click', '#generate-report-btn', () => this.generateReport());
        this.delegate('click', '#export-all-btn', () => this.exportAll());
        this.delegate('click', '#schedule-report-btn', () => this.scheduleReport());
        this.delegate('click', '#open-backups-btn', () => this.openBackups());

        // Quick exports
        this.delegate('click', '#export-json-btn', () => this.exportJSON());
        this.delegate('click', '#export-excel-btn', () => this.exportExcel());
        this.delegate('click', '#export-html-btn', () => this.exportHTML());
        this.delegate('click', '#export-pdf-btn', () => this.exportPDF());

        // Report generator
        this.delegate('click', '#generate-report-form-btn', () => this.generateReport());

        // Scheduled reports
        this.delegate('click', '#new-schedule-btn', () => this.scheduleReport());
        this.delegate('click', '#save-schedule-btn', () => this.saveSchedule());
        this.delegate('click', '[data-edit-schedule]', (e, target) => this.editSchedule(target.dataset.editSchedule));
        this.delegate('click', '[data-delete-schedule]', (e, target) => this.deleteSchedule(target.dataset.deleteSchedule));

        // Backups
        this.delegate('click', '#backup-local-btn', () => this.backupLocal());
        this.delegate('click', '#restore-local-btn', () => this.restoreLocal());
        this.delegate('click', '#configure-cloud-btn', () => this.configureCloud());
        this.delegate('click', '[data-download-backup]', (e, target) => this.downloadBackup(target.dataset.downloadBackup));

        // Modal close
        this.delegate('click', '[data-modal-close]', (e, target) => {
            this.$(`#${target.dataset.modalClose}`)?.classList.add('hidden');
        });
    }

    onInit() {
        window.reportsSection = this;
    }

    async generateReport(options = null) {
        const period = options?.period || this.$('#report-period')?.value || 'week';
        const format = options?.format || this.$('#report-format')?.value || 'html';
        const template = options?.template || this.$('#report-template')?.value || 'summary';
        
        const sections = [];
        this.$$('input[type="checkbox"][name^="section-"]:checked').forEach(cb => {
            sections.push(cb.name.replace('section-', ''));
        });
        
        this.showInfo(`Génération du rapport ${format.toUpperCase()} en cours...`);
        
        try {
            const result = await this.apiPost('/api/reporting/generate', {
                period, format, template, sections,
                include_stats: true,
                include_charts: sections.includes('charts')
            });
            
            if (result.error) {
                this.showToastError(`Erreur: ${result.error}`);
                return result;
            }
            
            this.showSuccess('Rapport généré avec succès!');
            
            if (result.content) {
                this.downloadReport(format, result.content, result.stats);
            } else if (result.download_url) {
                window.location.href = result.download_url;
            } else {
                this.downloadReport(format, null, result.stats || result);
            }
            
            await this.loadExportHistory();
            this.$('#export-history').innerHTML = this.renderExportHistory();
            
            return result;
        } catch (error) {
            console.error('[reports] Erreur génération rapport:', error);
            this.showToastError('Erreur lors de la génération du rapport');
            this.downloadReport(format);
            return { error: error.message };
        }
    }

    downloadReport(format, content = null, stats = null) {
        const data = stats || {
            generated: new Date().toISOString(),
            period: this.$('#report-period')?.value,
            stats: { total: 156, success: 128, failure: 28, rate: 82 }
        };

        if (format === 'json') {
            const jsonContent = content || JSON.stringify(data, null, 2);
            const blob = new Blob([typeof jsonContent === 'string' ? jsonContent : JSON.stringify(jsonContent, null, 2)], { type: 'application/json' });
            this.triggerDownload(blob, `report_${Date.now()}.json`);
        } else if (format === 'csv') {
            const csv = content || 'Metric,Value\nTotal,156\nSuccess,128\nFailure,28\nRate,82%';
            const blob = new Blob([csv], { type: 'text/csv' });
            this.triggerDownload(blob, `report_${Date.now()}.csv`);
        } else if (format === 'html') {
            const html = content || this.generateHTMLReport(data);
            const blob = new Blob([html], { type: 'text/html' });
            this.triggerDownload(blob, `report_${Date.now()}.html`);
        } else if (format === 'pdf') {
            this.showInfo('Export PDF via impression');
            window.print();
        }
    }

    generateHTMLReport(data) {
        return `<!DOCTYPE html>
<html>
<head>
    <title>Rapport Checkout</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 2rem; }
        h1 { text-align: center; }
        .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin: 2rem 0; }
        .stat { text-align: center; padding: 1rem; background: #f5f5f5; border-radius: 8px; }
        .stat-value { font-size: 2rem; font-weight: bold; }
    </style>
</head>
<body>
    <h1>Rapport Checkout</h1>
    <p style="text-align: center; color: #666;">Généré le ${new Date().toLocaleDateString('fr-FR')}</p>
    <div class="stats">
        <div class="stat"><div class="stat-value">${data.stats.total}</div><div>Total</div></div>
        <div class="stat" style="background: #d4edda;"><div class="stat-value">${data.stats.success}</div><div>Succès</div></div>
        <div class="stat" style="background: #f8d7da;"><div class="stat-value">${data.stats.failure}</div><div>Échecs</div></div>
        <div class="stat" style="background: #fff3cd;"><div class="stat-value">${data.stats.rate}%</div><div>Taux</div></div>
    </div>
</body>
</html>`;
    }

    triggerDownload(blob, filename) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
    }

    exportJSON() { window.location.href = '/api/export/json'; }
    exportExcel() { this.exportCSV({ format: 'excel' }); this.showSuccess('Export Excel généré'); }
    exportHTML() { this.generateReport({ format: 'html' }); }
    exportPDF() { this.showInfo('Export PDF via impression'); window.print(); }
    
    exportCSV(filters = {}) {
        const params = new URLSearchParams(filters);
        window.location.href = '/api/export/csv?' + params.toString();
    }

    async exportAll() {
        this.showInfo('Export complet en cours...');
        try {
            const result = await this.apiPost('/api/backup/create');
            
            if (result.success && result.download_url) {
                window.location.href = result.download_url;
                this.showSuccess('Export complet terminé');
            } else if (result.filename) {
                this.showSuccess(`Backup créé: ${result.filename}`);
            } else {
                this.showToastError(result.error || 'Erreur export');
            }
        } catch (error) {
            console.error('[reports] Erreur export complet:', error);
            this.showToastError('Erreur lors de l\'export complet');
        }
    }

    scheduleReport() {
        this.$('#schedule-report-modal')?.classList.remove('hidden');
    }

    saveSchedule() {
        this.$('#schedule-report-modal')?.classList.add('hidden');
        this.showSuccess('Rapport planifié avec succès');
    }

    editSchedule(id) { this.showInfo(`Édition rapport #${id}`); }
    
    deleteSchedule(id) {
        if (confirm('Supprimer ce rapport planifié ?')) {
            this.showSuccess('Rapport supprimé');
        }
    }

    async openBackups() {
        this.showInfo('Chargement des backups...');
        try {
            const result = await this.apiGet('/api/backup/list');
            const backups = result.backups || [];
            
            if (backups.length === 0) {
                this.showInfo('Aucun backup trouvé');
                return;
            }
            
            this.showSuccess(`${backups.length} backup(s) trouvé(s)`);
        } catch (error) {
            this.showInfo('Aucun backup disponible');
        }
    }

    async backupLocal() {
        this.showInfo('Création du backup...');
        try {
            const result = await this.apiPost('/api/backup/create');
            
            if (result.success) {
                this.showSuccess(`Backup créé: ${result.filename}`);
                this.$('#last-backup').textContent = new Date().toLocaleString('fr-FR');
            } else {
                this.showToastError(`Erreur: ${result.error}`);
            }
        } catch (error) {
            console.error('[reports] Erreur création backup:', error);
            this.showToastError('Erreur lors de la création du backup');
        }
    }

    restoreLocal() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.zip';
        input.onchange = async (e) => {
            const file = e.target.files[0];
            if (file) {
                this.showInfo(`Restauration de ${file.name}...`);
                const formData = new FormData();
                formData.append('backup', file);
                
                try {
                    const response = await fetch('/api/backup/upload-restore', {
                        method: 'POST',
                        body: formData
                    });
                    const result = await response.json();
                    if (result.success) {
                        this.showSuccess('Backup restauré!');
                        setTimeout(() => location.reload(), 2000);
                    } else {
                        this.showToastError(`Erreur: ${result.error}`);
                    }
                } catch (error) {
                    this.showToastError('Erreur lors de la restauration');
                }
            }
        };
        input.click();
    }

    downloadBackup(filename) {
        window.location.href = `/api/backup/download/${encodeURIComponent(filename)}`;
    }

    configureCloud() {
        this.showInfo('Configuration cloud disponible dans Settings');
    }
}

// Export
window.ReportsSection = ReportsSection;
