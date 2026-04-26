/**
 * Threat Intelligence - JavaScript
 */

class ThreatIntelligence {
    constructor() {
        this.init();
    }

    async init() {
        console.log('🛡️ Initializing Threat Intelligence');
        await this.loadAlerts();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async loadAlerts() {
        try {
            const response = await fetch('/api/improvements/threat/alerts');
            const result = await response.json();
            if (result.success) {
                this.updateOverview(result.data);
                this.displayAlerts(result.data.alerts);
            }
        } catch (error) {
            console.error('Error loading threats:', error);
        }
    }

    updateOverview(data) {
        document.getElementById('critical-threats').textContent = data.critical || 0;
        document.getElementById('warning-threats').textContent = data.warning || 0;
        document.getElementById('info-threats').textContent = data.info || 0;
        document.getElementById('threat-score').textContent = data.score || '--';

        // Update threat level
        const threatLevel = document.getElementById('threat-level');
        if (data.critical > 0) {
            threatLevel.innerHTML = '<span class="threat-icon">🔴</span><span class="threat-text">Niveau: Critique</span>';
        } else if (data.warning > 5) {
            threatLevel.innerHTML = '<span class="threat-icon">🟠</span><span class="threat-text">Niveau: Élevé</span>';
        } else {
            threatLevel.innerHTML = '<span class="threat-icon">🟢</span><span class="threat-text">Niveau: Faible</span>';
        }
    }

    displayAlerts(alerts) {
        const list = document.getElementById('threats-list');
        if (!list) return;

        list.innerHTML = (alerts || []).map(alert => `
            <div class="threat-alert ${alert.severity}">
                <div class="alert-icon">${this.getSeverityIcon(alert.severity)}</div>
                <div class="alert-content">
                    <div class="alert-title">${alert.title}</div>
                    <div class="alert-description">${alert.description}</div>
                    <div class="alert-time">${this.formatTime(alert.timestamp)}</div>
                </div>
                <div class="alert-actions">
                    <button class="btn-icon" onclick="threatIntel.dismissAlert('${alert.id}')">✓</button>
                </div>
            </div>
        `).join('');
    }

    getSeverityIcon(severity) {
        const icons = {
            critical: '🔴',
            warning: '🟠',
            info: '🟡'
        };
        return icons[severity] || '⚪';
    }

    formatTime(timestamp) {
        const date = new Date(timestamp);
        return date.toLocaleString('fr-FR');
    }

    async dismissAlert(alertId) {
        console.log('Dismissing alert:', alertId);
        await this.loadAlerts();
    }

    async scan() {
        try {
            const response = await fetch('/api/improvements/threat/scan', { method: 'POST' });
            const result = await response.json();
            if (result.success) {
                alert('Scan terminé');
                await this.loadAlerts();
            }
        } catch (error) {
            console.error('Error scanning:', error);
        }
    }

    setupEventListeners() {
        document.getElementById('scan-btn')?.addEventListener('click', () => this.scan());
        document.getElementById('refresh-btn')?.addEventListener('click', () => this.loadAlerts());
    }

    startAutoRefresh() {
        setInterval(() => this.loadAlerts(), 30000);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.threatIntel = new ThreatIntelligence();
});
