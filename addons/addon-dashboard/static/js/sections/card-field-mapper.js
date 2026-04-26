/**
 * Field Mapper Component
 * Drag & drop mapping de colonnes source vers champs destination
 *
 * @class FieldMapper
 */
class FieldMapper {
    constructor(options = {}) {
        this.sourceColumns = options.sourceColumns || [];
        this.targetFields = options.targetFields || this._getDefaultTargetFields();
        this.mapping = options.mapping || {};
        this.onMappingChange = options.onMappingChange || null;

        // Available target field definitions
        this.targetFieldDefinitions = {
            number: { label: 'Numéro', required: true, icon: '💳' },
            month: { label: 'Mois', required: true, icon: '📅' },
            year: { label: 'Année', required: true, icon: '📅' },
            cvv: { label: 'CVV', required: true, icon: '🔒' },
            holder: { label: 'Titulaire', required: false, icon: '👤' },
            address: { label: 'Adresse', required: false, icon: '🏠' },
            city: { label: 'Ville', required: false, icon: '🏙️' },
            zip: { label: 'Code postal', required: false, icon: '📮' },
            country: { label: 'Pays', required: false, icon: '🌍' },
            phone: { label: 'Téléphone', required: false, icon: '📞' },
            email: { label: 'Email', required: false, icon: '📧' }
        };
    }

    /**
     * Get default target fields
     * @private
     */
    _getDefaultTargetFields() {
        return ['number', 'month', 'year', 'cvv', 'holder', 'address', 'city', 'zip', 'country', 'phone', 'email'];
    }

