/**
 * Template Manager Component
 * Gestion des templates d'import pour mapper et réutiliser des configurations
 *
 * @class TemplateManager
 */
class TemplateManager {
    constructor(options = {}) {
        this.cardChecker = options.cardChecker || null;
        this.templates = [];
        this.currentTemplate = null;
        this.onTemplateApply = options.onTemplateApply || null;
    }

    /**
     * Load templates from server
     */
    async loadTemplates() {
        try {
            const response = await fetch('/api/card-checker/cards/import/templates');
            if (response.ok) {
                const data = await response.json();
                this.templates = data.templates || [];
                return this.templates;
            }
        } catch (error) {
            console.error('[TemplateManager] Error loading templates:', error);
        }
        return [];
    }

    /**
     * Show template manager modal
     */
    async showModal() {
        await this.loadTemplates();

        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-template-manager-modal';
        modal.innerHTML = `
            <div class="modal-content cc-modal-large">
                <div class="modal-header">
                    <h3>📋 Gestionnaire de Templates</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body cc-template-manager-body">
                    <!-- Template List -->
                    <div class="cc-template-list-panel">
                        <div class="cc-panel-header">
                            <h4>Templates enregistrés</h4>
                            <button class="btn btn-sm btn-cc-primary" id="cc-new-template-btn">
                                + Nouveau template
                            </button>
                        </div>
                        <div class="cc-template-list" id="cc-template-list">
                            ${this._renderTemplateList()}
                        </div>
                    </div>

                    <!-- Template Details/Editor -->
                    <div class="cc-template-editor-panel" id="cc-template-editor">
                        <div class="cc-editor-placeholder">
                            <p>Sélectionnez un template ou créez-en un nouveau</p>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Fermer</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this._setupTemplateManagerEvents(modal);
    }

    /**
     * Render template list
     * @private
     */
    _renderTemplateList() {
        if (this.templates.length === 0) {
            return '<p class="cc-empty-state">Aucun template enregistré</p>';
        }

        return this.templates.map((template, index) => `
            <div class="cc-template-item ${this.currentTemplate?.name === template.name ? 'cc-active' : ''}"
                 data-template-index="${index}">
                <div class="cc-template-icon">📋</div>
                <div class="cc-template-info">
                    <div class="cc-template-name">${this._escapeHtml(template.name)}</div>
                    <div class="cc-template-meta">
                        <span class="cc-template-format">${this._escapeHtml(template.format || 'auto')}</span>
                        <span class="cc-template-separator">${template.separator ? `"${this._escapeHtml(template.separator)}"` : ''}</span>
                    </div>
                </div>
                <div class="cc-template-actions">
                    <button class="btn btn-sm btn-cc-secondary cc-apply-template-btn" data-template-index="${index}" title="Appliquer">
                        ✓
                    </button>
                    <button class="btn btn-sm btn-cc-secondary cc-edit-template-btn" data-template-index="${index}" title="Modifier">
                        ✏️
                    </button>
                    <button class="btn btn-sm btn-cc-danger cc-delete-template-btn" data-template-index="${index}" title="Supprimer">
                        🗑️
                    </button>
                </div>
            </div>
        `).join('');
    }

    /**
     * Setup template manager event listeners
     * @private
     */
    _setupTemplateManagerEvents(modal) {
        // New template button
        modal.querySelector('#cc-new-template-btn').addEventListener('click', () => {
            this._showTemplateForm(modal);
        });

        // Template item clicks
        modal.querySelector('#cc-template-list').addEventListener('click', (e) => {
            const templateItem = e.target.closest('.cc-template-item');
            if (!templateItem) return;

            const index = parseInt(templateItem.dataset.templateIndex);
            const template = this.templates[index];

            // Handle action buttons
            if (e.target.classList.contains('cc-apply-template-btn')) {
                this._applyTemplate(template, modal);
            } else if (e.target.classList.contains('cc-edit-template-btn')) {
                this._showTemplateForm(modal, template, index);
            } else if (e.target.classList.contains('cc-delete-template-btn')) {
                this._deleteTemplate(index, modal);
            } else {
                // Show template details
                this._showTemplateDetails(template, modal);
            }
        });
    }

    /**
     * Show template form for creating/editing
     * @private
     */
    _showTemplateForm(parentModal, existingTemplate = null, editIndex = null) {
        const formModal = document.createElement('div');
        formModal.className = 'modal-overlay cc-template-form-modal';
        formModal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h3>${existingTemplate ? 'Modifier' : 'Nouveau'} template</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Nom du template</label>
                        <input type="text" id="cc-template-name" value="${existingTemplate ? this._escapeHtml(existingTemplate.name) : ''}" required>
                    </div>
                    <div class="form-group">
                        <label>Description</label>
                        <textarea id="cc-template-desc" rows="2">${existingTemplate ? this._escapeHtml(existingTemplate.description || '') : ''}</textarea>
                    </div>
                    <div class="form-group">
                        <label>Format attendu</label>
                        <select id="cc-template-format" class="cc-select">
                            <option value="auto" ${existingTemplate?.format === 'auto' || !existingTemplate ? 'selected' : ''}>Auto-détection</option>
                            <option value="emoji_kv" ${existingTemplate?.format === 'emoji_kv' ? 'selected' : ''}>Emoji KV</option>
                            <option value="csv" ${existingTemplate?.format === 'csv' ? 'selected' : ''}>CSV</option>
                            <option value="json" ${existingTemplate?.format === 'json' ? 'selected' : ''}>JSON</option>
                            <option value="xlsx" ${existingTemplate?.format === 'xlsx' ? 'selected' : ''}>Excel</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Séparateur (pour CSV)</label>
                        <select id="cc-template-separator" class="cc-select">
                            <option value="auto" ${(!existingTemplate?.separator || existingTemplate.separator === 'auto') ? 'selected' : ''}>Auto</option>
                            <option value="|" ${existingTemplate?.separator === '|' ? 'selected' : ''}>Pipe (|)</option>
                            <option value="," ${existingTemplate?.separator === ',' ? 'selected' : ''}>Virgule (,)</option>
                            <option value=";" ${existingTemplate?.separator === ';' ? 'selected' : ''}>Point-virgule (;)</option>
                            <option value="	" ${existingTemplate?.separator === '\t' ? 'selected' : ''}>Tabulation</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>En-tête présent</label>
                        <label class="cc-switch">
                            <input type="checkbox" id="cc-template-header" ${existingTemplate?.has_header ? 'checked' : ''}>
                            <span class="cc-slider"></span>
                        </label>
                    </div>

                    <div class="cc-mapping-section">
                        <div class="cc-section-header">
                            <h4>Mapping des champs</h4>
                            <button class="btn btn-sm btn-cc-secondary" id="cc-auto-map-btn">🔍 Auto-détecter</button>
                        </div>
                        <div class="cc-mapping-fields" id="cc-mapping-fields">
                            ${this._renderMappingFields(existingTemplate?.mapping)}
                        </div>
                    </div>

                    <div class="form-group">
                        <label>Options d'import</label>
                        <div class="cc-template-options">
                            <label class="cc-option-checkbox">
                                <input type="checkbox" id="cc-template-dryrun" ${existingTemplate?.dry_run ? 'checked' : ''}>
                                <span>Mode simulation par défaut</span>
                            </label>
                            <label class="cc-option-checkbox">
                                <input type="checkbox" id="cc-template-skipdupes" ${existingTemplate?.skip_duplicates ? 'checked' : ''}>
                                <span>Ignorer les doublons</span>
                            </label>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-cc-primary" id="cc-save-template-btn">Enregistrer</button>
                </div>
            </div>
        `;

        document.body.appendChild(formModal);

        // Auto-map button
        formModal.querySelector('#cc-auto-map-btn').addEventListener('click', () => {
            this._autoMapFields(formModal);
        });

        // Save template button
        formModal.querySelector('#cc-save-template-btn').addEventListener('click', async () => {
            await this._saveTemplate(formModal, parentModal, editIndex);
        });
    }

