/**
 * Usage Section - Statistiques d'utilisation
 */

class UsageSection extends SectionBase {
    constructor(container) {
        super(container, 'usage');
        this.usageData = {};
    }

    async loadData() {
        try {
            const [metrics, system] = await Promise.all([
                this.apiGet('/api/performance/metrics'),
                this.apiGet('/api/system/info')
            ]);
            this.usageData = { metrics: metrics || {}, system: system || {} };
        } catch {
            this.usageData = { metrics: {}, system: {} };
        }
    }

    renderContent() {
        const runs = this.usageData.metrics?.runs || [];
        const today = runs.filter(r => new Date(r.timestamp).toDateString() === new Date().toDateString());
        const thisWeek = runs.filter(r => Date.now() - new Date(r.timestamp).getTime() < 7 * 86400000);
        
        return `
            <div class="usage-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📈 Utilisation</h3>
                    </div>

                    <div class="usage-summary">
                        <div class="stat-card">
                            <div class="stat-icon">📅</div>
                            <div class="stat-content">
                                <div class="stat-value">${today.length}</div>
                                <div class="stat-label">Aujourd'hui</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">📊</div>
                            <div class="stat-content">
                                <div class="stat-value">${thisWeek.length}</div>
                                <div class="stat-label">Cette semaine</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">📋</div>
                            <div class="stat-content">
                                <div class="stat-value">${runs.length}</div>
                                <div class="stat-label">Total</div>
                            </div>
                        </div>
                    </div>

                    <div class="usage-breakdown">
                        <h4>📊 Répartition par service</h4>
                        <div class="breakdown-list">
                            <div class="breakdown-item">
                                <span class="service-name">Proxies</span>
                                <div class="usage-bar-container">
                                    <div class="usage-bar" style="width: 75%"></div>
                                </div>
                                <span class="usage-percent">75%</span>
                            </div>
                            <div class="breakdown-item">
                                <span class="service-name">CAPTCHA</span>
                                <div class="usage-bar-container">
                                    <div class="usage-bar" style="width: 45%"></div>
                                </div>
                                <span class="usage-percent">45%</span>
                            </div>
                            <div class="breakdown-item">
                                <span class="service-name">SMS</span>
                                <div class="usage-bar-container">
                                    <div class="usage-bar" style="width: 20%"></div>
                                </div>
                                <span class="usage-percent">20%</span>
                            </div>
                            <div class="breakdown-item">
                                <span class="service-name">Email</span>
                                <div class="usage-bar-container">
                                    <div class="usage-bar" style="width: 10%"></div>
                                </div>
                                <span class="usage-percent">10%</span>
                            </div>
                        </div>
                    </div>

                    <div class="usage-daily">
                        <h4>📅 Utilisation quotidienne (7 derniers jours)</h4>
                        <div class="daily-chart">
                            ${this.renderDailyChart(runs)}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderDailyChart(runs) {
        const days = [];
        for (let i = 6; i >= 0; i--) {
            const date = new Date(Date.now() - i * 86400000);
            const dayRuns = runs.filter(r => new Date(r.timestamp).toDateString() === date.toDateString());
            days.push({ label: date.toLocaleDateString('fr-FR', { weekday: 'short' }), count: dayRuns.length });
        }
        
        const maxCount = Math.max(...days.map(d => d.count), 1);
        
        return `
            <div class="bar-chart">
                ${days.map(d => `
                    <div class="bar-col">
                        <div class="bar" style="height: ${(d.count / maxCount * 100)}%">
                            <span class="bar-value">${d.count}</span>
                        </div>
                        <span class="bar-label">${d.label}</span>
                    </div>
                `).join('')}
            </div>
        `;
    }

    setupEventListeners() {}
}

SectionBase.register('usage', UsageSection);
window.UsageSection = UsageSection;
