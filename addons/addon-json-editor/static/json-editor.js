/**
 * JSON Editor avec Monaco Editor
 * Éditeur JSON universel pour data/, site_configs/, addons/
 */

class JSONEditorUI {
    constructor() {
        this.editor = null;
        this.currentFile = null;
        this.currentPath = 'data';
        this.files = [];
        this.folders = [];
        this.unsavedChanges = false;
        this.init();
    }

    async init() {
        // Charger Monaco Editor depuis CDN
        await this.loadMonacoEditor();
        
        // Setup événements
        this.setupEvents();
        
        // Charger la liste de fichiers
        await this.loadFileList();
    }

    async loadMonacoEditor() {
        return new Promise((resolve, reject) => {
            // Charger Monaco depuis CDN
            const script = document.createElement('script');
            script.src = 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.45.0/min/vs/loader.min.js';
            script.onload = () => {
                require.config({ 
                    paths: { 
                        'vs': 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.45.0/min/vs' 
                    }
                });
                
                require(['vs/editor/editor.main'], () => {
                    this.createEditor();
                    resolve();
                });
            };
            script.onerror = reject;
            document.head.appendChild(script);
        });
    }

    createEditor() {
        const container = document.getElementById('json-editor-container');
        if (!container) return;

        this.editor = monaco.editor.create(container, {
            value: '{\n  \n}',
            language: 'json',
            theme: document.body.classList.contains('dark-mode') ? 'vs-dark' : 'vs',
            automaticLayout: true,
            minimap: { enabled: true },
            formatOnPaste: true,
            formatOnType: true,
            tabSize: 2,
            insertSpaces: true,
            wordWrap: 'on',
            scrollBeyondLastLine: false,
            folding: true,
            lineNumbers: 'on',
            renderWhitespace: 'selection'
        });

        // Détection changements
        this.editor.onDidChangeModelContent(() => {
            this.unsavedChanges = true;
            this.updateSaveButton();
        });

        console.log('✅ Monaco Editor initialized');
    }

