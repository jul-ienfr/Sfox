/**
 * Selectors Section - Test de sélecteurs CSS/XPath
 * Permet de tester et valider les sélecteurs avant utilisation
 * @extends SectionBase
 */

class SelectorsSection extends SectionBase {
    constructor(container) {
        super(container, 'selectors', {
            autoRefresh: false
        });
        this.savedSelectors = [];
    }

    async loadData() {
        try {
            const saved = localStorage.getItem('saved-selectors');
            if (saved) {
                this.savedSelectors = JSON.parse(saved);
            }
        } catch (e) {
            this.savedSelectors = [];
        }
    }

    renderContent() {
        return `
            <div class="selectors-container" style="display: grid; gap: 1.5rem;">
                <!-- Testeur de Sélecteurs -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎯 Testeur de Sélecteurs</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: 1fr auto; gap: 1rem; margin-bottom: 1rem;">
                            <div class="form-group" style="margin-bottom: 0;">
                                <label for="selector-input">Sélecteur CSS ou XPath</label>
                                <input type="text" id="selector-input" class="form-control" 
                                       placeholder="Ex: #add-to-cart, .product-price, //button[@type='submit']" />
                            </div>
                            <div class="form-group" style="margin-bottom: 0;">
                                <label for="selector-type">Type</label>
                                <select id="selector-type" class="form-control" style="width: 120px;">
                                    <option value="css">CSS</option>
                                    <option value="xpath">XPath</option>
                                    <option value="auto">Auto-détect</option>
                                </select>
                            </div>
                        </div>
                        
                        <div style="display: flex; gap: 0.5rem; margin-bottom: 1rem;">
                            <button class="btn btn-primary" onclick="window.selectorsSection.testSelector()">
                                🔍 Tester
                            </button>
                            <button class="btn btn-secondary" onclick="window.selectorsSection.highlightMatches()">
                                ✨ Highlight
                            </button>
                            <button class="btn btn-secondary" onclick="window.selectorsSection.saveSelector()">
                                💾 Sauvegarder
                            </button>
                            <button class="btn btn-secondary" onclick="window.selectorsSection.generateSelector()">
                                🔮 Générer
                            </button>
                        </div>

                        <!-- Résultats -->
                        <div id="selector-results" class="selector-results" style="background: var(--bg-tertiary); border-radius: 8px; padding: 1rem; min-height: 100px;">
                            <div style="color: var(--text-tertiary); text-align: center;">
                                <span>Entrez un sélecteur et cliquez sur "Tester"</span>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Générateur Intelligent -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔮 Générateur de Sélecteurs</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                            <div class="form-group">
                                <label for="gen-element">Type d'élément</label>
                                <select id="gen-element" class="form-control">
                                    <option value="">Tous</option>
                                    <option value="button">Button</option>
                                    <option value="input">Input</option>
                                    <option value="a">Link</option>
                                    <option value="select">Select</option>
                                    <option value="div">Div</option>
                                    <option value="span">Span</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label for="gen-text">Contient texte</label>
                                <input type="text" id="gen-text" class="form-control" placeholder="Ex: Ajouter au panier" />
                            </div>
                            <div class="form-group">
                                <label for="gen-attr">Attribut clé</label>
                                <select id="gen-attr" class="form-control">
                                    <option value="">Aucun</option>
                                    <option value="id">ID</option>
                                    <option value="class">Class</option>
                                    <option value="name">Name</option>
                                    <option value="data-*">Data-*</option>
                                    <option value="aria-*">Aria-*</option>
                                </select>
                            </div>
                        </div>
                        <button class="btn btn-secondary mt-1" onclick="window.selectorsSection.findElements()">
                            🔎 Trouver les éléments
                        </button>
                        <div id="generated-selectors" style="margin-top: 1rem;"></div>
                    </div>
                </div>

                <!-- Sélecteurs Sauvegardés -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">💾 Sélecteurs Sauvegardés</div>
                        <span class="card-badge">${this.savedSelectors.length}</span>
                    </div>
                    <div class="card-body">
                        ${this.renderSavedSelectors()}
                    </div>
                </div>

                <!-- Cheatsheet -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📚 Aide-Mémoire</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem;">
                            <div>
                                <h4 style="margin-bottom: 0.5rem; color: var(--primary);">CSS Selectors</h4>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">#id</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">.class</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">element[attr="value"]</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">parent > child</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">:nth-child(n)</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">:contains("text")</code>
                            </div>
                            <div>
                                <h4 style="margin-bottom: 0.5rem; color: var(--success);">XPath</h4>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">//element[@id="value"]</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">//element[contains(text(),"...")]</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">//element[contains(@class,"...")]</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">//parent/child</code>
                                <code style="display: block; font-size: 0.8rem; margin-bottom: 0.25rem;">//element[position()=1]</code>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderSavedSelectors() {
        if (this.savedSelectors.length === 0) {
            return '<div style="color: var(--text-tertiary); text-align: center;">Aucun sélecteur sauvegardé</div>';
        }

        return `
            <div style="display: flex; flex-direction: column; gap: 0.5rem;">
                ${this.savedSelectors.map((s, i) => `
                    <div class="saved-selector" style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-tertiary); border-radius: 8px;">
                        <span style="font-size: 1.2rem;">${s.type === 'xpath' ? '📍' : '🎯'}</span>
                        <div style="flex: 1;">
                            <code style="font-size: 0.85rem;">${this.escapeHtml(s.selector)}</code>
                            ${s.label ? `<span style="margin-left: 0.5rem; color: var(--text-tertiary); font-size: 0.75rem;">${this.escapeHtml(s.label)}</span>` : ''}
                        </div>
                        <button class="btn btn-small btn-secondary" onclick="window.selectorsSection.useSelector(${i})">Utiliser</button>
                        <button class="btn btn-small btn-danger" onclick="window.selectorsSection.deleteSelector(${i})">🗑️</button>
                    </div>
                `).join('')}
            </div>
        `;
    }

    afterRender() {
        window.selectorsSection = this;
    }

    async testSelector() {
        const input = document.getElementById('selector-input');
        const type = document.getElementById('selector-type').value;
        const results = document.getElementById('selector-results');
        
        if (!input || !results) return;

        const selector = input.value.trim();
        if (!selector) {
            results.innerHTML = '<div style="color: var(--warning);">⚠️ Veuillez entrer un sélecteur</div>';
            return;
        }

        results.innerHTML = '<div style="text-align: center;"><div class="loading"></div> Test en cours...</div>';

        try {
            const response = await this.apiPost('/api/selectors/test', { 
                selector, 
                type: type === 'auto' ? this.detectType(selector) : type 
            });

            if (response.error) {
                results.innerHTML = `<div style="color: var(--danger);">❌ ${this.escapeHtml(response.error)}</div>`;
            } else {
                results.innerHTML = this.renderResults(response);
            }
        } catch (error) {
            results.innerHTML = `<div style="color: var(--danger);">❌ Erreur: ${this.escapeHtml(error.message)}</div>`;
        }
    }

    detectType(selector) {
        return selector.startsWith('//') || selector.startsWith('(//') ? 'xpath' : 'css';
    }

    renderResults(response) {
        const count = response.count || 0;
        const elements = response.elements || [];
        
        let html = `
            <div style="margin-bottom: 1rem;">
                <span style="font-size: 1.5rem; font-weight: bold; color: ${count > 0 ? 'var(--success)' : 'var(--danger)'};">
                    ${count}
                </span>
                <span style="color: var(--text-secondary);"> élément${count !== 1 ? 's' : ''} trouvé${count !== 1 ? 's' : ''}</span>
            </div>
        `;

        if (elements.length > 0) {
            html += '<div style="max-height: 200px; overflow-y: auto;">';
            elements.slice(0, 10).forEach((el, i) => {
                html += `
                    <div style="padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; margin-bottom: 0.5rem; font-family: monospace; font-size: 0.8rem;">
                        <span style="color: var(--primary);">#${i + 1}</span>
                        <span style="color: var(--text-secondary);">&lt;${el.tag}</span>
                        ${el.id ? `<span style="color: var(--warning);"> id="${el.id}"</span>` : ''}
                        ${el.class ? `<span style="color: var(--success);"> class="${el.class}"</span>` : ''}
                        <span style="color: var(--text-secondary);">&gt;</span>
                        ${el.text ? `<span style="color: var(--text-tertiary);"> "${el.text.substring(0, 30)}${el.text.length > 30 ? '...' : ''}"</span>` : ''}
                    </div>
                `;
            });
            if (count > 10) {
                html += `<div style="color: var(--text-tertiary); text-align: center;">... et ${count - 10} autres</div>`;
            }
            html += '</div>';
        }

        return html;
    }

    async highlightMatches() {
        const input = document.getElementById('selector-input');
        if (!input) return;

        try {
            await this.apiPost('/api/selectors/highlight', { 
                selector: input.value.trim(),
                type: this.detectType(input.value)
            });
            this.showNotification('success', 'Éléments surlignés dans le browser');
        } catch (error) {
            this.showNotification('error', error.message);
        }
    }

    saveSelector() {
        const input = document.getElementById('selector-input');
        if (!input || !input.value.trim()) return;

        const selector = input.value.trim();
        const label = prompt('Label pour ce sélecteur (optionnel):');
        
        this.savedSelectors.push({
            selector,
            type: this.detectType(selector),
            label: label || '',
            date: new Date().toISOString()
        });

        localStorage.setItem('saved-selectors', JSON.stringify(this.savedSelectors));
        this.refresh();
    }

    useSelector(index) {
        const input = document.getElementById('selector-input');
        const typeSelect = document.getElementById('selector-type');
        if (!input || !this.savedSelectors[index]) return;

        input.value = this.savedSelectors[index].selector;
        if (typeSelect) {
            typeSelect.value = this.savedSelectors[index].type;
        }
    }

    deleteSelector(index) {
        this.savedSelectors.splice(index, 1);
        localStorage.setItem('saved-selectors', JSON.stringify(this.savedSelectors));
        this.refresh();
    }

    async findElements() {
        const element = document.getElementById('gen-element').value;
        const text = document.getElementById('gen-text').value;
        const attr = document.getElementById('gen-attr').value;
        const container = document.getElementById('generated-selectors');

        if (!container) return;

        container.innerHTML = '<div class="loading"></div>';

        try {
            const response = await this.apiPost('/api/selectors/generate', { element, text, attr });
            
            if (response.selectors && response.selectors.length > 0) {
                container.innerHTML = response.selectors.map(s => `
                    <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; background: var(--bg-tertiary); border-radius: 4px; margin-bottom: 0.5rem;">
                        <code style="flex: 1; font-size: 0.85rem;">${this.escapeHtml(s.selector)}</code>
                        <span style="color: var(--text-tertiary); font-size: 0.75rem;">${s.count} match${s.count !== 1 ? 'es' : ''}</span>
                        <button class="btn btn-small btn-secondary" onclick="document.getElementById('selector-input').value='${this.escapeHtml(s.selector)}'">
                            Utiliser
                        </button>
                    </div>
                `).join('');
            } else {
                container.innerHTML = '<div style="color: var(--text-tertiary);">Aucun sélecteur généré</div>';
            }
        } catch (error) {
            container.innerHTML = `<div style="color: var(--danger);">Erreur: ${error.message}</div>`;
        }
    }

    async generateSelector() {
        this.showNotification('info', 'Cliquez sur un élément dans la page pour générer son sélecteur');
        
        try {
            await this.apiPost('/api/selectors/picker/start');
        } catch (error) {
            this.showNotification('error', error.message);
        }
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('selectors', SelectorsSection);
}
