/**
 * Themes Section - Gestion des thèmes et personnalisation visuelle
 * Extends SectionBase for common functionality
 */

class ThemesSection extends SectionBase {
    constructor(container) {
        super(container, 'themes', {
            autoRefresh: false
        });
        
        this.themes = [];
        this.customThemes = [];
        this.currentTheme = 'default';
        this.fontSize = 'medium';
        this.accessibilityOptions = {};
        this.customColors = {};
        this.previewMode = false;
        this.saveDebounceTimer = null;
    }

    async onInit() {
        await this.loadData();
    }

    async loadData() {
        await Promise.all([
            this.loadThemes(),
            this.loadPreferences(),
            this.loadFontSizes(),
            this.loadAccessibilityOptions()
        ]);
    }

    async loadThemes() {
        try {
            const data = await this.apiGet('/api/themes');
            this.themes = data.themes || [];
            this.customThemes = data.custom_themes || [];
        } catch (error) {
            console.error('Erreur chargement thèmes:', error);
            this.themes = [
                { id: 'default', name: 'Défaut', colors: { primary: '#6366F1', background: '#1a1a2e', text: '#ffffff' } },
                { id: 'dark', name: 'Sombre', colors: { primary: '#8B5CF6', background: '#0f0f1a', text: '#e5e5e5' } },
                { id: 'light', name: 'Clair', colors: { primary: '#4F46E5', background: '#f8fafc', text: '#1e293b' } },
                { id: 'ocean', name: 'Océan', colors: { primary: '#0EA5E9', background: '#0c1929', text: '#e0f2fe' } },
                { id: 'forest', name: 'Forêt', colors: { primary: '#22C55E', background: '#0f1f14', text: '#d1fae5' } },
                { id: 'sunset', name: 'Coucher de soleil', colors: { primary: '#F97316', background: '#1a1410', text: '#fed7aa' } }
            ];
        }
    }

    async loadPreferences() {
        try {
            const data = await this.apiGet('/api/themes/preferences');
            if (data.success) {
                this.currentTheme = data.preferences?.theme || localStorage.getItem('dashboard-theme') || 'default';
                this.fontSize = data.preferences?.fontSize || localStorage.getItem('dashboard-font-size') || 'medium';
                this.customColors = data.preferences?.customColors || {};
            }
        } catch (error) {
            console.warn('Fallback localStorage pour préférences:', error);
            this.currentTheme = localStorage.getItem('dashboard-theme') || 'default';
            this.fontSize = localStorage.getItem('dashboard-font-size') || 'medium';
        }
    }

    async loadFontSizes() {
        this.fontSizes = [
            { id: 'small', name: 'Petit', size: '13px' },
            { id: 'medium', name: 'Moyen', size: '15px' },
            { id: 'large', name: 'Grand', size: '17px' },
            { id: 'xlarge', name: 'Très grand', size: '19px' }
        ];
    }

    async loadAccessibilityOptions() {
        try {
            const data = await this.apiGet('/api/themes/accessibility');
            if (data.success) {
                this.accessibilityOptions = data.options || {};
            }
        } catch (error) {
            this.accessibilityOptions = {
                highContrast: false,
                reducedMotion: false,
                largeClickTargets: false,
                screenReaderOptimized: false
            };
        }
    }

