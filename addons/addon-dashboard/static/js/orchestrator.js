/**
 * Test Orchestrator - JavaScript
 */

class TestOrchestrator {
    constructor() {
        this.campaigns = [];
        this.init();
    }

    async init() {
        console.log('🎯 Initializing Test Orchestrator');
        await this.loadStatus();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async loadStatus() {
        try {
            const response = await fetch('/api/improvements/orchestrator/status');
            const result = await response.json();
            if (result.success) {
                this.updateStats(result.data);
                this.campaigns = result.data.campaigns || [];
                this.displayCampaigns();
            }
        } catch (error) {
            console.error('Error loading orchestrator status:', error);
        }
    }

    updateStats(data) {
        document.getElementById('total-campaigns').textContent = data.total || 0;
        document.getElementById('running-campaigns').textContent = data.running || 0;
        document.getElementById('success-rate').textContent =
            data.success_rate ? `${(data.success_rate * 100).toFixed(1)}%` : '--';
        document.getElementById('total-tests').textContent = data.total_tests || 0;
    }

    displayCampaigns() {
        // Display active campaigns
        const activeList = document.getElementById('active-campaigns-list');
        const activeCampaigns = this.campaigns.filter(c => c.status === 'running');

        if (activeList) {
            activeList.innerHTML = activeCampaigns.length > 0
                ? activeCampaigns.map(c => this.renderActiveCampaign(c)).join('')
                : '<p class="empty-state">Aucune campagne active</p>';
        }

        // Display campaign history
        const tbody = document.querySelector('#campaigns-table tbody');
        if (tbody) {
            tbody.innerHTML = this.campaigns.map(c => `
                <tr>
                    <td>${c.id}</td>
                    <td>${c.name}</td>
                    <td><span class="badge ${c.status}">${c.status}</span></td>
                    <td>${c.total_tests || 0}</td>
                    <td>${c.success || 0}</td>
                    <td>${c.failed || 0}</td>
                    <td>${this.formatTime(c.started_at)}</td>
                    <td>${c.duration || '--'}</td>
                    <td>
                        <button class="btn-icon" onclick="orchestrator.viewCampaign('${c.id}')">👁️</button>
                        ${c.status === 'running' ? `
                            <button class="btn-icon danger" onclick="orchestrator.stopCampaign('${c.id}')">⏹️</button>
                        ` : ''}
                    </td>
                </tr>
            `).join('');
        }
    }

    renderActiveCampaign(campaign) {
        const progress = campaign.total_tests > 0
            ? (campaign.completed / campaign.total_tests * 100).toFixed(1)
            : 0;

        return `
            <div class="campaign-card active">
                <div class="campaign-header">
                    <h3>${campaign.name}</h3>
                    <span class="campaign-status running">En cours</span>
                </div>
                <div class="campaign-progress">
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${progress}%"></div>
                    </div>
                    <div class="progress-text">${campaign.completed}/${campaign.total_tests} (${progress}%)</div>
                </div>
                <div class="campaign-stats">
                    <div class="stat">
                        <span class="stat-label">Succès</span>
                        <span class="stat-value">${campaign.success || 0}</span>
                    </div>
                    <div class="stat">
                        <span class="stat-label">Échecs</span>
                        <span class="stat-value">${campaign.failed || 0}</span>
                    </div>
                    <div class="stat">
                        <span class="stat-label">Durée</span>
                        <span class="stat-value">${campaign.duration || '--'}</span>
                    </div>
                </div>
                <div class="campaign-actions">
                    <button class="btn btn-sm btn-secondary" onclick="orchestrator.viewCampaign('${campaign.id}')">
                        Détails
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="orchestrator.stopCampaign('${campaign.id}')">
                        Arrêter
                    </button>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        document.getElementById('new-campaign-btn')?.addEventListener('click', () => {
            this.showNewCampaignModal();
        });

        document.getElementById('refresh-btn')?.addEventListener('click', () => {
            this.loadStatus();
        });

        document.getElementById('new-campaign-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.createCampaign();
        });

        document.getElementById('cancel-campaign')?.addEventListener('click', () => {
            this.hideNewCampaignModal();
        });
    }

    showNewCampaignModal() {
        document.getElementById('new-campaign-modal').style.display = 'flex';
    }

    hideNewCampaignModal() {
        document.getElementById('new-campaign-modal').style.display = 'none';
    }

    async createCampaign() {
        const config = {
            name: document.getElementById('campaign-name').value,
            sites: Array.from(document.getElementById('campaign-sites').selectedOptions).map(o => o.value),
            cards: document.getElementById('campaign-cards').value.split('\n').filter(c => c.trim()),
            parallel: parseInt(document.getElementById('campaign-parallel').value),
            delay: parseInt(document.getElementById('campaign-delay').value),
            use_ml: document.getElementById('campaign-ml').checked
        };

        try {
            const response = await fetch('/api/improvements/orchestrator/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            const result = await response.json();
            if (result.success) {
                alert('Campagne créée avec succès');
                this.hideNewCampaignModal();
                await this.loadStatus();
            } else {
                alert(`Erreur: ${result.error}`);
            }
        } catch (error) {
            console.error('Error creating campaign:', error);
            alert('Erreur lors de la création');
        }
    }

    async stopCampaign(campaignId) {
        if (!confirm('Arrêter cette campagne ?')) return;

        try {
            const response = await fetch('/api/improvements/orchestrator/stop', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ campaign_id: campaignId })
            });

            const result = await response.json();
            if (result.success) {
                alert('Campagne arrêtée');
                await this.loadStatus();
            }
        } catch (error) {
            console.error('Error stopping campaign:', error);
        }
    }

    viewCampaign(campaignId) {
        console.log('Viewing campaign:', campaignId);
        // TODO: Show campaign details modal
    }

    formatTime(timestamp) {
        if (!timestamp) return '--';
        const date = new Date(timestamp);
        return date.toLocaleString('fr-FR');
    }

    startAutoRefresh() {
        setInterval(() => this.loadStatus(), 15000);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.orchestrator = new TestOrchestrator();
});