    /**
     * Show field mapper modal
     */
    showModal() {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-field-mapper-modal';
        modal.innerHTML = `
            <div class="modal-content cc-modal-large">
                <div class="modal-header">
                    <h3>🔗 Mapping des champs</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body cc-field-mapper-body">
                    <div class="cc-mapper-info">
                        <p>Faites glisser les colonnes source vers les champs de destination correspondants.</p>
                    </div>

                    <div class="cc-mapper-container">
                        <!-- Source Columns (Draggable) -->
                        <div class="cc-mapper-panel cc-source-panel">
                            <h4>📄 Colonnes du fichier</h4>
                            <div class="cc-column-list" id="cc-source-columns">
                                ${this.sourceColumns.map(col => `
                                    <div class="cc-column-item" draggable="true" data-column="${this._escapeHtml(col)}">
                                        <span class="cc-column-icon">📋</span>
                                        <span class="cc-column-name">${this._escapeHtml(col)}</span>
                                    </div>
                                `).join('')}
                            </div>
                        </div>

                        <!-- Target Fields (Drop Zones) -->
                        <div class="cc-mapper-panel cc-target-panel">
                            <h4>💳 Champs de la carte</h4>
                            <div class="cc-field-list" id="cc-target-fields">
                                ${this.targetFields.map(field => `
                                    <div class="cc-field-item ${this.targetFieldDefinitions[field]?.required ? 'cc-required' : ''}"
                                         data-field="${field}">
                                        <div class="cc-field-label">
                                            <span class="cc-field-icon">${this.targetFieldDefinitions[field]?.icon || '📌'}</span>
                                            <span>${this.targetFieldDefinitions[field]?.label || field}</span>
                                            ${this.targetFieldDefinitions[field]?.required ? '<span class="cc-required-badge">*</span>' : ''}
                                        </div>
                                        <div class="cc-field-dropzone" data-field="${field}">
                                            ${this.mapping[field] ? `
                                                <div class="cc-mapped-column">
                                                    <span>${this._escapeHtml(this.mapping[field])}</span>
                                                    <button class="btn-unmap" data-field="${field}">&times;</button>
                                                </div>
                                            ` : '<span class="cc-drop-hint">Glisser une colonne ici</span>'}
                                        </div>
                                    </div>
                                `).join('')}
                            </div>
                        </div>
                    </div>

                    <!-- Mapping Summary -->
                    <div class="cc-mapping-summary">
                        <h4>Résumé du mapping</h4>
                        <div class="cc-summary-status" id="cc-mapping-status">
                            <span class="cc-status-count">0</span> / ${this.targetFields.filter(f => this.targetFieldDefinitions[f]?.required).length} champs requis mappés
                        </div>
                        <div class="cc-mapping-preview" id="cc-mapping-preview">
                            ${this._renderMappingPreview()}
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" id="cc-auto-detect-btn">🔍 Détection auto</button>
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-cc-primary" id="cc-save-mapping-btn">Enregistrer</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this._setupMapperEvents(modal);
    }

    /**
     * Setup event listeners for mapper
     * @private
     */
    _setupMapperEvents(modal) {
        const sourceColumns = modal.querySelectorAll('#cc-source-columns .cc-column-item');
        const dropzones = modal.querySelectorAll('.cc-field-dropzone');
        let draggedColumn = null;

        // Drag events for source columns
        sourceColumns.forEach(item => {
            item.addEventListener('dragstart', (e) => {
                draggedColumn = e.target.dataset.column;
                e.target.classList.add('dragging');
                e.dataTransfer.effectAllowed = 'move';
            });

            item.addEventListener('dragend', (e) => {
                e.target.classList.remove('dragging');
                draggedColumn = null;
            });
        });

        // Drop events for target fields
        dropzones.forEach(zone => {
            zone.addEventListener('dragover', (e) => {
                e.preventDefault();
                e.dataTransfer.dropEffect = 'move';
                zone.classList.add('drag-over');
            });

            zone.addEventListener('dragleave', () => {
                zone.classList.remove('drag-over');
            });

            zone.addEventListener('drop', (e) => {
                e.preventDefault();
                zone.classList.remove('drag-over');

                if (draggedColumn) {
                    const field = zone.dataset.field;
                    this._mapColumn(field, draggedColumn, modal);
                }
            });
        });

        // Unmap buttons
        modal.querySelectorAll('.btn-unmap').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const field = e.target.dataset.field;
                this._unmapColumn(field, modal);
            });
        });

        // Auto-detect button
        modal.querySelector('#cc-auto-detect-btn').addEventListener('click', () => {
            this._autoDetectMapping(modal);
        });

        // Save button
        modal.querySelector('#cc-save-mapping-btn').addEventListener('click', () => {
            this._saveMapping(modal);
        });
    }

    /**
     * Map a column to a field
     * @private
     */
    _mapColumn(field, column, modal) {
        // Remove column from other mappings if exists
        for (const [f, col] of Object.entries(this.mapping)) {
            if (col === column && f !== field) {
                delete this.mapping[f];
            }
        }

        this.mapping[field] = column;
        this._updateMapperUI(modal);
    }

    /**
     * Unmap a column from a field
     * @private
     */
    _unmapColumn(field, modal) {
        delete this.mapping[field];
        this._updateMapperUI(modal);
    }

    /**
     * Update mapper UI after mapping change
     * @private
     */
    _updateMapperUI(modal) {
        // Update dropzones
        modal.querySelectorAll('.cc-field-dropzone').forEach(zone => {
            const field = zone.dataset.field;
            if (this.mapping[field]) {
                zone.innerHTML = `
                    <div class="cc-mapped-column">
                        <span>${this._escapeHtml(this.mapping[field])}</span>
                        <button class="btn-unmap" data-field="${field}">&times;</button>
                    </div>
                `;
                zone.querySelector('.btn-unmap').addEventListener('click', (e) => {
                    this._unmapColumn(field, modal);
                });
            } else {
                zone.innerHTML = '<span class="cc-drop-hint">Glisser une colonne ici</span>';
            }
        });

        // Update summary
        this._updateMappingStatus(modal);
    }

    /**
     * Update mapping status summary
     * @private
     */
    _updateMappingStatus(modal) {
        const requiredFields = this.targetFields.filter(f => this.targetFieldDefinitions[f]?.required);
        const mappedRequired = requiredFields.filter(f => this.mapping[f]).length;

        const statusEl = modal.querySelector('#cc-mapping-status');
        statusEl.innerHTML = `
            <span class="cc-status-count ${mappedRequired === requiredFields.length ? 'cc-complete' : ''}">${mappedRequired}</span>
            / ${requiredFields.length} champs requis mappés
        `;

        // Update preview
        const previewEl = modal.querySelector('#cc-mapping-preview');
        previewEl.innerHTML = this._renderMappingPreview();
    }

    /**
     * Render mapping preview
     * @private
     */
    _renderMappingPreview() {
        const entries = Object.entries(this.mapping);
        if (entries.length === 0) {
            return '<p class="cc-preview-empty">Aucun mapping défini</p>';
        }

        return `
            <div class="cc-preview-mappings">
                ${entries.map(([field, column]) => `
                    <div class="cc-preview-item">
                        <span class="cc-preview-field">
                            ${this.targetFieldDefinitions[field]?.icon || ''} ${this.targetFieldDefinitions[field]?.label || field}
                        </span>
                        <span class="cc-preview-arrow">←</span>
                        <span class="cc-preview-column">${this._escapeHtml(column)}</span>
                    </div>
                `).join('')}
            </div>
        `;
    }

    /**
     * Auto-detect mapping based on column names
     * @private
     */
    _autoDetectMapping(modal) {
        this.mapping = {};

        // Common field name patterns
        const patterns = {
            number: ['num', 'number', 'carte', 'card', 'cc', 'pan', 'n°', 'no', 'numero'],
            month: ['month', 'mois', 'exp_m', 'mm', 'expiry_month', 'expiration_month'],
            year: ['year', 'annee', 'année', 'exp_y', 'yy', 'yyyy', 'expiry_year', 'expiration_year'],
            cvv: ['cvv', 'cvc', 'sec', 'security', 'code', 'pin'],
            holder: ['holder', 'titulaire', 'name', 'nom', 'owner'],
            address: ['address', 'adresse', 'addr', 'street', 'rue'],
            city: ['city', 'ville', 'locality'],
            zip: ['zip', 'postal', 'code_postal', 'cp', 'postcode'],
            country: ['country', 'pays', 'nation'],
            phone: ['phone', 'tel', 'telephone', 'mobile'],
            email: ['email', 'mail', 'e-mail']
        };

        // Match columns to fields
        for (const column of this.sourceColumns) {
            const normalizedCol = column.toLowerCase().replace(/[^a-z0-9]/g, '');

            for (const [field, keywords] of Object.entries(patterns)) {
                if (!this.mapping[field]) {
                    for (const keyword of keywords) {
                        if (normalizedCol.includes(keyword) || keyword.includes(normalizedCol)) {
                            this.mapping[field] = column;
                            break;
                        }
                    }
                }
            }
        }

        this._updateMapperUI(modal);
    }

    /**
     * Save and close mapper
     * @private
     */
    _saveMapping(modal) {
        // Check required fields
        const requiredFields = this.targetFields.filter(f => this.targetFieldDefinitions[f]?.required);
        const missingRequired = requiredFields.filter(f => !this.mapping[f]);

        if (missingRequired.length > 0) {
            const missingNames = missingRequired.map(f => this.targetFieldDefinitions[f]?.label || f).join(', ');
            if (!confirm(`Les champs suivants ne sont pas mappés: ${missingNames}. Continuer quand même?`)) {
                return;
            }
        }

        // Call callback
        if (this.onMappingChange) {
            this.onMappingChange(this.mapping);
        }

        modal.remove();
    }

    /**
     * Get current mapping
     */
    getMapping() {
        return { ...this.mapping };
    }

    /**
     * Set mapping programmatically
     */
    setMapping(mapping) {
        this.mapping = { ...mapping };
    }

    /**
     * Escape HTML
     * @private
     */
    _escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Export for global use
if (typeof window !== 'undefined') {
    window.FieldMapper = FieldMapper;
}
