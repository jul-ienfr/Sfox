/**
 * JSON Editor Component
 * Éditeur JSON avancé avec validation et formatage
 */

class JSONEditor {
    constructor() {
        this.currentFile = null;
        this.editor = null;
        this.files = { configs: [], data: [] };
        this.isDirty = false;
    }

    async init() {
        this.createEditorUI();
        await this.loadFilesList();
        this.setupEventListeners();
    }

    createEditorUI() {
        const container = document.getElementById('tab-advanced');
        if (!container) return;

        container.innerHTML = `
            <div class="tab-header">
                <h2>JSON Editor</h2>
                <p>Éditeur avancé avec validation syntaxique</p>
            </div>
            <div class="tab-body">
                <div class="json-editor-container">
                    <div class="json-editor-sidebar">
                        <h3>Fichiers</h3>
                        <div class="file-category">
                            <h4>Site Configs</h4>
                            <div id="files-configs" class="file-list"></div>
                        </div>
                        <div class="file-category">
                            <h4>Data</h4>
                            <div id="files-data" class="file-list"></div>
                        </div>
                    </div>
                    <div class="json-editor-main">
                        <div class="editor-toolbar">
                            <div class="editor-info">
                                <span id="editor-filename">Aucun fichier sélectionné</span>
                                <span id="editor-status" class="status-indicator"></span>
                            </div>
                            <div class="editor-actions">
                                <button id="btn-validate" class="btn btn-secondary" disabled>
                                    ✓ Valider
                                </button>
                                <button id="btn-format" class="btn btn-secondary" disabled>
                                    ⚡ Formater
                                </button>
                                <button id="btn-save" class="btn btn-primary" disabled>
                                    💾 Sauvegarder
                                </button>
                            </div>
                        </div>
                        <div class="editor-content">
                            <textarea id="json-textarea" placeholder="Sélectionnez un fichier pour commencer..."></textarea>
                            <div id="editor-stats" class="editor-stats"></div>
                        </div>
                        <div id="editor-messages" class="editor-messages"></div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadFilesList() {
        try {
            const response = await fetch('/api/json-editor/files');
            const data = await response.json();
            this.files = data;
            this.renderFilesList();
        } catch (error) {
            this.showMessage('Erreur lors du chargement des fichiers', 'error');
        }
    }

    renderFilesList() {
        const configsList = document.getElementById('files-configs');
        const dataList = document.getElementById('files-data');

        if (configsList) {
            configsList.innerHTML = this.files.configs.map(file => `
                <div class="file-item" data-path="${file.path}">
                    <span class="file-name">${file.name}</span>
                    <span class="file-size">${this.formatBytes(file.size)}</span>
                </div>
            `).join('');
        }

        if (dataList) {
            dataList.innerHTML = this.files.data.map(file => `
                <div class="file-item" data-path="${file.path}">
                    <span class="file-name">${file.name}</span>
                    <span class="file-size">${this.formatBytes(file.size)}</span>
                </div>
            `).join('');
        }
    }

    setupEventListeners() {
        // Sélection de fichier
        document.querySelectorAll('.file-item').forEach(item => {
            item.addEventListener('click', () => {
                if (this.isDirty && !confirm('Modifications non sauvegardées. Continuer ?')) {
                    return;
                }
                this.loadFile(item.dataset.path);
            });
        });

        // Boutons d'action
        const btnValidate = document.getElementById('btn-validate');
        const btnFormat = document.getElementById('btn-format');
        const btnSave = document.getElementById('btn-save');
        const textarea = document.getElementById('json-textarea');

        if (btnValidate) {
            btnValidate.addEventListener('click', () => this.validateContent());
        }

        if (btnFormat) {
            btnFormat.addEventListener('click', () => this.formatContent());
        }

        if (btnSave) {
            btnSave.addEventListener('click', () => this.saveFile());
        }

        if (textarea) {
            textarea.addEventListener('input', () => {
                this.isDirty = true;
                this.updateStatus('modified');
                this.validateContentLive();
            });
        }
    }

    async loadFile(path) {
        try {
            const response = await fetch('/api/json-editor/load', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path })
            });

            const result = await response.json();

            if (result.success) {
                this.currentFile = path;
                this.isDirty = false;
                
                const textarea = document.getElementById('json-textarea');
                const filename = document.getElementById('editor-filename');
                
                if (textarea) textarea.value = result.raw;
                if (filename) filename.textContent = path;
                
                this.updateStatus('valid');
                this.enableEditor();
                this.showMessage(`Fichier chargé : ${path}`, 'success');
                
                // Validation automatique
                await this.validateContent();
            } else {
                this.showMessage(`Erreur : ${result.error}`, 'error');
            }
        } catch (error) {
            this.showMessage('Erreur lors du chargement', 'error');
        }
    }

    async saveFile() {
        if (!this.currentFile) return;

        const textarea = document.getElementById('json-textarea');
        const content = textarea ? textarea.value : '';

        try {
            const response = await fetch('/api/json-editor/save', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    path: this.currentFile,
                    content
                })
            });

            const result = await response.json();

            if (result.success) {
                this.isDirty = false;
                this.updateStatus('saved');
                this.showMessage('Fichier sauvegardé avec succès', 'success');
            } else {
                this.showMessage(`Erreur : ${result.error}`, 'error');
            }
        } catch (error) {
            this.showMessage('Erreur lors de la sauvegarde', 'error');
        }
    }

    async validateContent() {
        const textarea = document.getElementById('json-textarea');
        const content = textarea ? textarea.value : '';

        if (!content.trim()) {
            this.showMessage('Le contenu est vide', 'warning');
            return;
        }

        try {
            const response = await fetch('/api/json-editor/validate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ content })
            });

            const result = await response.json();

            if (result.valid) {
                this.updateStatus('valid');
                this.showStats(result.stats);
                this.showMessage('✓ JSON valide', 'success');
            } else {
                this.updateStatus('error');
                this.showMessage(
                    `Erreur ligne ${result.line}, colonne ${result.column}: ${result.error}`,
                    'error'
                );
            }
        } catch (error) {
            this.showMessage('Erreur lors de la validation', 'error');
        }
    }

    async validateContentLive() {
        const textarea = document.getElementById('json-textarea');
        const content = textarea ? textarea.value : '';

        if (!content.trim()) return;

        try {
            const response = await fetch('/api/json-editor/validate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ content })
            });

            const result = await response.json();

            if (result.valid) {
                this.updateStatus('valid');
                this.showStats(result.stats);
            } else {
                this.updateStatus('error');
            }
        } catch (error) {
            // Ignore les erreurs de validation live
        }
    }

    async formatContent() {
        const textarea = document.getElementById('json-textarea');
        const content = textarea ? textarea.value : '';

        if (!content.trim()) return;

        try {
            const response = await fetch('/api/json-editor/format', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ content, indent: 2 })
            });

            const result = await response.json();

            if (result.success && textarea) {
                textarea.value = result.formatted;
                this.isDirty = true;
                this.showMessage('Contenu formaté', 'success');
            } else {
                this.showMessage(`Erreur : ${result.error}`, 'error');
            }
        } catch (error) {
            this.showMessage('Erreur lors du formatage', 'error');
        }
    }

    updateStatus(status) {
        const statusEl = document.getElementById('editor-status');
        if (!statusEl) return;

        const statusMap = {
            'valid': { text: '✓ Valide', class: 'status-success' },
            'error': { text: '✗ Erreur', class: 'status-error' },
            'modified': { text: '● Modifié', class: 'status-warning' },
            'saved': { text: '✓ Sauvegardé', class: 'status-success' }
        };

        const config = statusMap[status] || statusMap.valid;
        statusEl.textContent = config.text;
        statusEl.className = `status-indicator ${config.class}`;
    }

    showStats(stats) {
        const statsEl = document.getElementById('editor-stats');
        if (!statsEl || !stats) return;

        statsEl.innerHTML = `
            <div class="stat-item">
                <span class="stat-label">Clés:</span>
                <span class="stat-value">${stats.keys}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">Profondeur:</span>
                <span class="stat-value">${stats.depth}</span>
            </div>
            <div class="stat-item">
                <span class="stat-label">Taille:</span>
                <span class="stat-value">${this.formatBytes(stats.size)}</span>
            </div>
        `;
    }

    showMessage(message, type = 'info') {
        const messagesEl = document.getElementById('editor-messages');
        if (!messagesEl) return;

        messagesEl.innerHTML = `
            <div class="alert alert-${type}">
                ${message}
            </div>
        `;

        setTimeout(() => {
            messagesEl.innerHTML = '';
        }, 5000);
    }

    enableEditor() {
        document.getElementById('btn-validate')?.removeAttribute('disabled');
        document.getElementById('btn-format')?.removeAttribute('disabled');
        document.getElementById('btn-save')?.removeAttribute('disabled');
        document.getElementById('json-textarea')?.removeAttribute('disabled');
    }

    formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    }
}

// Export global
window.JSONEditor = JSONEditor;