    /**
     * Render mapping fields in form
     * @private
     */
    _renderMappingFields(mapping = {}) {
        const fields = [
            { key: 'number', label: 'Numéro', required: true },
            { key: 'month', label: 'Mois', required: true },
            { key: 'year', label: 'Année', required: true },
            { key: 'cvv', label: 'CVV', required: true },
            { key: 'holder', label: 'Titulaire', required: false },
            { key: 'address', label: 'Adresse', required: false },
            { key: 'city', label: 'Ville', required: false },
            { key: 'zip', label: 'Code postal', required: false },
            { key: 'country', label: 'Pays', required: false },
            { key: 'phone', label: 'Téléphone', required: false },
            { key: 'email', label: 'Email', required: false }
        ];

        return fields.map(f => `
            <div class="cc-mapping-field ${f.required ? 'cc-required' : ''}">
                <label>${f.label}${f.required ? ' *' : ''}</label>
                <input type="text" class="cc-mapping-input"
                       data-field="${f.key}"
                       value="${mapping[f.key] || ''}"
                       placeholder="${f.key}">
            </div>
        `).join('');
    }

    /**
     * Auto-map fields based on common patterns
     * @private
     */
    _autoMapFields(modal) {
        const patterns = {
            number: ['num', 'number', 'card', 'carte', 'cc', 'pan'],
            month: ['month', 'mois', 'mm', 'exp_m'],
            year: ['year', 'annee', 'année', 'yy', 'exp_y'],
            cvv: ['cvv', 'cvc', 'sec', 'security'],
            holder: ['holder', 'titulaire', 'name', 'nom'],
            address: ['address', 'adresse', 'addr'],
            city: ['city', 'ville'],
            zip: ['zip', 'postal', 'cp', 'code_postal'],
            country: ['country', 'pays'],
            phone: ['phone', 'tel', 'telephone'],
            email: ['email', 'mail']
        };

        // This would normally analyze the file headers
        // For now, we'll just clear and let user input
        modal.querySelectorAll('.cc-mapping-input').forEach(input => {
            input.value = '';
        });
    }

