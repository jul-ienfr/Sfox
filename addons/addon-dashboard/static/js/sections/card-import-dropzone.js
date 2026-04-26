/**
 * Card Import DropZone Component
 * Phase Frontend 1: Drag & drop file upload with format detection
 * 
 * Provides a visual drag and drop zone for card file uploads with:
 * - Multi-file support
 * - Visual feedback during drag operations
 * - Automatic format detection preview
 * - File validation
 */

class CardImportDropZone {
    constructor(options = {}) {
        this.container = options.container || document.body;
        this.onFilesSelected = options.onFilesSelected || (() => {});
        this.onFileAnalyzed = options.onFileAnalyzed || (() => {});
        this.acceptedFormats = options.acceptedFormats || [
            '.txt', '.csv', '.json', '.xml', '.yaml', '.yml', 
            '.xlsx', '.xls', '.zip', '.gz', '.bz2'
        ];
        this.maxFileSize = options.maxFileSize || 50 * 1024 * 1024; // 50MB
        this.allowMultiple = options.allowMultiple !== false;
        
        this.dragCounter = 0;
        this.selectedFiles = [];
        
        this.init();
    }
    
    init() {
        this.render();
        this.attachEventListeners();
    }
    
    render() {
        this.container.innerHTML = `
            <div class="card-import-dropzone" data-dropzone>
                <div class="dropzone-content">
                    <div class="dropzone-icon">
                        <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                            <polyline points="17 8 12 3 7 8"/>
                            <line x1="12" y1="3" x2="12" y2="15"/>
                        </svg>
                    </div>
                    <div class="dropzone-text">
                        <h3>Glissez vos fichiers ici</h3>
                        <p>ou <span class="browse-link">parcourir</span> pour sélectionner</p>
                        <p class="dropzone-hint">
                            Formats supportés: TXT, CSV, JSON, XML, YAML, Excel, ZIP
                            <br>Max: ${this.maxFileSize / 1024 / 1024}MB par fichier
                            ${this.allowMultiple ? '<br>Fichiers multiples autorisés' : ''}
                        </p>
                    </div>
                    <input type="file" 
                           class="dropzone-input" 
                           ${this.allowMultiple ? 'multiple' : ''} 
                           accept="${this.acceptedFormats.join(',')}"
                           style="display: none;">
                </div>
                <div class="dropzone-files" style="display: none;">
                    <!-- File list will be rendered here -->
                </div>
                <div class="dropzone-overlay" style="display: none;">
                    <div class="dropzone-overlay-content">
                        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                            <polyline points="17 8 12 3 7 8"/>
                            <line x1="12" y1="3" x2="12" y2="15"/>
                        </svg>
                        <p>Déposez les fichiers pour importer</p>
                    </div>
                </div>
            </div>
        `;
        
        this.dropzone = this.container.querySelector('[data-dropzone]');
        this.input = this.dropzone.querySelector('.dropzone-input');
        this.filesContainer = this.dropzone.querySelector('.dropzone-files');
        this.overlay = this.dropzone.querySelector('.dropzone-overlay');
    }
    
    attachEventListeners() {
        // Drag events
        this.dropzone.addEventListener('dragenter', this.handleDragEnter.bind(this));
        this.dropzone.addEventListener('dragover', this.handleDragOver.bind(this));
        this.dropzone.addEventListener('dragleave', this.handleDragLeave.bind(this));
        this.dropzone.addEventListener('drop', this.handleDrop.bind(this));
        
        // Click to browse
        const browseLink = this.dropzone.querySelector('.browse-link');
        browseLink.addEventListener('click', () => this.input.click());
        
        // File input change
        this.input.addEventListener('change', this.handleFileSelect.bind(this));
        
        // Prevent default drag behaviors on document
        document.addEventListener('dragenter', this.handleDocumentDragEnter.bind(this));
        document.addEventListener('dragover', (e) => e.preventDefault());
        document.addEventListener('drop', (e) => e.preventDefault());
    }
    
    handleDocumentDragEnter(e) {
        // Track if entering from outside the dropzone
        if (e.target === this.dropzone || !this.dropzone.contains(e.target)) {
            this.dragCounter = 0;
        }
    }
    
    handleDragEnter(e) {
        e.preventDefault();
        e.stopPropagation();
        this.dragCounter++;
        this.showOverlay();
    }
    