    renderContent() {
        return `
            <div class="themes-section">
                <div class="themes-grid" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 1.5rem;">
                    
                    <!-- Sélection du thème -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🎨 Thèmes</div>
                        </div>
                        <div class="card-body">
                            <div id="theme-grid" class="theme-options">
                                ${this.renderThemeGrid()}
                            </div>
                        </div>
                    </div>

                    <!-- Taille de police -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🔤 Taille du texte</div>
                        </div>
                        <div class="card-body">
                            <div id="font-size-selector">
                                ${this.renderFontSizeSelector()}
                            </div>
                        </div>
                    </div>

                    <!-- Options d'accessibilité -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">♿ Accessibilité</div>
                        </div>
                        <div class="card-body">
                            <div id="accessibility-options">
                                ${this.renderAccessibilityOptions()}
                            </div>
                        </div>
                    </div>

                    <!-- Couleurs personnalisées -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🖌️ Couleurs personnalisées</div>
                        </div>
                        <div class="card-body">
                            <div class="color-pickers" id="color-pickers">
                                <div class="form-group">
                                    <label>Couleur principale</label>
                                    <input type="color" id="color-primary" value="${this.customColors.primary || '#6366F1'}">
                                </div>
                                <div class="form-group">
                                    <label>Couleur secondaire</label>
                                    <input type="color" id="color-secondary" value="${this.customColors.secondary || '#8B5CF6'}">
                                </div>
                                <div class="form-group">
                                    <label>Couleur d'accent</label>
                                    <input type="color" id="color-accent" value="${this.customColors.accent || '#22C55E'}">
                                </div>
                            </div>
                            <button class="btn btn-secondary" style="width: 100%; margin-top: 1rem;" onclick="window.themesSection.applyCustomColors()">
                                ✨ Appliquer les couleurs
                            </button>
                        </div>
                    </div>

                    <!-- Thèmes personnalisés -->
                    <div class="card" style="grid-column: 1 / -1;">
                        <div class="card-header">
                            <div class="card-title">💾 Thèmes personnalisés</div>
                            <div class="card-actions">
                                <button class="btn btn-primary btn-sm" onclick="window.themesSection.showCreateThemeModal()">
                                    ➕ Créer un thème
                                </button>
                            </div>
                        </div>
                        <div class="card-body">
                            <div id="custom-themes-list">
                                ${this.renderCustomThemesList()}
                            </div>
                        </div>
                    </div>

                    <!-- Actions -->
                    <div class="card" style="grid-column: 1 / -1;">
                        <div class="card-body" style="display: flex; gap: 1rem; flex-wrap: wrap;">
                            <button class="btn btn-primary" onclick="window.themesSection.saveAllPreferences()">
                                💾 Sauvegarder toutes les préférences
                            </button>
                            <button class="btn btn-secondary" onclick="window.themesSection.resetToDefaults()">
                                🔄 Réinitialiser par défaut
                            </button>
                            <button class="btn btn-secondary" onclick="window.themesSection.togglePreviewMode()">
                                👁️ Mode aperçu
                            </button>
                            <button class="btn btn-secondary" onclick="window.themesSection.exportTheme()">
                                📤 Exporter thème
                            </button>
                            <label class="btn btn-secondary" style="cursor: pointer;">
                                📥 Importer thème
                                <input type="file" accept=".json" style="display: none;" onchange="window.themesSection.importTheme(event)">
                            </label>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Modal création thème -->
            <div id="create-theme-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.themesSection.hideCreateThemeModal()"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>Créer un thème personnalisé</h3>
                        <button class="modal-close" onclick="window.themesSection.hideCreateThemeModal()">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Nom du thème</label>
                            <input type="text" id="new-theme-name" class="form-control" placeholder="Mon thème">
                        </div>
                        <div class="form-group">
                            <label>Couleur principale</label>
                            <input type="color" id="new-theme-primary" value="#6366F1">
                        </div>
                        <div class="form-group">
                            <label>Couleur de fond</label>
                            <input type="color" id="new-theme-background" value="#1a1a2e">
                        </div>
                        <div class="form-group">
                            <label>Couleur du texte</label>
                            <input type="color" id="new-theme-text" value="#ffffff">
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.themesSection.hideCreateThemeModal()">Annuler</button>
                        <button class="btn btn-primary" onclick="window.themesSection.createCustomTheme()">Créer</button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        window.themesSection = this;
        this.setupColorPickers();
    }

    renderThemeGrid() {
        return this.themes.map(theme => `
            <div class="theme-option ${this.currentTheme === theme.id ? 'active' : ''}" 
                 onclick="window.themesSection.selectTheme('${theme.id}')"
                 style="padding: 1rem; border-radius: 8px; cursor: pointer; border: 2px solid ${this.currentTheme === theme.id ? 'var(--primary-color)' : 'var(--border-color)'}; margin-bottom: 0.5rem;">
                <div style="display: flex; align-items: center; gap: 0.75rem;">
                    <div style="width: 40px; height: 40px; border-radius: 8px; ${this.getThemeSwatchStyle(theme)}"></div>
                    <div>
                        <div style="font-weight: 500;">${this.escapeHtml(theme.name)}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">${theme.id}</div>
                    </div>
                    ${this.currentTheme === theme.id ? '<span style="margin-left: auto;">✓</span>' : ''}
                </div>
            </div>
        `).join('');
    }

    getThemeSwatchStyle(theme) {
        if (theme.colors) {
            return `background: linear-gradient(135deg, ${theme.colors.primary} 50%, ${theme.colors.background} 50%);`;
        }
        return 'background: var(--primary-color);';
    }

    renderFontSizeSelector() {
        return this.fontSizes.map(size => `
            <div class="font-size-option ${this.fontSize === size.id ? 'active' : ''}"
                 onclick="window.themesSection.changeFontSize('${size.id}')"
                 style="padding: 0.75rem 1rem; border-radius: 8px; cursor: pointer; border: 2px solid ${this.fontSize === size.id ? 'var(--primary-color)' : 'var(--border-color)'}; margin-bottom: 0.5rem; display: flex; align-items: center; justify-content: space-between;">
                <span style="font-size: ${size.size};">${size.name}</span>
                ${this.fontSize === size.id ? '<span>✓</span>' : ''}
            </div>
        `).join('');
    }

    renderAccessibilityOptions() {
        const options = [
            { id: 'highContrast', label: 'Contraste élevé', icon: '🔆' },
            { id: 'reducedMotion', label: 'Réduire les animations', icon: '🎬' },
            { id: 'largeClickTargets', label: 'Grandes zones cliquables', icon: '🖱️' },
            { id: 'screenReaderOptimized', label: 'Optimisé lecteur d\'écran', icon: '🔊' }
        ];

        return options.map(opt => `
            <label style="display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; cursor: pointer; border-radius: 8px; margin-bottom: 0.25rem;"
                   onmouseenter="this.style.background='var(--bg-secondary)'"
                   onmouseleave="this.style.background='transparent'">
                <input type="checkbox" id="a11y-${opt.id}" 
                       ${this.accessibilityOptions[opt.id] ? 'checked' : ''}
                       onchange="window.themesSection.updateAccessibilityOption('${opt.id}', this.checked)">
                <span>${opt.icon}</span>
                <span>${opt.label}</span>
            </label>
        `).join('');
    }

    renderCustomThemesList() {
        if (this.customThemes.length === 0) {
            return '<div class="empty-state">Aucun thème personnalisé créé</div>';
        }

        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 1rem;">
                ${this.customThemes.map(theme => `
                    <div class="custom-theme-card" style="padding: 1rem; border-radius: 8px; background: var(--bg-secondary); position: relative;">
                        <div style="width: 100%; height: 60px; border-radius: 4px; margin-bottom: 0.75rem; ${this.getThemeSwatchStyle(theme)}"></div>
                        <div style="font-weight: 500;">${this.escapeHtml(theme.name)}</div>
                        <div style="display: flex; gap: 0.5rem; margin-top: 0.75rem;">
                            <button class="btn btn-sm btn-primary" onclick="window.themesSection.selectTheme('${theme.id}')">Appliquer</button>
                            <button class="btn btn-sm btn-secondary" onclick="window.themesSection.editCustomTheme('${theme.id}')">✏️</button>
                            <button class="btn btn-sm btn-danger" onclick="window.themesSection.deleteCustomTheme('${theme.id}')">🗑️</button>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    populateExportSelect() {
        const select = this.$('#export-theme-select');
        if (!select) return;

        select.innerHTML = `
            <option value="">Sélectionner un thème</option>
            ${this.themes.map(t => `<option value="${t.id}">${this.escapeHtml(t.name)}</option>`).join('')}
            ${this.customThemes.map(t => `<option value="${t.id}">[Perso] ${this.escapeHtml(t.name)}</option>`).join('')}
        `;
    }

    updateColorPickers() {
        const primaryPicker = this.$('#color-primary');
        const secondaryPicker = this.$('#color-secondary');
        const accentPicker = this.$('#color-accent');
        
        if (primaryPicker) primaryPicker.value = this.customColors.primary || '#6366F1';
        if (secondaryPicker) secondaryPicker.value = this.customColors.secondary || '#8B5CF6';
        if (accentPicker) accentPicker.value = this.customColors.accent || '#22C55E';
    }

    setupColorPickers() {
        const pickers = ['color-primary', 'color-secondary', 'color-accent'];
        pickers.forEach(id => {
            const picker = this.$(`#${id}`);
            if (picker) {
                picker.addEventListener('input', () => this.savePreferencesDebounced());
            }
        });
    }

    async selectTheme(themeId) {
        this.currentTheme = themeId;
        this.applyTheme(themeId);
        await this.savePreferences();
        this.updateUI();
    }

    applyTheme(themeId) {
        const theme = this.themes.find(t => t.id === themeId) || this.customThemes.find(t => t.id === themeId);
        if (!theme) return;

        document.documentElement.setAttribute('data-theme', themeId);
        
        if (theme.colors) {
            document.documentElement.style.setProperty('--primary-color', theme.colors.primary);
            if (theme.colors.background) {
                document.documentElement.style.setProperty('--bg-primary', theme.colors.background);
            }
            if (theme.colors.text) {
                document.documentElement.style.setProperty('--text-primary', theme.colors.text);
            }
        }

        localStorage.setItem('dashboard-theme', themeId);
    }

    applyCustomColors() {
        this.customColors = {
            primary: this.$('#color-primary')?.value || '#6366F1',
            secondary: this.$('#color-secondary')?.value || '#8B5CF6',
            accent: this.$('#color-accent')?.value || '#22C55E'
        };

        document.documentElement.style.setProperty('--primary-color', this.customColors.primary);
        document.documentElement.style.setProperty('--secondary-color', this.customColors.secondary);
        document.documentElement.style.setProperty('--accent-color', this.customColors.accent);

        this.savePreferences();
        this.showSuccess('Couleurs appliquées');
    }

    async changeFontSize(sizeId) {
        this.fontSize = sizeId;
        const sizeConfig = this.fontSizes.find(s => s.id === sizeId);
        if (sizeConfig) {
            document.documentElement.style.setProperty('--font-size-base', sizeConfig.size);
        }
        localStorage.setItem('dashboard-font-size', sizeId);
        await this.savePreferences();
        this.updateUI();
    }

    async updateAccessibilityOption(optionId, value) {
        this.accessibilityOptions[optionId] = value;
        
        if (optionId === 'highContrast') {
            document.body.classList.toggle('high-contrast', value);
        } else if (optionId === 'reducedMotion') {
            document.body.classList.toggle('reduced-motion', value);
        } else if (optionId === 'largeClickTargets') {
            document.body.classList.toggle('large-targets', value);
        }

        await this.savePreferences();
    }

    togglePreviewMode() {
        this.previewMode = !this.previewMode;
        document.body.classList.toggle('preview-mode', this.previewMode);
        this.showInfo(this.previewMode ? 'Mode aperçu activé' : 'Mode aperçu désactivé');
    }

    async resetToDefaults() {
        if (!confirm('Réinitialiser toutes les préférences visuelles ?')) return;

        this.currentTheme = 'default';
        this.fontSize = 'medium';
        this.customColors = {};
        this.accessibilityOptions = {
            highContrast: false,
            reducedMotion: false,
            largeClickTargets: false,
            screenReaderOptimized: false
        };

        document.documentElement.removeAttribute('data-theme');
        document.documentElement.style.removeProperty('--primary-color');
        document.documentElement.style.removeProperty('--secondary-color');
        document.documentElement.style.removeProperty('--accent-color');
        document.documentElement.style.removeProperty('--bg-primary');
        document.documentElement.style.removeProperty('--text-primary');
        document.documentElement.style.removeProperty('--font-size-base');
        document.body.classList.remove('high-contrast', 'reduced-motion', 'large-targets');

        localStorage.removeItem('dashboard-theme');
        localStorage.removeItem('dashboard-font-size');

        await this.savePreferences();
        this.render();
        this.showSuccess('Préférences réinitialisées');
    }

    async saveAllPreferences() {
        await this.savePreferences();
        this.showSuccess('Toutes les préférences sauvegardées');
    }

    async savePreferences() {
        const preferences = {
            theme: this.currentTheme,
            fontSize: this.fontSize,
            customColors: this.customColors,
            accessibility: this.accessibilityOptions
        };

        try {
            await this.apiPost('/api/themes/preferences', preferences);
        } catch (error) {
            console.warn('Fallback localStorage:', error);
            localStorage.setItem('dashboard-preferences', JSON.stringify(preferences));
        }
    }

    savePreferencesDebounced() {
        if (this.saveDebounceTimer) clearTimeout(this.saveDebounceTimer);
        this.saveDebounceTimer = setTimeout(() => this.savePreferences(), 500);
    }

    updateUI() {
        const themeGrid = this.$('#theme-grid');
        if (themeGrid) themeGrid.innerHTML = this.renderThemeGrid();
        
        const fontSelector = this.$('#font-size-selector');
        if (fontSelector) fontSelector.innerHTML = this.renderFontSizeSelector();
    }

    showCreateThemeModal() {
        this.$('#create-theme-modal')?.classList.remove('hidden');
    }

    hideCreateThemeModal() {
        this.$('#create-theme-modal')?.classList.add('hidden');
    }

    async createCustomTheme() {
        const name = this.$('#new-theme-name')?.value.trim();
        const primary = this.$('#new-theme-primary')?.value;
        const background = this.$('#new-theme-background')?.value;
        const text = this.$('#new-theme-text')?.value;

        if (!name) {
            this.showToastError('Veuillez entrer un nom pour le thème');
            return;
        }

        const newTheme = {
            id: `custom-${Date.now()}`,
            name,
            colors: { primary, background, text }
        };

        try {
            await this.apiPost('/api/themes/custom', newTheme);
            this.customThemes.push(newTheme);
            this.hideCreateThemeModal();
            
            const customList = this.$('#custom-themes-list');
            if (customList) customList.innerHTML = this.renderCustomThemesList();
            
            this.showSuccess('Thème créé');
        } catch (error) {
            console.error('Erreur création thème:', error);
            this.customThemes.push(newTheme);
            this.hideCreateThemeModal();
            
            const customList = this.$('#custom-themes-list');
            if (customList) customList.innerHTML = this.renderCustomThemesList();
            
            this.showSuccess('Thème créé (local)');
        }
    }

    getCurrentColors() {
        const style = getComputedStyle(document.documentElement);
        return {
            primary: style.getPropertyValue('--primary-color').trim() || '#6366F1',
            background: style.getPropertyValue('--bg-primary').trim() || '#1a1a2e',
            text: style.getPropertyValue('--text-primary').trim() || '#ffffff'
        };
    }

    async editCustomTheme(themeId) {
        const theme = this.customThemes.find(t => t.id === themeId);
        if (!theme) return;

        const newName = prompt('Nouveau nom:', theme.name);
        if (newName && newName.trim()) {
            theme.name = newName.trim();
            try {
                await this.apiPut(`/api/themes/custom/${themeId}`, theme);
            } catch (error) {
                console.warn('Sauvegarde locale:', error);
            }
            
            const customList = this.$('#custom-themes-list');
            if (customList) customList.innerHTML = this.renderCustomThemesList();
            this.showSuccess('Thème modifié');
        }
    }

    async deleteCustomTheme(themeId) {
        if (!confirm('Supprimer ce thème personnalisé ?')) return;

        try {
            await this.apiDelete(`/api/themes/custom/${themeId}`);
        } catch (error) {
            console.warn('Suppression locale:', error);
        }

        this.customThemes = this.customThemes.filter(t => t.id !== themeId);
        
        const customList = this.$('#custom-themes-list');
        if (customList) customList.innerHTML = this.renderCustomThemesList();
        
        this.showSuccess('Thème supprimé');
    }

    exportTheme() {
        const theme = this.themes.find(t => t.id === this.currentTheme) || this.customThemes.find(t => t.id === this.currentTheme);
        if (!theme) {
            this.showToastError('Aucun thème sélectionné');
            return;
        }

        const exportData = {
            ...theme,
            exportedAt: new Date().toISOString(),
            preferences: {
                fontSize: this.fontSize,
                accessibility: this.accessibilityOptions,
                customColors: this.customColors
            }
        };

        const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `theme-${theme.id}.json`;
        a.click();
        URL.revokeObjectURL(url);

        this.showSuccess('Thème exporté');
    }

    importTheme(event) {
        const file = event.target.files?.[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = async (e) => {
            try {
                const themeData = JSON.parse(e.target.result);
                
                if (!themeData.name || !themeData.colors) {
                    throw new Error('Format de thème invalide');
                }

                themeData.id = `imported-${Date.now()}`;
                themeData.name = `[Import] ${themeData.name}`;

                this.customThemes.push(themeData);

                try {
                    await this.apiPost('/api/themes/custom', themeData);
                } catch (error) {
                    console.warn('Sauvegarde locale:', error);
                }

                const customList = this.$('#custom-themes-list');
                if (customList) customList.innerHTML = this.renderCustomThemesList();

                if (themeData.preferences) {
                    if (themeData.preferences.fontSize) {
                        this.changeFontSize(themeData.preferences.fontSize);
                    }
                    if (themeData.preferences.customColors) {
                        this.customColors = themeData.preferences.customColors;
                        this.applyCustomColors();
                    }
                }

                this.showSuccess('Thème importé');
            } catch (error) {
                console.error('Erreur import thème:', error);
                this.showToastError('Erreur lors de l\'import du thème');
            }
        };
        reader.readAsText(file);
        event.target.value = '';
    }

    onDestroy() {
        if (this.saveDebounceTimer) {
            clearTimeout(this.saveDebounceTimer);
        }
        window.themesSection = null;
    }
}

window.ThemesSection = ThemesSection;
