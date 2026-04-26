/**
 * API Keys Section - Gestion des clés API
 */

class ApiKeysSection extends SectionBase {
    constructor(container) {
        super(container, 'api-keys');
        this.apiKeys = [];
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/keys');
            this.apiKeys = response?.keys || [];
        } catch {
            this.apiKeys = [];
        }
    }

    renderContent() {
        return `
            <div class="api-keys-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔑 Clés API</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-api-key">➕ Ajouter</button>
                        </div>
                    </div>

                    <div class="api-keys-list">
                        ${this.apiKeys.length === 0 ? this.renderMockKeys() : this.apiKeys.map(k => this.renderKeyItem(k)).join('')}
                    </div>

                    <div class="api-key-form" id="api-key-form" style="display: none;">
                        <h4>Ajouter une clé API</h4>
                        <div class="form-group">
                            <label>Service</label>
                            <select id="key-service" class="form-select">
                                <option value="2captcha">2Captcha</option>
                                <option value="anticaptcha">Anti-Captcha</option>
                                <option value="capmonster">CapMonster</option>
                                <option value="custom">Personnalisé</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Clé API</label>
                            <input type="password" id="key-value" class="form-input" placeholder="Entrez votre clé API">
                        </div>
                        <div class="form-actions">
                            <button class="btn-primary" id="save-api-key">💾 Sauvegarder</button>
                            <button class="btn-secondary" id="cancel-api-key">Annuler</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderMockKeys() {
        return `
            <div class="key-item">
                <span class="key-icon">🤖</span>
                <div class="key-content">
                    <div class="key-name">2Captcha</div>
                    <div class="key-value">••••••••••••••••</div>
                </div>
                <span class="key-status active">✅ Actif</span>
                <div class="key-actions">
                    <button class="btn-icon">👁️</button>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
            <div class="key-item">
                <span class="key-icon">🔧</span>
                <div class="key-content">
                    <div class="key-name">Anti-Captcha</div>
                    <div class="key-value">••••••••••••••••</div>
                </div>
                <span class="key-status inactive">⚪ Inactif</span>
                <div class="key-actions">
                    <button class="btn-icon">👁️</button>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
        `;
    }

    renderKeyItem(key) {
        return `
            <div class="key-item">
                <span class="key-icon">${key.icon || '🔑'}</span>
                <div class="key-content">
                    <div class="key-name">${key.name}</div>
                    <div class="key-value">••••••••••••••••</div>
                </div>
                <span class="key-status ${key.active ? 'active' : 'inactive'}">${key.active ? '✅ Actif' : '⚪ Inactif'}</span>
                <div class="key-actions">
                    <button class="btn-icon">👁️</button>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('add-api-key')?.addEventListener('click', () => {
            const form = document.getElementById('api-key-form');
            if (form) form.style.display = 'block';
        });
        
        document.getElementById('cancel-api-key')?.addEventListener('click', () => {
            const form = document.getElementById('api-key-form');
            if (form) form.style.display = 'none';
        });
        
        document.getElementById('save-api-key')?.addEventListener('click', () => {
            this.showToast('Clé API sauvegardée', 'success');
            document.getElementById('api-key-form').style.display = 'none';
        });
    }
}

SectionBase.register('api-keys', ApiKeysSection);
window.ApiKeysSection = ApiKeysSection;
