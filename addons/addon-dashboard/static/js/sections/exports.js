/**
 * Exports Section - Export de données
 * Export CSV, JSON, PDF des données du dashboard
 */

class ExportsSection extends SectionBase {
    constructor(container) {
        super(container, 'exports');
        this.exportHistory = [];
    }

    async loadData() {
        try {
            const status = await this.apiGet('/api/status');
            this.systemInfo = status || {};
        } catch (error) {
            console.warn('Impossible de charger les infos pour export:', error);
        }
    }

    renderContent() {
        return `
            <div class="exports-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📤 Export de données</h3>
                    </div>

                    <!-- Options d'export -->
                    <div class="export-options">
                        <div class="export-card" data-format="csv">
                            <div class="export-icon">📊</div>
                            <div class="export-info">
                                <h4>Export CSV</h4>
                                <p>Données tabulaires pour Excel ou Google Sheets</p>
                            </div>
                            <button class="btn-primary export-btn" data-action="export-csv">
                                Exporter
                            </button>
                        </div>

                        <div class="export-card" data-format="json">
                            <div class="export-icon">🔧</div>
                            <div class="export-info">
                                <h4>Export JSON</h4>
                                <p>Format structuré pour développeurs et APIs</p>
                            </div>
                            <button class="btn-primary export-btn" data-action="export-json">
                                Exporter
                            </button>
                        </div>

                        <div class="export-card" data-format="pdf">
                            <div class="export-icon">📄</div>
                            <div class="export-info">
                                <h4>Export PDF</h4>
                                <p>Rapport formaté pour impression et partage</p>
                            </div>
                            <button class="btn-primary export-btn" data-action="export-pdf">
                                Exporter
                            </button>
                        </div>
                    </div>

                    <!-- Sélection des données -->
                    <div class="export-data-selection">
                        <h4>📋 Données à exporter</h4>
                        <div class="checkbox-group">
                            <label class="checkbox-item">
                                <input type="checkbox" id="export-metrics" checked>
                                <span>Métriques de performance</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="export-profiles" checked>
                                <span>Profils utilisateur</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="export-configs" checked>
                                <span>Configurations sites</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="export-logs">
                                <span>Logs système</span>
                            </label>
                            <label class="checkbox-item">
                                <input type="checkbox" id="export-proxies">
                                <span>Liste des proxies</span>
                            </label>
                        </div>
                    </div>

                    <!-- Historique des exports -->
                    <div class="export-history">
                        <h4>📜 Historique des exports</h4>
                        <div class="history-list" id="export-history-list">
                            ${this.renderExportHistory()}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderExportHistory() {
        if (this.exportHistory.length === 0) {
            return '<p class="text-muted">Aucun export récent</p>';
        }
        return this.exportHistory.map(exp => `
            <div class="history-item">
                <span class="history-format">${exp.format.toUpperCase()}</span>
                <span class="history-date">${exp.date}</span>
                <span class="history-size">${exp.size}</span>
                <span class="history-status ${exp.status}">${exp.status === 'success' ? '✅' : '❌'}</span>
            </div>
        `).join('');
    }

    setupEventListeners() {
        this.container.querySelectorAll('.export-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const action = e.target.dataset.action;
                this.handleExport(action);
            });
        });
    }

    async handleExport(action) {
        const selectedData = this.getSelectedData();
        if (selectedData.length === 0) {
            this.showToast('Sélectionnez au moins un type de données', 'warning');
            return;
        }

        try {
            switch (action) {
                case 'export-csv':
                    await this.exportCSV(selectedData);
                    break;
                case 'export-json':
                    await this.exportJSON(selectedData);
                    break;
                case 'export-pdf':
                    await this.exportPDF(selectedData);
                    break;
            }
        } catch (error) {
            this.showToast('Erreur lors de l\'export: ' + error.message, 'error');
        }
    }

    getSelectedData() {
        const selected = [];
        if (document.getElementById('export-metrics')?.checked) selected.push('metrics');
        if (document.getElementById('export-profiles')?.checked) selected.push('profiles');
        if (document.getElementById('export-configs')?.checked) selected.push('configs');
        if (document.getElementById('export-logs')?.checked) selected.push('logs');
        if (document.getElementById('export-proxies')?.checked) selected.push('proxies');
        return selected;
    }

    async exportCSV(selectedData) {
        const allData = await this.collectData(selectedData);
        let csv = '';
        
        for (const [key, data] of Object.entries(allData)) {
            if (Array.isArray(data) && data.length > 0) {
                csv += `\n--- ${key} ---\n`;
                const headers = Object.keys(data[0]);
                csv += headers.join(',') + '\n';
                data.forEach(row => {
                    csv += headers.map(h => JSON.stringify(row[h] || '')).join(',') + '\n';
                });
            }
        }
        
        this.downloadFile(csv, `dashboard_export_${Date.now()}.csv`, 'text/csv');
        this.addToHistory('csv', csv.length);
        this.showToast('Export CSV réussi', 'success');
    }

    async exportJSON(selectedData) {
        const allData = await this.collectData(selectedData);
        const json = JSON.stringify(allData, null, 2);
        
        this.downloadFile(json, `dashboard_export_${Date.now()}.json`, 'application/json');
        this.addToHistory('json', json.length);
        this.showToast('Export JSON réussi', 'success');
    }

    async exportPDF(selectedData) {
        // Génération HTML pour impression
        const allData = await this.collectData(selectedData);
        const html = this.generatePrintHTML(allData);
        const printWindow = window.open('', '_blank');
        printWindow.document.write(html);
        printWindow.document.close();
        printWindow.print();
        
        this.addToHistory('pdf', 0);
        this.showToast('Export PDF lancé', 'success');
    }

    async collectData(selectedData) {
        const result = {};
        
        for (const dataType of selectedData) {
            try {
                switch (dataType) {
                    case 'metrics':
                        result.metrics = (await this.apiGet('/api/metrics'))?.runs || [];
                        break;
                    case 'profiles':
                        result.profiles = (await this.apiGet('/api/profiles'))?.profiles || [];
                        break;
                    case 'configs':
                        result.configs = (await this.apiGet('/api/configs'))?.configs || [];
                        break;
                    case 'logs':
                        result.logs = (await this.apiGet('/api/logs'))?.logs || [];
                        break;
                    case 'proxies':
                        result.proxies = (await this.apiGet('/api/proxy/list'))?.proxies || [];
                        break;
                }
            } catch (e) {
                result[dataType] = [];
            }
        }
        
        return result;
    }

    generatePrintHTML(data) {
        return `
            <!DOCTYPE html>
            <html>
            <head>
                <title>Dashboard Export - ${new Date().toLocaleDateString()}</title>
                <style>
                    body { font-family: Arial, sans-serif; padding: 20px; }
                    h1 { color: #2c3e50; }
                    table { width: 100%; border-collapse: collapse; margin: 20px 0; }
                    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                    th { background-color: #3498db; color: white; }
                    tr:nth-child(even) { background-color: #f2f2f2; }
                </style>
            </head>
            <body>
                <h1>Dashboard Export</h1>
                <p>Date: ${new Date().toLocaleString()}</p>
                ${Object.entries(data).map(([key, items]) => `
                    <h2>${key}</h2>
                    ${Array.isArray(items) && items.length > 0 ? `
                        <table>
                            <tr>${Object.keys(items[0]).map(h => `<th>${h}</th>`).join('')}</tr>
                            ${items.slice(0, 50).map(item => `
                                <tr>${Object.values(item).map(v => `<td>${typeof v === 'object' ? JSON.stringify(v) : v}</td>`).join('')}</tr>
                            `).join('')}
                        </table>
                    ` : '<p>Aucune donnée</p>'}
                `).join('')}
            </body>
            </html>
        `;
    }

    downloadFile(content, filename, mimeType) {
        const blob = new Blob([content], { type: mimeType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
    }

    addToHistory(format, size) {
        this.exportHistory.unshift({
            format,
            date: new Date().toLocaleString(),
            size: this.formatSize(size),
            status: 'success'
        });
        
        const list = document.getElementById('export-history-list');
        if (list) list.innerHTML = this.renderExportHistory();
    }

    formatSize(bytes) {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    }
}

SectionBase.register('exports', ExportsSection);
window.ExportsSection = ExportsSection;