    handleDragOver(e) {
        e.preventDefault();
        e.stopPropagation();
        this.dropzone.classList.add('drag-over');
    }
    
    handleDragLeave(e) {
        e.preventDefault();
        e.stopPropagation();
        this.dragCounter--;
        
        if (this.dragCounter === 0) {
            this.dropzone.classList.remove('drag-over');
            this.hideOverlay();
        }
    }
    
    handleDrop(e) {
        e.preventDefault();
        e.stopPropagation();
        this.dropzone.classList.remove('drag-over');
        this.hideOverlay();
        this.dragCounter = 0;
        
        const files = Array.from(e.dataTransfer.files);
        this.processFiles(files);
    }
    
    handleFileSelect(e) {
        const files = Array.from(e.target.files);
        this.processFiles(files);
        // Reset input to allow selecting the same file again
        this.input.value = '';
    }
    
    async processFiles(files) {
        const validFiles = [];
        const rejectedFiles = [];
        
        for (const file of files) {
            // Validate file size
            if (file.size > this.maxFileSize) {
                rejectedFiles.push({
                    file: file.name,
                    reason: `Fichier trop volumineux (max ${this.maxFileSize / 1024 / 1024}MB)`
                });
                continue;
            }
            
            // Validate file extension
            const ext = '.' + file.name.split('.').pop().toLowerCase();
            if (!this.acceptedFormats.includes(ext)) {
                rejectedFiles.push({
                    file: file.name,
                    reason: 'Format de fichier non supporté'
                });
                continue;
            }
            
            validFiles.push(file);
        }
        
        if (rejectedFiles.length > 0) {
            this.showRejectedFiles(rejectedFiles);
        }
        
        if (validFiles.length === 0) {
            return;
        }
        
        // Add to selected files
        if (this.allowMultiple) {
            this.selectedFiles = [...this.selectedFiles, ...validFiles];
        } else {
            this.selectedFiles = [validFiles[0]];
        }
        
        this.renderFileList();
        this.onFilesSelected(this.selectedFiles);
        
        // Analyze files
        for (const file of validFiles) {
            await this.analyzeFile(file);
        }
    }
    
    async analyzeFile(file) {
        try {
            const formData = new FormData();
            formData.append('file', file);
            
            const response = await fetch('/api/card-checker/cards/analyze', {
                method: 'POST',
                body: formData
            });
            
            if (!response.ok) {
                throw new Error('Failed to analyze file');
            }
            
            const analysis = await response.json();
            
            // Update file with analysis
            const fileItem = this.selectedFiles.find(f => f.name === file.name);
            if (fileItem) {
                fileItem.analysis = analysis;
                this.renderFileList();
            }
            
            this.onFileAnalyzed(file.name, analysis);
            
        } catch (error) {
            console.error('Error analyzing file:', error);
            this.showFileError(file.name, error.message);
        }
    }
    
