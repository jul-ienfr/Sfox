/**
 * Rule Editor Component
 * Gestion des règles de validation avec toggles et création de règles personnalisées
 *
 * @class RuleEditor
 */
class RuleEditor {
    constructor(options = {}) {
        this.cardChecker = options.cardChecker || null;
        this.rules = [];
        this.customRules = [];
        this.onRulesChange = options.onRulesChange || null;

        // Built-in rule definitions
        this.builtinRules = {
            luhn_check: {
                name: 'Vérification Luhn',
                description: 'Valide le numéro de carte avec l\'algorithme de Luhn',
                severity: 'error',
                enabled: true,
                category: 'validation'
            },
            not_expired: {
                name: 'Carte non expirée',
                description: 'Vérifie que la date d\'expiration est dans le futur',
                severity: 'error',
                enabled: true,
                category: 'validation'
            },
            cvv_length: {
                name: 'Longueur CVV',
                description: 'CVV doit être 3 ou 4 chiffres',
                severity: 'error',
                enabled: true,
                category: 'validation'
            },
            no_test_cards: {
                name: 'Exclure cartes de test',
                description: 'Rejecte les numéros de test connus (4111..., 4000...)',
                severity: 'warning',
                enabled: true,
                category: 'security'
            },
            valid_bin_range: {
                name: 'Plage BIN valide',
                description: 'Vérifie que le BIN est dans une plage connue',
                severity: 'warning',
                enabled: false,
                category: 'validation'
            },
            holder_name_present: {
                name: 'Nom du titulaire',
                description: 'Le nom du titulaire doit être présent',
                severity: 'warning',
                enabled: false,
                category: 'completeness'
            },
            address_complete: {
                name: 'Adresse complète',
                description: 'Adresse, ville et code postal requis',
                severity: 'info',
                enabled: false,
                category: 'completeness'
            },
            phone_format: {
                name: 'Format téléphone',
                description: 'Le numéro de téléphone doit avoir un format valide',
                severity: 'info',
                enabled: false,
                category: 'format'
            },
            email_format: {
                name: 'Format email',
                description: 'L\'email doit avoir un format valide',
                severity: 'info',
                enabled: false,
                category: 'format'
            }
        };
    }

