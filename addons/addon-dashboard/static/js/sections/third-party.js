/**
 * Third Party Section - Services tiers intégrés
 */

class ThirdPartySection extends SectionBase {
    constructor(container) {
        super(container, 'third-party');
        this.services = [];
    }

    async loadData() {
        this.services = [
            { name: 'Discord', status: 'connected', icon: '💬', features: ['Notifications', 'Alertes', 'Rapports'] },
            { name: 'Slack', status: 'disconnected', icon: '📱', features: ['Notifications'] },
            { name: 'Telegram', status: 'connected', icon: '✈️', features: ['Notifications', 'Commandes'] },
            { name: 'Email SMTP', status: 'connected', icon: '📧', features: ['Alertes', 'Rapports'] },
            { name: 'Twilio', status: 'disconnected', icon: '📞', features: ['SMS'] }
        ];
    }

    renderContent() {
        return `
            <div class="third-party-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔌 Services tiers</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-service">➕ Ajouter un service</button>
                        </div>
                    </div>

                    <div class="services-list">
                        ${this.services.map(s => this.renderServiceCard(s)).join('')}
                    </div>

                    <div class="services-documentation">
                        <h4>📚 Documentation d'intégration</h4>
                        <div class="doc-links">
                            <a href="#" class="doc-link">📘 Guide Discord Bot</a>
                            <a href="#" class="doc-link">📗 Guide Slack Webhook</a>
                            <a href="#" class="doc-link">📙 Guide Telegram Bot</a>
                            <a href="#" class="doc-link">📕 Guide Email SMTP</a>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderServiceCard(service) {
        const isConnected = service.status === 'connected';
        return `
            <div class="service-card ${isConnected ? 'connected' : 'disconnected'}">
                <div class="service-header">
                    <span class="service-icon">${service.icon}</span>
                    <div class="service-info">
                        <div class="service-name">${service.name}</div>
                        <span class="service-status ${service.status}">
                            ${isConnected ? '✅ Connecté' : '⚪ Non connecté'}
                        </span>
                    </div>
                </div>
                <div class="service-features">
                    ${(service.features || []).map(f => `<span class="feature-tag">${f}</span>`).join('')}
                </div>
                <div class="service-actions">
                    ${isConnected 
                        ? '<button class="btn-sm btn-secondary">⚙️ Configurer</button><button class="btn-sm btn-danger">🔌 Déconnecter</button>'
                        : '<button class="btn-sm btn-primary">🔗 Connecter</button>'
                    }
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('add-service')?.addEventListener('click', () => {
            this.showToast('Sélectionnez un service à ajouter', 'info');
        });
    }
}

SectionBase.register('third-party', ThirdPartySection);
window.ThirdPartySection = ThirdPartySection;
