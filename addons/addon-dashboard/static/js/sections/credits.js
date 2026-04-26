/**
 * Credits Section - Gestion des crédits services
 */

class CreditsSection extends SectionBase {
    constructor(container) {
        super(container, 'credits');
        this.credits = {};
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/captcha/stats');
            this.credits = response?.credits || {};
        } catch {
            this.credits = {};
        }
    }

    renderContent() {
        return `
            <div class="credits-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>💰 Crédits</h3>
                    </div>

                    <div class="credits-overview">
                        <div class="credit-card">
                            <div class="credit-icon">🤖</div>
                            <div class="credit-info">
                                <div class="credit-service">2Captcha</div>
                                <div class="credit-balance">${this.credits['2captcha']?.balance || '$--'}</div>
                                <div class="credit-bar">
                                    <div class="credit-fill" style="width: ${this.credits['2captcha']?.percent || 50}%"></div>
                                </div>
                            </div>
                        </div>
                        <div class="credit-card">
                            <div class="credit-icon">🌐</div>
                            <div class="credit-info">
                                <div class="credit-service">Proxy Provider</div>
                                <div class="credit-balance">${this.credits.proxy?.balance || '$--'}</div>
                                <div class="credit-bar">
                                    <div class="credit-fill" style="width: ${this.credits.proxy?.percent || 75}%"></div>
                                </div>
                            </div>
                        </div>
                        <div class="credit-card">
                            <div class="credit-icon">📧</div>
                            <div class="credit-info">
                                <div class="credit-service">SMS Service</div>
                                <div class="credit-balance">${this.credits.sms?.balance || '$--'}</div>
                                <div class="credit-bar">
                                    <div class="credit-fill" style="width: ${this.credits.sms?.percent || 30}%"></div>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="credits-alerts">
                        <h4>⚠️ Alertes de solde</h4>
                        <div class="form-group">
                            <label>Seuil d'alerte bas ($)</label>
                            <input type="number" id="low-credit-threshold" value="5" min="1" class="form-input">
                        </div>
                        <label class="checkbox-item">
                            <input type="checkbox" id="credits-auto-alert" checked>
                            <span>Notification quand le solde est bas</span>
                        </label>
                    </div>

                    <div class="credits-history">
                        <h4>📜 Historique d'utilisation</h4>
                        <table class="data-table">
                            <thead>
                                <tr>
                                    <th>Date</th>
                                    <th>Service</th>
                                    <th>Type</th>
                                    <th>Montant</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td>${new Date().toLocaleDateString()}</td>
                                    <td>2Captcha</td>
                                    <td>Résolution reCAPTCHA</td>
                                    <td>-$0.003</td>
                                </tr>
                                <tr>
                                    <td>${new Date().toLocaleDateString()}</td>
                                    <td>Proxy</td>
                                    <td>Traffic résidentiel</td>
                                    <td>-$0.05</td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {}
}

SectionBase.register('credits', CreditsSection);
window.CreditsSection = CreditsSection;
