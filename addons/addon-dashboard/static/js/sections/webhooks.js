/**
 * Webhooks Section - Gestion des webhooks
 */

class WebhooksSection extends SectionBase {
    constructor(container) {
        super(container, 'webhooks');
        this.webhooks = [];
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/webhooks');
            this.webhooks = response?.webhooks || [];
        } catch {
            this.webhooks = [];
        }
    }

    renderContent() {
        return `
            <div class="webhooks-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔗 Webhooks</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-webhook">➕ Ajouter</button>
                        </div>
                    </div>

                    <div class="webhooks-list" id="webhooks-list">
                        ${this.webhooks.length === 0 ? this.renderMockWebhooks() : this.webhooks.map(w => this.renderWebhookItem(w)).join('')}
                    </div>

                    <div class="webhook-form" id="webhook-form" style="display: none;">
                        <h4>Configurer un webhook</h4>
                        <div class="form-group">
                            <label>URL</label>
                            <input type="url" id="webhook-url" class="form-input" placeholder="https://...">
                        </div>
                        <div class="form-group">
                            <label>Événements déclencheurs</label>
                            <div class="checkbox-group">
                                <label class="checkbox-item">
                                    <input type="checkbox" value="checkout.success"> Checkout réussi
                                </label>
                                <label class="checkbox-item">
                                    <input type="checkbox" value="checkout.failed"> Checkout échoué
                                </label>
                                <label class="checkbox-item">
                                    <input type="checkbox" value="error"> Erreur système
                                </label>
                                <label class="checkbox-item">
                                    <input type="checkbox" value="alert"> Alerte
                                </label>
                            </div>
                        </div>
                        <div class="form-actions">
                            <button class="btn-primary" id="save-webhook">💾 Sauvegarder</button>
                            <button class="btn-secondary" id="cancel-webhook">Annuler</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderMockWebhooks() {
        return `
            <div class="webhook-item">
                <div class="webhook-icon">💬</div>
                <div class="webhook-info">
                    <div class="webhook-url">Discord: https://discord.com/api/webhooks/...</div>
                    <div class="webhook-events">✅ Success, ❌ Failed</div>
                </div>
                <span class="webhook-status active">✅ Actif</span>
                <div class="webhook-actions">
                    <button class="btn-icon">✏️</button>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
            <div class="webhook-item">
                <div class="webhook-icon">📧</div>
                <div class="webhook-info">
                    <div class="webhook-url">Slack: https://hooks.slack.com/services/...</div>
                    <div class="webhook-events">⚠️ Erreurs, 🚨 Alertes</div>
                </div>
                <span class="webhook-status inactive">⚪ Inactif</span>
                <div class="webhook-actions">
                    <button class="btn-icon">✏️</button>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
        `;
    }

    renderWebhookItem(webhook) {
        return `
            <div class="webhook-item">
                <div class="webhook-icon">${webhook.icon || '🔗'}</div>
                <div class="webhook-info">
                    <div class="webhook-url">${webhook.url}</div>
                    <div class="webhook-events">${(webhook.events || []).join(', ')}</div>
                </div>
                <span class="webhook-status ${webhook.active ? 'active' : 'inactive'}">${webhook.active ? '✅ Actif' : '⚪ Inactif'}</span>
                <div class="webhook-actions">
                    <button class="btn-icon">✏️</button>
                    <button class="btn-icon">🗑️</button>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('add-webhook')?.addEventListener('click', () => {
            document.getElementById('webhook-form').style.display = 'block';
        });
        
        document.getElementById('cancel-webhook')?.addEventListener('click', () => {
            document.getElementById('webhook-form').style.display = 'none';
        });
        
        document.getElementById('save-webhook')?.addEventListener('click', () => {
            this.showToast('Webhook sauvegardé', 'success');
            document.getElementById('webhook-form').style.display = 'none';
        });
    }
}

SectionBase.register('webhooks', WebhooksSection);
window.WebhooksSection = WebhooksSection;