    /**
     * Show rule editor modal
     */
    showModal() {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-rule-editor-modal';
        modal.innerHTML = `
            <div class="modal-content cc-modal-large">
                <div class="modal-header">
                    <h3>⚙️ Règles de validation</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body cc-rule-editor-body">
                    <!-- Tabs -->
                    <div class="cc-rule-tabs">
                        <button class="cc-rule-tab cc-active" data-tab="builtin">Règles intégrées</button>
                        <button class="cc-rule-tab" data-tab="custom">Règles personnalisées</button>
                        <button class="cc-rule-tab" data-tab="test">Tester</button>
                    </div>

                    <!-- Builtin Rules Tab -->
                    <div class="cc-rule-tab-content cc-active" id="cc-tab-builtin">
                        <div class="cc-rules-filter">
                            <select id="cc-rules-category-filter" class="cc-select">
                                <option value="all">Toutes les catégories</option>
                                <option value="validation">Validation</option>
                                <option value="security">Sécurité</option>
                                <option value="completeness">Complétude</option>
                                <option value="format">Format</option>
                            </select>
                            <button class="btn btn-sm btn-cc-secondary" id="cc-enable-all-btn">Tout activer</button>
                            <button class="btn btn-sm btn-cc-secondary" id="cc-disable-all-btn">Tout désactiver</button>
                        </div>
                        <div class="cc-rules-list" id="cc-builtin-rules-list">
                            ${this._renderBuiltinRules()}
                        </div>
                    </div>

                    <!-- Custom Rules Tab -->
                    <div class="cc-rule-tab-content" id="cc-tab-custom">
                        <div class="cc-custom-rules-header">
                            <h4>Vos règles personnalisées</h4>
                            <button class="btn btn-sm btn-cc-primary" id="cc-add-custom-rule-btn">
                                + Nouvelle règle
                            </button>
                        </div>
                        <div class="cc-custom-rules-list" id="cc-custom-rules-list">
                            ${this._renderCustomRules()}
                        </div>
                    </div>

                    <!-- Test Tab -->
                    <div class="cc-rule-tab-content" id="cc-tab-test">
                        <div class="cc-rule-test-panel">
                            <h4>Tester les règles sur un échantillon</h4>
                            <div class="cc-test-input">
                                <label>Numéro de carte</label>
                                <input type="text" id="cc-test-card-number" placeholder="4111111111111111" maxlength="19">
                            </div>
                            <div class="cc-test-input-row">
                                <div class="cc-test-input">
                                    <label>Mois</label>
                                    <input type="text" id="cc-test-month" placeholder="12" maxlength="2">
                                </div>
                                <div class="cc-test-input">
                                    <label>Année</label>
                                    <input type="text" id="cc-test-year" placeholder="25" maxlength="2">
                                </div>
                                <div class="cc-test-input">
                                    <label>CVV</label>
                                    <input type="text" id="cc-test-cvv" placeholder="123" maxlength="4">
                                </div>
                            </div>
                            <div class="cc-test-input">
                                <label>Titulaire</label>
                                <input type="text" id="cc-test-holder" placeholder="Jean Dupont">
                            </div>
                            <button class="btn btn-cc-primary" id="cc-test-rules-btn">
                                🧪 Tester
                            </button>
                            <div class="cc-test-results" id="cc-test-results" style="display: none;">
                                <h5>Résultats</h5>
                                <div class="cc-test-results-content" id="cc-test-results-content"></div>
                            </div>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-cc-primary" id="cc-save-rules-btn">Enregistrer</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this._setupRuleEditorEvents(modal);
    }

    /**
     * Render built-in rules list
     * @private
     */
    _renderBuiltinRules(category = 'all') {
        return Object.entries(this.builtinRules)
            .filter(([id, rule]) => category === 'all' || rule.category === category)
            .map(([id, rule]) => `
                <div class="cc-rule-item ${rule.enabled ? 'cc-enabled' : 'cc-disabled'}" data-rule-id="${id}">
                    <div class="cc-rule-toggle">
                        <label class="cc-switch">
                            <input type="checkbox" ${rule.enabled ? 'checked' : ''} data-rule-id="${id}">
                            <span class="cc-slider"></span>
                        </label>
                    </div>
                    <div class="cc-rule-info">
                        <div class="cc-rule-name">${this._escapeHtml(rule.name)}</div>
                        <div class="cc-rule-desc">${this._escapeHtml(rule.description)}</div>
                    </div>
                    <div class="cc-rule-meta">
                        <span class="cc-rule-category cc-badge cc-badge-${rule.category}">${this._getCategoryLabel(rule.category)}</span>
                        <span class="cc-rule-severity cc-severity-${rule.severity}">${this._getSeverityIcon(rule.severity)}</span>
                    </div>
                </div>
            `).join('');
    }

    /**
     * Render custom rules list
     * @private
     */
    _renderCustomRules() {
        if (this.customRules.length === 0) {
            return '<p class="cc-empty-state">Aucune règle personnalisée. Créez-en une pour commencer.</p>';
        }

        return this.customRules.map((rule, index) => `
            <div class="cc-rule-item cc-custom-rule ${rule.enabled ? 'cc-enabled' : 'cc-disabled'}" data-rule-index="${index}">
                <div class="cc-rule-toggle">
                    <label class="cc-switch">
                        <input type="checkbox" ${rule.enabled ? 'checked' : ''} data-rule-index="${index}">
                        <span class="cc-slider"></span>
                    </label>
                </div>
                <div class="cc-rule-info">
                    <div class="cc-rule-name">${this._escapeHtml(rule.name)}</div>
                    <div class="cc-rule-desc">${this._escapeHtml(rule.description || '')}</div>
                </div>
                <div class="cc-rule-actions">
                    <button class="btn btn-sm btn-cc-secondary cc-edit-rule-btn" data-rule-index="${index}">✏️</button>
                    <button class="btn btn-sm btn-cc-danger cc-delete-rule-btn" data-rule-index="${index}">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    /**
     * Setup rule editor event listeners
     * @private
     */
    _setupRuleEditorEvents(modal) {
        // Tab switching
        modal.querySelectorAll('.cc-rule-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                modal.querySelectorAll('.cc-rule-tab').forEach(t => t.classList.remove('cc-active'));
                modal.querySelectorAll('.cc-rule-tab-content').forEach(c => c.classList.remove('cc-active'));

                tab.classList.add('cc-active');
                document.getElementById(`cc-tab-${tab.dataset.tab}`).classList.add('cc-active');
            });
        });

        // Category filter
        modal.querySelector('#cc-rules-category-filter').addEventListener('change', (e) => {
            modal.querySelector('#cc-builtin-rules-list').innerHTML = this._renderBuiltinRules(e.target.value);
            this._attachRuleToggleListeners(modal);
        });

        // Enable/Disable all buttons
        modal.querySelector('#cc-enable-all-btn').addEventListener('click', () => {
            Object.keys(this.builtinRules).forEach(id => this.builtinRules[id].enabled = true);
            modal.querySelector('#cc-builtin-rules-list').innerHTML = this._renderBuiltinRules(
                modal.querySelector('#cc-rules-category-filter').value
            );
            this._attachRuleToggleListeners(modal);
        });

        modal.querySelector('#cc-disable-all-btn').addEventListener('click', () => {
            Object.keys(this.builtinRules).forEach(id => this.builtinRules[id].enabled = false);
            modal.querySelector('#cc-builtin-rules-list').innerHTML = this._renderBuiltinRules(
                modal.querySelector('#cc-rules-category-filter').value
            );
            this._attachRuleToggleListeners(modal);
        });

        // Rule toggles
        this._attachRuleToggleListeners(modal);

        // Add custom rule button
        modal.querySelector('#cc-add-custom-rule-btn').addEventListener('click', () => {
            this._showCustomRuleForm(modal);
        });

        // Test rules button
        modal.querySelector('#cc-test-rules-btn').addEventListener('click', () => {
            this._testRules(modal);
        });

        // Save button
        modal.querySelector('#cc-save-rules-btn').addEventListener('click', () => {
            this._saveRules(modal);
        });
    }

    /**
     * Attach listeners to rule toggle switches
     * @private
     */
    _attachRuleToggleListeners(modal) {
        modal.querySelectorAll('#cc-builtin-rules-list .cc-rule-toggle input').forEach(input => {
            input.addEventListener('change', (e) => {
                const ruleId = e.target.dataset.ruleId;
                this.builtinRules[ruleId].enabled = e.target.checked;

                const item = e.target.closest('.cc-rule-item');
                item.classList.toggle('cc-enabled', e.target.checked);
                item.classList.toggle('cc-disabled', !e.target.checked);
            });
        });

        // Custom rule toggles
        modal.querySelectorAll('#cc-custom-rules-list .cc-rule-toggle input').forEach(input => {
            input.addEventListener('change', (e) => {
                const index = parseInt(e.target.dataset.ruleIndex);
                this.customRules[index].enabled = e.target.checked;

                const item = e.target.closest('.cc-rule-item');
                item.classList.toggle('cc-enabled', e.target.checked);
                item.classList.toggle('cc-disabled', !e.target.checked);
            });
        });

        // Custom rule edit/delete buttons
        modal.querySelectorAll('.cc-edit-rule-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const index = parseInt(e.target.dataset.ruleIndex);
                this._showCustomRuleForm(modal, this.customRules[index], index);
            });
        });

        modal.querySelectorAll('.cc-delete-rule-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const index = parseInt(e.target.dataset.ruleIndex);
                if (confirm('Supprimer cette règle personnalisée ?')) {
                    this.customRules.splice(index, 1);
                    modal.querySelector('#cc-custom-rules-list').innerHTML = this._renderCustomRules();
                    this._attachRuleToggleListeners(modal);
                }
            });
        });
    }

    /**
     * Show custom rule form
     * @private
     */
    _showCustomRuleForm(modal, existingRule = null, editIndex = null) {
        const formModal = document.createElement('div');
        formModal.className = 'modal-overlay cc-custom-rule-modal';
        formModal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h3>${existingRule ? 'Modifier' : 'Nouvelle'} règle personnalisée</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Nom de la règle</label>
                        <input type="text" id="cc-rule-name" value="${existingRule ? this._escapeHtml(existingRule.name) : ''}" required>
                    </div>
                    <div class="form-group">
                        <label>Description</label>
                        <input type="text" id="cc-rule-desc" value="${existingRule ? this._escapeHtml(existingRule.description || '') : ''}">
                    </div>
                    <div class="form-group">
                        <label>Champ à vérifier</label>
                        <select id="cc-rule-field" class="cc-select">
                            <option value="number">Numéro de carte</option>
                            <option value="month">Mois</option>
                            <option value="year">Année</option>
                            <option value="cvv">CVV</option>
                            <option value="holder">Titulaire</option>
                            <option value="address">Adresse</option>
                            <option value="city">Ville</option>
                            <option value="zip">Code postal</option>
                            <option value="country">Pays</option>
                            <option value="phone">Téléphone</option>
                            <option value="email">Email</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Type de validation</label>
                        <select id="cc-rule-type" class="cc-select">
                            <option value="regex">Expression régulière</option>
                            <option value="length">Longueur</option>
                            <option value="range">Plage de valeurs</option>
                            <option value="contains">Contient</option>
                            <option value="not_contains">Ne contient pas</option>
                        </select>
                    </div>
                    <div class="form-group" id="cc-rule-value-group">
                        <label>Valeur / Pattern</label>
                        <input type="text" id="cc-rule-value" placeholder="Ex: ^[0-9]{16}$">
                    </div>
                    <div class="form-group" id="cc-rule-range-group" style="display: none;">
                        <label>Plage (min - max)</label>
                        <div class="cc-range-inputs">
                            <input type="text" id="cc-rule-min" placeholder="Min">
                            <input type="text" id="cc-rule-max" placeholder="Max">
                        </div>
                    </div>
                    <div class="form-group">
                        <label>Gravité</label>
                        <select id="cc-rule-severity" class="cc-select">
                            <option value="error">Erreur (bloquant)</option>
                            <option value="warning">Avertissement</option>
                            <option value="info">Information</option>
                        </select>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-cc-primary" id="cc-save-custom-rule-btn">Enregistrer</button>
                </div>
            </div>
        `;

        document.body.appendChild(formModal);

        // Set existing values if editing
        if (existingRule) {
            formModal.querySelector('#cc-rule-field').value = existingRule.field || 'number';
            formModal.querySelector('#cc-rule-type').value = existingRule.type || 'regex';
            formModal.querySelector('#cc-rule-severity').value = existingRule.severity || 'error';

            if (existingRule.type === 'range') {
                formModal.querySelector('#cc-rule-min').value = existingRule.min || '';
                formModal.querySelector('#cc-rule-max').value = existingRule.max || '';
            } else {
                formModal.querySelector('#cc-rule-value').value = existingRule.value || '';
            }
        }

        // Handle type change
        formModal.querySelector('#cc-rule-type').addEventListener('change', (e) => {
            const isRange = e.target.value === 'range';
            formModal.querySelector('#cc-rule-value-group').style.display = isRange ? 'none' : 'block';
            formModal.querySelector('#cc-rule-range-group').style.display = isRange ? 'block' : 'none';
        });

        // Save custom rule
        formModal.querySelector('#cc-save-custom-rule-btn').addEventListener('click', () => {
            const rule = {
                name: formModal.querySelector('#cc-rule-name').value.trim(),
                description: formModal.querySelector('#cc-rule-desc').value.trim(),
                field: formModal.querySelector('#cc-rule-field').value,
                type: formModal.querySelector('#cc-rule-type').value,
                severity: formModal.querySelector('#cc-rule-severity').value,
                enabled: true,
                isCustom: true
            };

            if (rule.type === 'range') {
                rule.min = formModal.querySelector('#cc-rule-min').value;
                rule.max = formModal.querySelector('#cc-rule-max').value;
            } else {
                rule.value = formModal.querySelector('#cc-rule-value').value;
            }

            if (!rule.name) {
                alert('Le nom de la règle est requis');
                return;
            }

            if (editIndex !== null) {
                this.customRules[editIndex] = rule;
            } else {
                this.customRules.push(rule);
            }

            formModal.remove();
            modal.querySelector('#cc-custom-rules-list').innerHTML = this._renderCustomRules();
            this._attachRuleToggleListeners(modal);
        });
    }

    /**
     * Test rules on sample data
     * @private
     */
    async _testRules(modal) {
        const testData = {
            number: modal.querySelector('#cc-test-card-number').value,
            month: modal.querySelector('#cc-test-month').value,
            year: modal.querySelector('#cc-test-year').value,
            cvv: modal.querySelector('#cc-test-cvv').value,
            holder: modal.querySelector('#cc-test-holder').value
        };

        try {
            const response = await fetch('/api/card-checker/cards/import/validate/test', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    card: testData,
                    rules: this._getActiveRules()
                })
            });

            const data = await response.json();
            const resultsContainer = modal.querySelector('#cc-test-results-content');

            if (data.results && data.results.length > 0) {
                resultsContainer.innerHTML = data.results.map(r => `
                    <div class="cc-test-result cc-test-${r.valid ? 'pass' : 'fail'}">
                        <span class="cc-test-icon">${r.valid ? '✅' : '❌'}</span>
                        <span class="cc-test-rule">${this._escapeHtml(r.rule)}</span>
                        ${!r.valid ? `<span class="cc-test-message">${this._escapeHtml(r.message)}</span>` : ''}
                    </div>
                `).join('');
            } else {
                resultsContainer.innerHTML = '<p>Aucun résultat</p>';
            }

            modal.querySelector('#cc-test-results').style.display = 'block';

        } catch (error) {
            console.error('Error testing rules:', error);
            alert('Erreur lors du test des règles');
        }
    }

    /**
     * Get active rules for validation
     * @private
     */
    _getActiveRules() {
        const rules = {};

        // Add enabled built-in rules
        Object.entries(this.builtinRules).forEach(([id, rule]) => {
            if (rule.enabled) {
                rules[id] = rule;
            }
        });

        // Add enabled custom rules
        this.customRules.forEach((rule, index) => {
            if (rule.enabled) {
                rules[`custom_${index}`] = rule;
            }
        });

        return rules;
    }

    /**
     * Save rules and close modal
     * @private
     */
    async _saveRules(modal) {
        const rulesToSave = this._getActiveRules();

        try {
            const response = await fetch('/api/card-checker/cards/import/validate/rules', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ rules: rulesToSave })
            });

            if (response.ok) {
                if (this.onRulesChange) {
                    this.onRulesChange(rulesToSave);
                }
                modal.remove();
                if (this.cardChecker) {
                    this.cardChecker.showSuccess('Règles enregistrées');
                }
            } else {
                alert('Erreur lors de l\'enregistrement des règles');
            }
        } catch (error) {
            console.error('Error saving rules:', error);
            alert('Erreur lors de l\'enregistrement des règles');
        }
    }

    /**
     * Get category label
     * @private
     */
    _getCategoryLabel(category) {
        const labels = {
            validation: 'Validation',
            security: 'Sécurité',
            completeness: 'Complétude',
            format: 'Format'
        };
        return labels[category] || category;
    }

    /**
     * Get severity icon
     * @private
     */
    _getSeverityIcon(severity) {
        const icons = {
            error: '🚫',
            warning: '⚠️',
            info: 'ℹ️'
        };
        return icons[severity] || 'ℹ️';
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
    window.RuleEditor = RuleEditor;
}