    setupEvents() {
        // Boutons toolbar
        document.getElementById('json-new-file')?.addEventListener('click', () => this.newFile());
        document.getElementById('json-save-file')?.addEventListener('click', () => this.saveFile());
        document.getElementById('json-delete-file')?.addEventListener('click', () => this.deleteFile());
        document.getElementById('json-format')?.addEventListener('click', () => this.formatJSON());
        document.getElementById('json-validate')?.addEventListener('click', () => this.validateJSON());
        document.getElementById('json-search')?.addEventListener('click', () => this.searchInFiles());

        // Path selector
        document.getElementById('json-path-selector')?.addEventListener('change', (e) => {
            this.currentPath = e.target.value;
            this.loadFileList();
        });

        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                e.preventDefault();
                this.saveFile();
            }
            if ((e.ctrlKey || e.metaKey) && e.key === 'f') {
                e.preventDefault();
                if (this.editor) {
                    this.editor.trigger('', 'actions.find');
                }
            }
        });

        // Warning avant fermeture si changements non sauvegardés
        window.addEventListener('beforeunload', (e) => {
            if (this.unsavedChanges) {
                e.preventDefault();
                e.returnValue = '';
            }
        });
    }

    async loadFileList() {
        try {
            const response = await fetch(`/api/json/browse?path=${encodeURIComponent(this.currentPath)}`);
            const data = await response.json();
            
            this.files = data.files || [];
            this.folders = data.folders || [];
            
            this.renderFileList();
        } catch (error) {
            console.error('Error loading files:', error);
            this.showError('Erreur lors du chargement des fichiers');
        }
    }

    openFolder(folderPath) {
        this.currentPath = folderPath;
        this.loadFileList();
    }

    renderFileList() {
        const container = document.getElementById('json-file-list');
        if (!container) return;

        let html = '<div class="file-tree">';

        // Breadcrumb de navigation
        html += '<div class="breadcrumb">';
        
        // Racines
        const rootPaths = ['data', 'site_configs', 'addons'];
        if (rootPaths.includes(this.currentPath)) {
            // On est à la racine
            html += `<span class="breadcrumb-current">${this.currentPath}</span>`;
        } else {
            // Bouton de retour vers les dossiers parents
            html += `<button class="breadcrumb-back" onclick="jsonEditor.goToParent()">⬅️ Retour</button>`;
            
            // Afficher le chemin complet
            const parts = this.currentPath.split('/');
            html += parts.map((part, i) => {
                const pathUpToHere = parts.slice(0, i + 1).join('/');
                const isLast = i === parts.length - 1;
                if (isLast) {
                    return `<span class="breadcrumb-current">${part}</span>`;
                }
                return `<span class="breadcrumb-item" onclick="jsonEditor.openFolder('${pathUpToHere}')">${part}</span>`;
            }).join('<span class="breadcrumb-separator">/</span>');
        }
        
        html += '</div>';

        // Folders
        if (this.folders.length > 0) {
            html += '<div class="folder-section">';
            html += '<div class="section-title">📁 Dossiers</div>';
            this.folders.forEach(folder => {
                html += `
                    <div class="folder-item" onclick="jsonEditor.openFolder('${folder.path}')">
                        📁 ${folder.name}
                    </div>
                `;
            });
            html += '</div>';
        }

        // Files
        if (this.files.length > 0) {
            html += '<div class="files-section">';
            html += '<div class="section-title">📄 Fichiers JSON</div>';
            this.files.forEach(file => {
                const isActive = this.currentFile === file.path;
                const sizeKB = (file.size / 1024).toFixed(2);
                html += `
                    <div class="file-item ${isActive ? 'active' : ''}" onclick="jsonEditor.openFile('${file.path}')">
                        <span class="file-icon">📄</span>
                        <span class="file-name">${file.name}</span>
                        <span class="file-size">${sizeKB} KB</span>
                    </div>
                `;
            });
            html += '</div>';
        } else {
            html += '<div class="no-files">Aucun fichier JSON trouvé dans ce dossier</div>';
        }

        html += '</div>';
        container.innerHTML = html;
        
        // Mettre à jour le sélecteur de chemin
        const pathSelector = document.getElementById('json-path-selector');
        if (pathSelector) {
            pathSelector.value = this.currentPath;
        }
    }

    goToParent() {
        const parts = this.currentPath.split('/');
        if (parts.length > 1) {
            parts.pop();
            this.currentPath = parts.join('/');
            this.loadFileList();
        }
    }

    async openFile(filePath) {
        // Vérifier changements non sauvegardés
        if (this.unsavedChanges) {
            if (!confirm('Des modifications non sauvegardées seront perdues. Continuer ?')) {
                return;
            }
        }

        try {
            const response = await fetch(`/api/json/read?path=${encodeURIComponent(filePath)}`);
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }

            // Mettre à jour l'éditeur
            if (this.editor) {
                const formatted = JSON.stringify(data.content, null, 2);
                this.editor.setValue(formatted);
                this.currentFile = filePath;
                this.unsavedChanges = false;
                this.updateSaveButton();
                
                // Mettre à jour l'UI
                document.getElementById('json-current-file').textContent = data.name;
                this.renderFileList();
                
                console.log(`✅ Fichier ouvert: ${filePath}`);
            }
        } catch (error) {
            console.error('Error opening file:', error);
            this.showError('Erreur lors de l\'ouverture du fichier');
        }
    }

    async saveFile() {
        if (!this.currentFile) {
            this.showError('Aucun fichier ouvert');
            return;
        }

        if (!this.editor) return;

        try {
            // Récupérer le contenu de l'éditeur
            const content = this.editor.getValue();
            
            // Valider JSON
            let jsonContent;
            try {
                jsonContent = JSON.parse(content);
            } catch (e) {
                this.showError('JSON invalide: ' + e.message);
                return;
            }

            // Sauvegarder
            const response = await fetch('/api/json/write', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    path: this.currentFile,
                    content: jsonContent,
                    create_backup: true
                })
            });

            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }

            this.unsavedChanges = false;
            this.updateSaveButton();
            this.showSuccess('✅ Fichier sauvegardé avec succès');
            
            console.log(`✅ Fichier sauvegardé: ${this.currentFile}`);
        } catch (error) {
            console.error('Error saving file:', error);
            this.showError('Erreur lors de la sauvegarde');
        }
    }

    async newFile() {
        const filename = prompt('Nom du nouveau fichier (avec .json):');
        if (!filename) return;

        if (!filename.endsWith('.json')) {
            this.showError('Le nom doit se terminer par .json');
            return;
        }

        const filePath = `${this.currentPath}/${filename}`;

        try {
            const response = await fetch('/api/json/create', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    path: filePath,
                    content: {}
                })
            });

            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }

            // Recharger la liste et ouvrir le fichier
            await this.loadFileList();
            await this.openFile(filePath);
            
            this.showSuccess('✅ Fichier créé');
        } catch (error) {
            console.error('Error creating file:', error);
            this.showError('Erreur lors de la création du fichier');
        }
    }

    async deleteFile() {
        if (!this.currentFile) {
            this.showError('Aucun fichier ouvert');
            return;
        }

        if (!confirm(`Supprimer le fichier ${this.currentFile} ?\nUne sauvegarde sera créée.`)) {
            return;
        }

        try {
            const response = await fetch('/api/json/delete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    path: this.currentFile,
                    create_backup: true
                })
            });

            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }

            // Réinitialiser l'éditeur
            if (this.editor) {
                this.editor.setValue('{\n  \n}');
            }
            this.currentFile = null;
            document.getElementById('json-current-file').textContent = 'Aucun fichier';
            
            // Recharger la liste
            await this.loadFileList();
            
            this.showSuccess('✅ Fichier supprimé (sauvegarde créée)');
        } catch (error) {
            console.error('Error deleting file:', error);
            this.showError('Erreur lors de la suppression');
        }
    }

    formatJSON() {
        if (!this.editor) return;

        try {
            const content = this.editor.getValue();
            const parsed = JSON.parse(content);
            const formatted = JSON.stringify(parsed, null, 2);
            this.editor.setValue(formatted);
            this.showSuccess('✅ JSON formaté');
        } catch (e) {
            this.showError('JSON invalide: ' + e.message);
        }
    }

    async validateJSON() {
        if (!this.editor) return;

        try {
            const content = this.editor.getValue();
            let parsed;
            
            // Tentative de parsing
            try {
                parsed = JSON.parse(content);
            } catch (e) {
                // Afficher l'erreur de syntaxe avec ligne/colonne
                let errorMsg = 'JSON invalide: ' + e.message;
                
                // Monaco peut afficher les erreurs directement
                const model = this.editor.getModel();
                if (model && e.lineNumber !== undefined && e.columnNumber !== undefined) {
                    monaco.editor.setModelMarkers(model, 'json', [{
                        severity: monaco.MarkerSeverity.Error,
                        startLineNumber: e.lineNumber || 1,
                        startColumn: e.columnNumber || 1,
                        endLineNumber: e.lineNumber || 1,
                        endColumn: (e.columnNumber || 1) + 1,
                        message: e.message
                    }]);
                    
                    // Positionner le curseur sur l'erreur
                    this.editor.revealLineInCenter(e.lineNumber || 1);
                    this.editor.setPosition({ lineNumber: e.lineNumber || 1, column: e.columnNumber || 1 });
                }
                
                this.showError(errorMsg);
                return;
            }
            
            // Nettoyer les marqueurs précédents
            const model = this.editor.getModel();
            if (model) {
                monaco.editor.setModelMarkers(model, 'json', []);
            }
            
            // Validation sémantique (optionnelle, appelle le backend)
            const response = await fetch('/api/json/validate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ content: parsed })
            });

            const data = await response.json();
            
            if (data.valid) {
                // Vérifications supplémentaires
                const warnings = [];
                
                // Vérifier la profondeur d'imbrication
                const depth = this.getJSONDepth(parsed);
                if (depth > 10) {
                    warnings.push(`Imbrication profonde détectée (${depth} niveaux)`);
                }
                
                // Vérifier la taille
                const sizeKB = (content.length / 1024).toFixed(2);
                if (sizeKB > 1000) {
                    warnings.push(`Fichier volumineux (${sizeKB} KB)`);
                }
                
                let message = '✅ JSON valide';
                if (warnings.length > 0) {
                    message += ' - Avertissements: ' + warnings.join(', ');
                }
                
                this.showSuccess(message);
            } else {
                this.showError('Erreurs: ' + data.errors.join(', '));
            }
        } catch (e) {
            this.showError('Erreur lors de la validation: ' + e.message);
        }
    }
    
    getJSONDepth(obj) {
        if (typeof obj !== 'object' || obj === null) return 0;
        if (Array.isArray(obj)) {
            return obj.length > 0 ? 1 + Math.max(...obj.map(this.getJSONDepth.bind(this))) : 1;
        }
        const values = Object.values(obj);
        return values.length > 0 ? 1 + Math.max(...values.map(this.getJSONDepth.bind(this))) : 1;
    }

    async searchInFiles() {
        const query = prompt('Rechercher dans tous les fichiers JSON:');
        if (!query) return;

        try {
            const response = await fetch(`/api/json/search?query=${encodeURIComponent(query)}&path=${this.currentPath}`);
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }

            // Afficher les résultats
            this.displaySearchResults(query, data.results);
        } catch (error) {
            console.error('Error searching:', error);
            this.showError('Erreur lors de la recherche');
        }
    }

    displaySearchResults(query, results) {
        const modal = document.getElementById('search-results-modal');
        const container = document.getElementById('search-results-container');
        
        if (!modal || !container) return;

        let html = `<h3>Résultats pour "${query}" (${results.length} fichiers)</h3>`;
        
        if (results.length === 0) {
            html += '<p>Aucun résultat trouvé</p>';
        } else {
            results.forEach(result => {
                html += `
                    <div class="search-result">
                        <div class="result-file" onclick="jsonEditor.openFile('${result.file}')">
                            📄 ${result.file}
                        </div>
                        <div class="result-matches">
                            ${result.matches.map(m => `
                                <div class="match-line">
                                    Ligne ${m.line}: ${this.highlightQuery(m.text, query)}
                                </div>
                            `).join('')}
                        </div>
                    </div>
                `;
            });
        }

        container.innerHTML = html;
        modal.style.display = 'block';
    }

    highlightQuery(text, query) {
        const regex = new RegExp(`(${query})`, 'gi');
        return text.replace(regex, '<mark>$1</mark>');
    }

    updateSaveButton() {
        const btn = document.getElementById('json-save-file');
        if (btn) {
            btn.disabled = !this.unsavedChanges;
            btn.style.opacity = this.unsavedChanges ? '1' : '0.5';
        }
    }

    showError(message) {
        console.error(message);
        // Utiliser le système de toast du dashboard si disponible
        if (window.app && window.app.showError) {
            window.app.showError(message);
        } else {
            alert('❌ ' + message);
        }
    }

    showSuccess(message) {
        console.log(message);
        if (window.app && window.app.showSuccess) {
            window.app.showSuccess(message);
        } else {
            // Notification simple
            const toast = document.createElement('div');
            toast.className = 'toast success';
            toast.textContent = message;
            document.body.appendChild(toast);
            setTimeout(() => toast.remove(), 3000);
        }
    }

    // Méthode pour changer le thème de Monaco
    setTheme(isDark) {
        if (this.editor) {
            monaco.editor.setTheme(isDark ? 'vs-dark' : 'vs');
        }
    }
}

// Instance globale
let jsonEditor = null;

// Initialiser quand le DOM est prêt
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('json-editor-container')) {
        jsonEditor = new JSONEditorUI();
    }
});