    renderFileList() {
        if (this.selectedFiles.length === 0) {
            this.filesContainer.style.display = 'none';
            this.dropzone.querySelector('.dropzone-content').style.display = 'block';
            return;
        }
        
        this.dropzone.querySelector('.dropzone-content').style.display = 'none';
        this.filesContainer.style.display = 'block';
        
        this.filesContainer.innerHTML = `
            <div class="dropzone-files-list">
                ${this.selectedFiles.map((file, index) => this.renderFileItem(file, index)).join('')}
            </div>
            <div class="dropzone-actions">
                <button type="button" class="btn btn-secondary" data-action="clear">
                    Effacer tout
                </button>
                <button type="button" class="btn btn-primary" data-action="import">
                    Importer ${this.selectedFiles.length} fichier${this.selectedFiles.length > 1 ? 's' : ''}
                </button>
            </div>
        `;
        
        // Attach action listeners
        this.filesContainer.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (!action) return;
            
            switch (action.dataset.action) {
                case 'clear':
                    this.clearFiles();
                    break;
                case 'import':
                    this.triggerImport();
                    break;
                case 'remove':
                    const index = parseInt(action.dataset.index);
                    this.removeFile(index);
                    break;
            }
        });
    }
    
    renderFileItem(file, index) {
        const analysis = file.analysis;
        const formatBadge = analysis ? this.getFormatBadge(analysis.format, analysis.confidence) : '';
        const qualityBadge = analysis ? this.getQualityBadge(analysis.quality_score) : '';
        const size = this.formatFileSize(file.size);
        
        return `
            <div class="dropzone-file-item" data-index="${index}">
                <div class="file-icon">
                    ${this.getFileIcon(file.name)}
                </div>
                <div class="file-info">
                    <div class="file-name">${file.name}</div>
                    <div class="file-meta">
                        ${size}
                        ${formatBadge}
                        ${qualityBadge}
                    </div>
                    ${analysis ? `
                        <div class="file-details">
                            ${analysis.row_count ? `<span>${analysis.row_count} lignes</span>` : ''}
                            ${analysis.encoding ? `<span>Encodage: ${analysis.encoding}</span>` : ''}
                            ${analysis.alerts && analysis.alerts.length > 0 ? `
                                <span class="file-alerts">
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <circle cx="12" cy="12" r="10"/>
                                        <line x1="12" y1="8" x2="12" y2="12"/>
                                        <line x1="12" y1="16" x2="12.01" y2="16"/>
                                    </svg>
                                    ${analysis.alerts.length} alerte${analysis.alerts.length > 1 ? 's' : ''}
                                </span>
                            ` : ''}
                        </div>
                    ` : `
                        <div class="file-analyzing">
                            <span class="spinner"></span>
                            Analyse en cours...
                        </div>
                    `}
                </div>
                <button type="button" class="btn btn-icon btn-sm" data-action="remove" data-index="${index}" title="Retirer">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <line x1="18" y1="6" x2="6" y2="18"/>
                        <line x1="6" y1="6" x2="18" y2="18"/>
                    </svg>
                </button>
            </div>
        `;
    }
    
    getFormatBadge(format, confidence) {
        const colors = {
            'emoji_kv': 'purple',
            'csv_comma': 'blue',
            'csv_pipe': 'blue',
            'csv_semicolon': 'blue',
            'json': 'green',
            'excel': 'green'
        };
        
        const color = colors[format] || 'gray';
        const confidenceLevel = confidence >= 0.8 ? 'Élevée' : confidence >= 0.5 ? 'Moyenne' : 'Faible';
        
        return `
            <span class="badge badge-${color}">
                ${format.replace('_', ' ')}
                <small>(${confidenceLevel})</small>
            </span>
        `;
    }
    
    getQualityBadge(score) {
        if (score >= 0.8) {
            return `<span class="badge badge-success">Qualité: Excellente</span>`;
        } else if (score >= 0.5) {
            return `<span class="badge badge-warning">Qualité: Moyenne</span>`;
        }
        return `<span class="badge badge-danger">Qualité: Faible</span>`;
    }
    
    getFileIcon(filename) {
        const ext = filename.split('.').pop().toLowerCase();
        const icons = {
            csv: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/>',
            json: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><text x="8" y="17" font-size="6" fill="currentColor">{}</text>',
            xlsx: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><rect x="8" y="13" width="8" height="6"/><line x1="8" y1="10" x2="16" y2="10"/>',
            zip: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
            txt: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><line x1="10" y1="9" x2="8" y2="9"/>'
        };
        
        return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            ${icons[ext] || icons['txt']}
        </svg>`;
    }
    
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
    
    showOverlay() {
        this.overlay.style.display = 'flex';
    }
    
    hideOverlay() {
        this.overlay.style.display = 'none';
    }
    
    showRejectedFiles(rejected) {
        const message = rejected.map(r => `${r.file}: ${r.reason}`).join('\n');
        alert(`Certains fichiers n'ont pas été ajoutés:\n\n${message}`);
    }
    
    showFileError(filename, error) {
        const fileItem = this.selectedFiles.find(f => f.name === filename);
        if (fileItem) {
            fileItem.error = error;
            this.renderFileList();
        }
    }
    
    removeFile(index) {
        this.selectedFiles.splice(index, 1);
        this.renderFileList();
        this.onFilesSelected(this.selectedFiles);
    }
    
    clearFiles() {
        this.selectedFiles = [];
        this.renderFileList();
        this.onFilesSelected([]);
    }
    
    triggerImport() {
        if (this.selectedFiles.length === 0) return;
        
        const event = new CustomEvent('cardImportStart', {
            detail: { files: this.selectedFiles }
        });
        document.dispatchEvent(event);
    }
    
    getFiles() {
        return this.selectedFiles;
    }
    
    setFiles(files) {
        this.selectedFiles = files;
        this.renderFileList();
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CardImportDropZone;
}
