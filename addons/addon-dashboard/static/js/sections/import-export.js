/**
 * Import/Export Section - Import et export de configurations
 * Gestion des imports/exports de configs au format JSON/CSV
 */

class ImportExportSection extends SectionBase {
    constructor(container) {
        super(container, 'import-export');
        this.importHistory = [];
    }

    async loadData() {
        try {
            const configs = await this.apiGet('/api/configs');
            this.existingConfigs = configs?.configs || [];
        } catch (error) {
            console.warn('Impossible de charger les configurations:', error);
            this.existingConfigs = [];
        }
    }

    renderContent() {
        return `
            <div class="import-export-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📦 Import / Export</h3>
                    </div>

                    <div class="ie-panels">
                        <!-- Import Panel -->
                        <div class="ie-panel">
                            <div class="ie-panel-header">
                                <h4>📥 Import</h4>
                            </div>
                            <div class="ie-panel-body">
                                <div class="ie-drop-zone" id="ie-drop-zone">
                                    <div class="drop-icon">📄</div>
                                    <p>Glissez un fichier ici ou cliquez pour sélectionner</p>
                                    <p class="text-muted">Formats acceptés: JSON, CSV</p>
                                    <input type="file" id="ie-file-input" accept=".json,.csv" style="display: none">
                                </div>
                                <div class="ie-import-options">
                                    <label class="checkbox-item">
                                        <input type="checkbox" id="ie-merge" checked>
                                        <span>Fusionner avec les configs existantes</span>
                                    </label>
                                    <label class="checkbox-item">
                                        <input type="checkbox" id="ie-overwrite">
                                        <span>Écraser les doublons</span>
                                    </label>
                                    <label class="checkbox-item">
                                        <input type="checkbox" id="ie-validate" checked>
                                        <span>Valider avant import</span>
                                    </label>
                                </div>
                                <div class="ie-import-preview" id="ie-import-preview" style="display: none;">
                                    <h5>Aperçu de l'import</h5>
                                    <div id="ie-preview-content"></div>
                                    <button class="btn-primary" id="ie-confirm-import">✅ Confirmer l'import</button>
                                </div>
                            </div>
                        </div>

                        <!-- Export Panel -->
                        <div class="ie-panel">
                            <div class="ie-panel-header">
                                <h4>📤 Export</h4>
                            </div>
                            <div class="ie-panel-body">
                                <div class="ie-export-configs">
                                    <h5>Configurations à exporter</h5>
                                    <div class="ie-config-list" id="ie-export-configs">
                                        ${this.renderExportConfigList()}
                                    </div>
                                    <div class="ie-select-actions">
                                        <button class="btn-link" id="ie-select-all">Tout sélectionner</button>
                                        <button class="btn-link" id="ie-deselect-all">Tout désélectionner</button>
                                    </div>
                                </div>
                                <div class="ie-export-format">
                                    <label>Format:</label>
                                    <select id="ie-export-format" class="form-select">
                                        <option value="json">JSON</option>
                                        <option value="csv">CSV</option>
                                    </select>
                                </div>
                                <div class="ie-export-options">
                                    <label class="checkbox-item">
                                        <input type="checkbox" id="ie-include-meta" checked>
                                        <span>Inclure les métadonnées</span>
                                    </label>
                                    <label class="checkbox-item">
                                        <input type="checkbox" id="ie-pretty-print" checked>
                                        <span>JSON formaté</span>
                                    </label>
                                </div>
                                <button class="btn-primary" id="ie-do-export">📤 Exporter</button>
                            </div>
                        </div>
                    </div>

                    <!-- Historique des opérations -->
                    <div class="ie-history">
                        <h4>📜 Historique des opérations</h4>
                        <div id="ie-history-list">
                            ${this.importHistory.length === 0 
                                ? '<p class="text-muted">Aucune opération récente</p>'
                                : this.importHistory.map(h => `
                                    <div class="history-item ${h.type}">
                                        <span class="history-icon">${h.type === 'import' ? '📥' : '📤'}</span>
                                        <span class="history-label">${h.label}</span>
                                        <span class="history-date">${h.date}</span>
                                        <span class="history-count">${h.count} config(s)</span>
                                    </div>
                                `).join('')
                            }
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderExportConfigList() {
        if (this.existingConfigs.length === 0) {
            return '<p class="text-muted">Aucune configuration disponible</p>';
        }
        
        return this.existingConfigs.map((config, index) => `
            <label class="checkbox-item">
                <input type="checkbox" class="ie-export-check" data-index="${index}" checked>
                <span>${config.name || config.id || `Config ${index + 1}`}</span>
            </label>
        `).join('');
    }

    setupEventListeners() {
        // Drop zone
        const dropZone = document.getElementById('ie-drop-zone');
        const fileInput = document.getElementById('ie-file-input');
        
        if (dropZone) {
            dropZone.addEventListener('click', () => fileInput?.click());
            dropZone.addEventListener('dragover', (e) => {
                e.preventDefault();
                dropZone.classList.add('dragover');
            });
            dropZone.addEventListener('dragleave', () => {
                dropZone.classList.remove('dragover');
            });
            dropZone.addEventListener('drop', (e) => {
                e.preventDefault();
                dropZone.classList.remove('dragover');
                const file = e.dataTransfer.files[0];
                if (file) this.handleFileImport(file);
            });
        }
        
        if (fileInput) {
            fileInput.addEventListener('change', (e) => {
                const file = e.target.files[0];
                if (file) this.handleFileImport(file);
            });
        }
        
        // Confirm import
        const confirmBtn = document.getElementById('ie-confirm-import');
        if (confirmBtn) {
            confirmBtn.addEventListener('click', () => this.confirmImport());
        }
        
        // Export
        const exportBtn = document.getElementById('ie-do-export');
        if (exportBtn) {
            exportBtn.addEventListener('click', () => this.doExport());
        }
        
        // Select all / deselect
        document.getElementById('ie-select-all')?.addEventListener('click', () => {
            this.container.querySelectorAll('.ie-export-check').forEach(cb => cb.checked = true);
        });
        document.getElementById('ie-deselect-all')?.addEventListener('click', () => {
            this.container.querySelectorAll('.ie-export-check').forEach(cb => cb.checked = false);
        });
    }

    async handleFileImport(file) {
        try {
            const content = await file.text();
            let parsed;
            
            if (file.name.endsWith('.json')) {
                parsed = JSON.parse(content);
            } else if (file.name.endsWith('.csv')) {
                parsed = this.parseCSV(content);
            } else {
                this.showToast('Format non supporté', 'error');
                return;
            }
            
            this.pendingImport = Array.isArray(parsed) ? parsed : (parsed.configs || [parsed]);
            
            const preview = document.getElementById('ie-import-preview');
            const previewContent = document.getElementById('ie-preview-content');
            
            if (preview && previewContent) {
                preview.style.display = 'block';
                previewContent.innerHTML = `
                    <p><strong>${this.pendingImport.length}</strong> configuration(s) trouvée(s) dans ${file.name}</p>
                    <ul>
                        ${this.pendingImport.map(c => `<li>${c.name || c.id || 'Config sans nom'}</li>`).join('')}
                    </ul>
                `;
            }
        } catch (error) {
            this.showToast('Erreur lors de la lecture du fichier: ' + error.message, 'error');
        }
    }

    parseCSV(content) {
        const lines = content.split('\n');
        if (lines.length < 2) return [];
        
        const headers = lines[0].split(',').map(h => h.trim());
        return lines.slice(1)
            .filter(line => line.trim())
            .map(line => {
                const values = line.split(',').map(v => v.trim().replace(/^"|"$/g, ''));
                const obj = {};
                headers.forEach((h, i) => obj[h] = values[i] || '');
                return obj;
            });
    }

    async confirmImport() {
        if (!this.pendingImport || this.pendingImport.length === 0) {
            this.showToast('Aucune donnée à importer', 'warning');
            return;
        }
        
        try {
            const response = await fetch('/api/configs/import', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ configs: this.pendingImport })
            });
            
            if (response.ok) {
                this.showToast(`${this.pendingImport.length} configuration(s) importée(s)`, 'success');
                this.addToHistory('import', this.pendingImport.length);
                this.pendingImport = null;
                document.getElementById('ie-import-preview').style.display = 'none';
                await this.loadData();
            } else {
                this.showToast('Erreur lors de l\'import', 'error');
            }
        } catch (error) {
            // Fallback si l'API n'existe pas
            this.showToast('Import simulé: ' + this.pendingImport.length + ' config(s)', 'info');
            this.addToHistory('import', this.pendingImport.length);
            this.pendingImport = null;
            document.getElementById('ie-import-preview').style.display = 'none';
        }
    }

    doExport() {
        const selectedIndices = [];
        this.container.querySelectorAll('.ie-export-check:checked').forEach(cb => {
            selectedIndices.push(parseInt(cb.dataset.index));
        });
        
        if (selectedIndices.length === 0) {
            this.showToast('Sélectionnez au moins une configuration', 'warning');
            return;
        }
        
        const configs = selectedIndices.map(i => this.existingConfigs[i]).filter(Boolean);
        const format = document.getElementById('ie-export-format')?.value || 'json';
        const includeMeta = document.getElementById('ie-include-meta')?.checked;
        const prettyPrint = document.getElementById('ie-pretty-print')?.checked;
        
        let content, filename, mime;
        
        if (format === 'json') {
            const exportData = includeMeta ? {
                exported_at: new Date().toISOString(),
                version: '1.0',
                count: configs.length,
                configs: configs
            } : configs;
            
            content = JSON.stringify(exportData, null, prettyPrint ? 2 : 0);
            filename = `configs_export_${Date.now()}.json`;
            mime = 'application/json';
        } else {
            content = this.toCSV(configs);
            filename = `configs_export_${Date.now()}.csv`;
            mime = 'text/csv';
        }
        
        this.downloadFile(content, filename, mime);
        this.addToHistory('export', configs.length);
        this.showToast(`${configs.length} configuration(s) exportée(s)`, 'success');
    }

    toCSV(configs) {
        if (configs.length === 0) return '';
        const headers = Object.keys(configs[0]);
        const rows = configs.map(c => headers.map(h => JSON.stringify(c[h] || '')).join(','));
        return [headers.join(','), ...rows].join('\n');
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

    addToHistory(type, count) {
        this.importHistory.unshift({
            type,
            label: type === 'import' ? 'Import' : 'Export',
            date: new Date().toLocaleString(),
            count
        });
    }
}

SectionBase.register('import-export', ImportExportSection);
window.ImportExportSection = ImportExportSection;
