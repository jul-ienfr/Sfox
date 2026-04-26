/**
 * Batch Importer Component
 * Gestion de l'import multi-fichiers avec options batch
 *
 * @class BatchImporter
 */
class BatchImporter {
    constructor(cardCheckerSection) {
        this.cardChecker = cardCheckerSection;
        this.files = [];
        this.results = [];
        this.options = {
            dryRun: false,
            skipDuplicates: true,
            stopOnError: false,
            parallelWorkers: 3
        };
        this.isProcessing = false;
    }

    /**
     * Show batch import modal with file selection
     */
    showBatchImportModal() {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-batch-import-modal';
        modal.innerHTML = `
            <div class="modal-content cc-modal-large">
                <div class="modal-header">
                    <h3>📦 Import Batch - Multi-fichiers</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body cc-batch-import-body">
                    <div class="cc-batch-drop-zone" id="cc-batch-drop-zone">
                        <div class="cc-drop-icon">📁</div>
                        <p class="cc-drop-text">Glissez-déposez vos fichiers ici</p>
                        <p class="cc-drop-hint">ou</p>
                        <button class="btn btn-cc-secondary" id="cc-batch-select-files">
                            Sélectionner des fichiers
                        </button>
                        <input type="file" id="cc-batch-file-input" multiple accept=".txt,.csv,.json,.xlsx,.xls,.zip,.gz,.bz2" hidden>
                    </div>

                    <div class="cc-batch-file-list" id="cc-batch-file-list" style="display: none;">
                        <div class="cc-file-list-header">
                            <h4>Fichiers sélectionnés (${this.files.length})</h4>
                            <button class="btn btn-sm btn-cc-danger" id="cc-batch-clear-files">
                                Tout effacer
                            </button>
                        </div>
                        <div class="cc-file-list-items" id="cc-batch-file-items">
                            <!-- Files will be rendered here -->
                        </div>
                    </div>

                    <div class="cc-batch-options">
                        <h4>Options d'import</h4>
                        <div class="cc-option-group">
                            <label class="cc-option-checkbox">
                                <input type="checkbox" id="cc-batch-dry-run" ${this.options.dryRun ? 'checked' : ''}>
                                <span>Mode simulation (dry-run)</span>
                            </label>
                            <small>Prévisualise l'import sans ajouter les cartes</small>
                        </div>
                        <div class="cc-option-group">
                            <label class="cc-option-checkbox">
                                <input type="checkbox" id="cc-batch-skip-dupes" ${this.options.skipDuplicates ? 'checked' : ''}>
                                <span>Ignorer les doublons</span>
                            </label>
                        </div>
                        <div class="cc-option-group">
                            <label class="cc-option-checkbox">
                                <input type="checkbox" id="cc-batch-stop-error" ${this.options.stopOnError ? 'checked' : ''}>
                                <span>Arrêter en cas d'erreur</span>
                            </label>
                        </div>
                        <div class="cc-option-group">
                            <label for="cc-batch-workers">Workers parallèles:</label>
                            <select id="cc-batch-workers" class="cc-select">
                                <option value="1" ${this.options.parallelWorkers === 1 ? 'selected' : ''}>1</option>
                                <option value="2" ${this.options.parallelWorkers === 2 ? 'selected' : ''}>2</option>
                                <option value="3" ${this.options.parallelWorkers === 3 ? 'selected' : ''}>3</option>
                                <option value="4" ${this.options.parallelWorkers === 4 ? 'selected' : ''}>4</option>
                                <option value="5" ${this.options.parallelWorkers === 5 ? 'selected' : ''}>5</option>
                            </select>
                        </div>
                    </div>

                    <div class="cc-batch-summary" id="cc-batch-summary" style="display: none;">
                        <h4>Résumé du batch</h4>
                        <div class="cc-summary-stats">
                            <div class="cc-stat-item">
                                <span class="cc-stat-label">Fichiers:</span>
                                <span class="cc-stat-value" id="cc-summary-files">0</span>
                            </div>
                            <div class="cc-stat-item">
                                <span class="cc-stat-label">Taille totale:</span>
                                <span class="cc-stat-value" id="cc-summary-size">0 MB</span>
                            </div>
                            <div class="cc-stat-item">
                                <span class="cc-stat-label">Formats détectés:</span>
                                <span class="cc-stat-value" id="cc-summary-formats">-</span>
                            </div>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-cc-primary" id="cc-batch-start-btn" disabled>
                        🚀 Lancer l'import batch
                    </button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this._setupBatchModalEvents(modal);
    }

    /**
     * Setup event listeners for batch import modal
     * @private
     */
    _setupBatchModalEvents(modal) {
        const dropZone = modal.querySelector('#cc-batch-drop-zone');
        const fileInput = modal.querySelector('#cc-batch-file-input');
        const selectBtn = modal.querySelector('#cc-batch-select-files');
        const clearBtn = modal.querySelector('#cc-batch-clear-files');
        const startBtn = modal.querySelector('#cc-batch-start-btn');

        // File selection button
        selectBtn.addEventListener('click', () => fileInput.click());

        // File input change
        fileInput.addEventListener('change', (e) => {
            this._addFiles(Array.from(e.target.files));
            this._renderFileList(modal);
            this._updateBatchSummary(modal);
            startBtn.disabled = this.files.length === 0;
        });

        // Drag and drop
        dropZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropZone.classList.add('drag-over');
        });

        dropZone.addEventListener('dragleave', () => {
            dropZone.classList.remove('drag-over');
        });

        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.classList.remove('drag-over');
            this._addFiles(Array.from(e.dataTransfer.files));
            this._renderFileList(modal);
            this._updateBatchSummary(modal);
            startBtn.disabled = this.files.length === 0;
        });

        // Clear files
        clearBtn.addEventListener('click', () => {
            this.files = [];
            this._renderFileList(modal);
            this._updateBatchSummary(modal);
            startBtn.disabled = true;
        });

        // Options change
        modal.querySelector('#cc-batch-dry-run').addEventListener('change', (e) => {
            this.options.dryRun = e.target.checked;
        });

        modal.querySelector('#cc-batch-skip-dupes').addEventListener('change', (e) => {
            this.options.skipDuplicates = e.target.checked;
        });

        modal.querySelector('#cc-batch-stop-error').addEventListener('change', (e) => {
            this.options.stopOnError = e.target.checked;
        });

        modal.querySelector('#cc-batch-workers').addEventListener('change', (e) => {
            this.options.parallelWorkers = parseInt(e.target.value);
        });

        // Start batch import
        startBtn.addEventListener('click', async () => {
            modal.remove();
            await this._executeBatchImport();
        });
    }

    /**
     * Add files to batch list (avoid duplicates)
     * @private
     */
    _addFiles(newFiles) {
        const existingNames = new Set(this.files.map(f => f.name));
        for (const file of newFiles) {
            if (!existingNames.has(file.name)) {
                this.files.push(file);
            }
        }
    }

    /**
     * Render file list in modal
     * @private
     */
    _renderFileList(modal) {
        const fileListContainer = modal.querySelector('#cc-batch-file-list');
        const fileItemsContainer = modal.querySelector('#cc-batch-file-items');

        if (this.files.length === 0) {
            fileListContainer.style.display = 'none';
            return;
        }

        fileListContainer.style.display = 'block';
        fileItemsContainer.innerHTML = this.files.map((file, index) => `
            <div class="cc-file-item" data-index="${index}">
                <div class="cc-file-icon">${this._getFileIcon(file.name)}</div>
                <div class="cc-file-info">
                    <div class="cc-file-name">${this.cardChecker.escapeHtml(file.name)}</div>
                    <div class="cc-file-meta">${this._formatFileSize(file.size)}</div>
                </div>
                <button class="btn btn-sm btn-cc-danger cc-file-remove" data-index="${index}">
                    &times;
                </button>
            </div>
        `).join('');

        // Add remove handlers
        fileItemsContainer.querySelectorAll('.cc-file-remove').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const index = parseInt(e.target.dataset.index);
                this.files.splice(index, 1);
                this._renderFileList(modal);
                this._updateBatchSummary(modal);
                modal.querySelector('#cc-batch-start-btn').disabled = this.files.length === 0;
            });
        });
    }

    /**
     * Update batch summary
     * @private
     */
    _updateBatchSummary(modal) {
        const summaryContainer = modal.querySelector('#cc-batch-summary');

        if (this.files.length === 0) {
            summaryContainer.style.display = 'none';
            return;
        }

        summaryContainer.style.display = 'block';

        const totalSize = this.files.reduce((sum, f) => sum + f.size, 0);
        const formats = new Set(this.files.map(f => this._getFileExtension(f.name)));

        modal.querySelector('#cc-summary-files').textContent = this.files.length;
        modal.querySelector('#cc-summary-size').textContent = this._formatFileSize(totalSize);
        modal.querySelector('#cc-summary-formats').textContent = Array.from(formats).join(', ');
    }

    /**
     * Execute batch import with progress tracking
     * @private
     */
    async _executeBatchImport() {
        if (this.isProcessing || this.files.length === 0) return;

        this.isProcessing = true;
        this.results = [];

        const batchId = 'batch_' + Date.now();

        // Show batch progress modal
        this._showBatchProgressModal(batchId);

        let imported = 0;
        let skipped = 0;
        let errors = 0;

        try {
            // Process files sequentially (or in parallel based on options)
            for (let i = 0; i < this.files.length; i++) {
                const file = this.files[i];
                this._updateBatchProgress(batchId, i, file.name, 'processing');

                try {
                    const result = await this.cardChecker.importFile(file, {
                        dry_run: this.options.dryRun,
                        skip_duplicates: this.options.skipDuplicates
                    });

                    this.results.push({
                        file: file.name,
                        success: true,
                        result: result
                    });

                    imported += result.imported || 0;
                    skipped += result.skipped || 0;

                    this._updateBatchProgress(batchId, i, file.name, 'completed', result);

                } catch (error) {
                    errors++;
                    this.results.push({
                        file: file.name,
                        success: false,
                        error: error.message
                    });

                    this._updateBatchProgress(batchId, i, file.name, 'error', error);

                    if (this.options.stopOnError) {
                        break;
                    }
                }
            }

            // Show results
            this._showBatchResultsModal(imported, skipped, errors);

        } finally {
            this.isProcessing = false;
            this._closeBatchProgressModal(batchId);
        }
    }

    /**
     * Show batch import progress modal
     * @private
     */
    _showBatchProgressModal(batchId) {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-batch-progress-modal';
        modal.id = batchId + '_modal';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h3>⏳ Import Batch en cours</h3>
                </div>
                <div class="modal-body">
                    <div class="cc-batch-progress-list" id="${batchId}_list">
                        ${this.files.map((f, i) => `
                            <div class="cc-batch-progress-item" id="${batchId}_item_${i}">
                                <div class="cc-item-file">
                                    <span class="cc-item-icon">${this._getFileIcon(f.name)}</span>
                                    <span class="cc-item-name">${this.cardChecker.escapeHtml(f.name)}</span>
                                </div>
                                <div class="cc-item-status cc-status-pending">En attente</div>
                            </div>
                        `).join('')}
                    </div>
                    <div class="cc-batch-overall-progress">
                        <span id="${batchId}_counter">0</span> / ${this.files.length} fichiers traités
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    /**
     * Update batch progress for a specific file
     * @private
     */
    _updateBatchProgress(batchId, index, fileName, status, result) {
        const item = document.getElementById(`${batchId}_item_${index}`);
        const counter = document.getElementById(`${batchId}_counter`);

        if (!item) return;

        const statusEl = item.querySelector('.cc-item-status');

        switch (status) {
            case 'processing':
                statusEl.className = 'cc-item-status cc-status-processing';
                statusEl.textContent = '⏳ En cours...';
                break;
            case 'completed':
                statusEl.className = 'cc-item-status cc-status-completed';
                statusEl.textContent = `✅ ${result.imported || 0} importées`;
                break;
            case 'error':
                statusEl.className = 'cc-item-status cc-status-error';
                statusEl.textContent = `❌ Erreur`;
                break;
        }

        if (counter) {
            counter.textContent = index + 1;
        }
    }

    /**
     * Close batch progress modal
     * @private
     */
    _closeBatchProgressModal(batchId) {
        const modal = document.getElementById(batchId + '_modal');
        if (modal) {
            modal.remove();
        }
    }

    /**
     * Show batch results modal
     * @private
     */
    _showBatchResultsModal(imported, skipped, errors) {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-batch-results-modal';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h3>📊 Résultats du Batch</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body">
                    <div class="cc-batch-results-summary">
                        <div class="cc-result-card cc-result-success">
                            <div class="cc-result-count">${imported}</div>
                            <div class="cc-result-label">Cartes importées</div>
                        </div>
                        <div class="cc-result-card cc-result-skipped">
                            <div class="cc-result-count">${skipped}</div>
                            <div class="cc-result-label">Ignorées</div>
                        </div>
                        <div class="cc-result-card cc-result-error">
                            <div class="cc-result-count">${errors}</div>
                            <div class="cc-result-label">Erreurs</div>
                        </div>
                    </div>

                    ${this.results.length > 0 ? `
                    <div class="cc-batch-file-results">
                        <h4>Résultats par fichier</h4>
                        <div class="cc-file-results-list">
                            ${this.results.map(r => `
                                <div class="cc-file-result-item ${r.success ? 'cc-success' : 'cc-error'}">
                                    <span class="cc-result-icon">${r.success ? '✅' : '❌'}</span>
                                    <span class="cc-result-file">${this.cardChecker.escapeHtml(r.file)}</span>
                                    ${r.success
                                        ? `<span class="cc-result-stats">+${r.result.imported || 0} / ⏭️ ${r.result.skipped || 0}</span>`
                                        : `<span class="cc-result-error">${this.cardChecker.escapeHtml(r.error)}</span>`
                                    }
                                </div>
                            `).join('')}
                        </div>
                    </div>
                    ` : ''}
                </div>
                <div class="modal-footer">
                    <button class="btn btn-cc-primary" onclick="this.closest('.modal-overlay').remove()">
                        Fermer
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    /**
     * Get file icon based on extension
     * @private
     */
    _getFileIcon(filename) {
        const ext = this._getFileExtension(filename).toLowerCase();
        const icons = {
            'txt': '📄',
            'csv': '📊',
            'json': '🔧',
            'xlsx': '📗',
            'xls': '📗',
            'zip': '📦',
            'gz': '📦',
            'bz2': '📦'
        };
        return icons[ext] || '📄';
    }

    /**
     * Get file extension
     * @private
     */
    _getFileExtension(filename) {
        return filename.split('.').pop() || '';
    }

    /**
     * Format file size for display
     * @private
     */
    _formatFileSize(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
    }
}

// Export for global use
if (typeof window !== 'undefined') {
    window.BatchImporter = BatchImporter;
}