    /**
     * Save template
     * @private
     */
    async _saveTemplate(formModal, parentModal, editIndex) {
        const name = formModal.querySelector('#cc-template-name').value.trim();
        if (!name) {
            alert('Le nom du template est requis');
            return;
        }

        // Build mapping object
        const mapping = {};
        formModal.querySelectorAll('.cc-mapping-input').forEach(input => {
            if (input.value.trim()) {
                mapping[input.dataset.field] = input.value.trim();
            }
        });

        const template = {
            name: name,
            description: formModal.querySelector('#cc-template-desc').value.trim(),
            format: formModal.querySelector('#cc-template-format').value,
            separator: formModal.querySelector('#cc-template-separator').value,
            has_header: formModal.querySelector('#cc-template-header').checked,
            mapping: mapping,
            dry_run: formModal.querySelector('#cc-template-dryrun').checked,
            skip_duplicates: formModal.querySelector('#cc-template-skipdupes').checked
        };

        try {
            const url = editIndex !== null
                ? `/api/card-checker/cards/import/templates/${encodeURIComponent(this.templates[editIndex].name)}`
                : '/api/card-checker/cards/import/templates';

            const response = await fetch(url, {
                method: editIndex !== null ? 'PUT' : 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(template)
            });

            if (response.ok) {
                // Reload templates
                await this.loadTemplates();
                parentModal.querySelector('#cc-template-list').innerHTML = this._renderTemplateList();
                formModal.remove();
                if (this.cardChecker) {
                    this.cardChecker.showSuccess(editIndex !== null ? 'Template mis à jour' : 'Template créé');
                }
            } else {
                const data = await response.json();
                alert('Erreur: ' + (data.error || 'Impossible de sauvegarder le template'));
            }
        } catch (error) {
            console.error('Error saving template:', error);
            alert('Erreur lors de la sauvegarde du template');
        }
    }

    /**
     * Apply template to import
     * @private
     */
    _applyTemplate(template, modal) {
        if (this.onTemplateApply) {
            this.onTemplateApply(template);
        }
        modal.remove();

        if (this.cardChecker) {
            this.cardChecker.showInfo(`Template "${template.name}" appliqué`);
        }
    }

    /**
     * Delete template
     * @private
     */
    async _deleteTemplate(index, modal) {
        const template = this.templates[index];
        if (!confirm(`Supprimer le template "${template.name}" ?`)) {
            return;
        }

        try {
            const response = await fetch(`/api/card-checker/cards/import/templates/${encodeURIComponent(template.name)}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                this.templates.splice(index, 1);
                modal.querySelector('#cc-template-list').innerHTML = this._renderTemplateList();

                if (this.cardChecker) {
                    this.cardChecker.showSuccess('Template supprimé');
                }
            } else {
                alert('Erreur lors de la suppression du template');
            }
        } catch (error) {
            console.error('Error deleting template:', error);
            alert('Erreur lors de la suppression du template');
        }
    }

    /**
     * Show template details
     * @private
     */
    _showTemplateDetails(template, modal) {
        const editor = modal.querySelector('#cc-template-editor');
        editor.innerHTML = `
            <div class="cc-template-details">
                <h4>${this._escapeHtml(template.name)}</h4>
                ${template.description ? `<p class="cc-template-desc">${this._escapeHtml(template.description)}</p>` : ''}

                <div class="cc-template-meta-grid">
                    <div class="cc-meta-item">
                        <span class="cc-meta-label">Format:</span>
                        <span class="cc-meta-value">${this._escapeHtml(template.format || 'auto')}</span>
                    </div>
                    <div class="cc-meta-item">
                        <span class="cc-meta-label">Séparateur:</span>
                        <span class="cc-meta-value">${template.separator ? `"${this._escapeHtml(template.separator)}"` : 'Auto'}</span>
                    </div>
                    <div class="cc-meta-item">
                        <span class="cc-meta-label">En-tête:</span>
                        <span class="cc-meta-value">${template.has_header ? 'Oui' : 'Non'}</span>
                    </div>
                </div>

                ${Object.keys(template.mapping || {}).length > 0 ? `
                <div class="cc-template-mapping">
                    <h5>Mapping des champs</h5>
                    <div class="cc-mapping-list">
                        ${Object.entries(template.mapping).map(([field, column]) => `
                            <div class="cc-mapping-entry">
                                <span class="cc-mapping-field">${field}</span>
                                <span class="cc-mapping-arrow">←</span>
                                <span class="cc-mapping-column">${this._escapeHtml(column)}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
                ` : ''}

                <div class="cc-template-actions-footer">
                    <button class="btn btn-cc-primary cc-apply-template-from-details" data-template-name="${template.name}">
                        ✓ Appliquer ce template
                    </button>
                </div>
            </div>
        `;

        editor.querySelector('.cc-apply-template-from-details').addEventListener('click', () => {
            this._applyTemplate(template, modal);
        });
    }

    /**
     * Get template by name
     */
    getTemplate(name) {
        return this.templates.find(t => t.name === name);
    }

    /**
     * Escape HTML
     * @private
     */
    _escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Export for global use
if (typeof window !== 'undefined') {
    window.TemplateManager = TemplateManager;
}
