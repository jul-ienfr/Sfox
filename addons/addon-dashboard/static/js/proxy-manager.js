/**
 * Proxy Manager - JavaScript
 * Interface de gestion des proxies
 */

class ProxyManager {
    constructor() {
        this.proxies = [];
        this.stats = {};
        this.charts = {};

        this.init();
    }

    async init() {
        console.log('🔌 Initializing Proxy Manager');

        await this.loadProxies();
        await this.loadStats();

        this.initCharts();
        this.setupEventListeners();
        this.startAutoRefresh();

        console.log('✅ Proxy Manager initialized');
    }

    async loadProxies() {
        try {
            const response = await fetch('/api/improvements/proxy/stats');
            const result = await response.json();

            if (result.success) {
                this.proxies = result.data.proxies || [];
                this.updateProxyTable();
            }
        } catch (error) {
            console.error('Error loading proxies:', error);
        }
    }

    async loadStats() {
        try {
            const response = await fetch('/api/improvements/proxy/stats');
            const result = await response.json();

            if (result.success) {
                this.stats = result.data;
                this.updateStats();
            }
        } catch (error) {
            console.error('Error loading stats:', error);
        }
    }

    updateStats() {
        document.getElementById('total-proxies').textContent = this.stats.total || 0;
        document.getElementById('active-proxies').textContent = this.stats.active || 0;
        document.getElementById('proxy-health').textContent =
            this.stats.avg_health ? `${(this.stats.avg_health * 100).toFixed(1)}%` : '--';
        document.getElementById('rotations').textContent = this.stats.rotations_per_hour || 0;
    }

    updateProxyTable() {
        const tbody = document.querySelector('#proxies-table tbody');
        tbody.innerHTML = '';

        this.proxies.forEach(proxy => {
            const row = tbody.insertRow();
            row.innerHTML = `
                <td><span class="status-badge ${proxy.status}">${this.getStatusIcon(proxy.status)}</span></td>
                <td>${this.maskProxyUrl(proxy.url)}</td>
                <td><span class="badge">${proxy.type}</span></td>
                <td>${proxy.country || '--'}</td>
                <td>${this.formatHealth(proxy.health)}</td>
                <td>${proxy.avg_speed ? `${proxy.avg_speed}ms` : '--'}</td>
                <td>${proxy.usage_count || 0}</td>
                <td>${this.formatTime(proxy.last_tested)}</td>
                <td>
                    <button class="btn-icon" onclick="proxyManager.testProxy('${proxy.id}')" title="Tester">🧪</button>
                    <button class="btn-icon" onclick="proxyManager.editProxy('${proxy.id}')" title="Éditer">✏️</button>
                    <button class="btn-icon danger" onclick="proxyManager.removeProxy('${proxy.id}')" title="Supprimer">🗑️</button>
                </td>
            `;
        });
    }

    initCharts() {
        // Performance chart
        const perfCtx = document.getElementById('proxy-performance-chart');
        if (perfCtx) {
            this.charts.performance = new Chart(perfCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Santé moyenne',
                        data: [],
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        tension: 0.4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100
                        }
                    }
                }
            });
        }

        // Geo chart
        const geoCtx = document.getElementById('proxy-geo-chart');
        if (geoCtx) {
            this.charts.geo = new Chart(geoCtx, {
                type: 'doughnut',
                data: {
                    labels: [],
                    datasets: [{
                        data: [],
                        backgroundColor: [
                            '#6366f1', '#8b5cf6', '#ec4899',
                            '#f59e0b', '#10b981', '#3b82f6'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            });
        }
    }

    setupEventListeners() {
        // Add proxy button
        document.getElementById('add-proxy-btn')?.addEventListener('click', () => {
            this.showAddProxyModal();
        });

        // Refresh button
        document.getElementById('refresh-btn')?.addEventListener('click', () => {
            this.loadProxies();
            this.loadStats();
        });

        // Add proxy form
        document.getElementById('add-proxy-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.addProxy();
        });

        // Cancel add proxy
        document.getElementById('cancel-add-proxy')?.addEventListener('click', () => {
            this.hideAddProxyModal();
        });

        // Search
        document.getElementById('search-proxy')?.addEventListener('input', (e) => {
            this.filterProxies(e.target.value);
        });

        // Filter
        document.getElementById('filter-status')?.addEventListener('change', (e) => {
            this.filterByStatus(e.target.value);
        });
    }

    showAddProxyModal() {
        document.getElementById('add-proxy-modal').style.display = 'flex';
    }

    hideAddProxyModal() {
        document.getElementById('add-proxy-modal').style.display = 'none';
        document.getElementById('add-proxy-form').reset();
    }

    async addProxy() {
        const proxyData = {
            url: document.getElementById('proxy-url').value,
            type: document.getElementById('proxy-type').value,
            username: document.getElementById('proxy-username').value,
            password: document.getElementById('proxy-password').value,
            country: document.getElementById('proxy-country').value
        };

        try {
            const response = await fetch('/api/improvements/proxy/add', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(proxyData)
            });

            const result = await response.json();

            if (result.success) {
                this.showNotification('Proxy ajouté avec succès', 'success');
                this.hideAddProxyModal();
                await this.loadProxies();
            } else {
                this.showNotification(`Erreur: ${result.error}`, 'error');
            }
        } catch (error) {
            console.error('Error adding proxy:', error);
            this.showNotification('Erreur lors de l\'ajout du proxy', 'error');
        }
    }

    async testProxy(proxyId) {
        try {
            const response = await fetch('/api/improvements/proxy/test', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ proxy_id: proxyId })
            });

            const result = await response.json();

            if (result.success) {
                this.showNotification('Test réussi', 'success');
                await this.loadProxies();
            } else {
                this.showNotification(`Test échoué: ${result.error}`, 'error');
            }
        } catch (error) {
            console.error('Error testing proxy:', error);
        }
    }

    async removeProxy(proxyId) {
        if (!confirm('Êtes-vous sûr de vouloir supprimer ce proxy ?')) return;

        try {
            const response = await fetch('/api/improvements/proxy/remove', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ proxy_id: proxyId })
            });

            const result = await response.json();

            if (result.success) {
                this.showNotification('Proxy supprimé', 'success');
                await this.loadProxies();
            } else {
                this.showNotification(`Erreur: ${result.error}`, 'error');
            }
        } catch (error) {
            console.error('Error removing proxy:', error);
        }
    }

    filterProxies(searchTerm) {
        const rows = document.querySelectorAll('#proxies-table tbody tr');
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(searchTerm.toLowerCase()) ? '' : 'none';
        });
    }

    filterByStatus(status) {
        const rows = document.querySelectorAll('#proxies-table tbody tr');
        rows.forEach(row => {
            if (status === 'all') {
                row.style.display = '';
            } else {
                const statusBadge = row.querySelector('.status-badge');
                row.style.display = statusBadge.classList.contains(status) ? '' : 'none';
            }
        });
    }

    startAutoRefresh() {
        setInterval(() => {
            this.loadProxies();
            this.loadStats();
        }, 30000); // Refresh every 30s
    }

    // Utility methods
    getStatusIcon(status) {
        const icons = {
            active: '✅',
            inactive: '⚫',
            failed: '❌',
            testing: '🔄'
        };
        return icons[status] || '⚪';
    }

    maskProxyUrl(url) {
        // Mask sensitive parts of proxy URL
        if (!url) return '--';
        return url.replace(/:([^:@]+)@/, ':****@');
    }

    formatHealth(health) {
        if (!health) return '--';
        const percentage = (health * 100).toFixed(1);
        const color = health > 0.7 ? 'green' : health > 0.4 ? 'orange' : 'red';
        return `<span class="health ${color}">${percentage}%</span>`;
    }

    formatTime(timestamp) {
        if (!timestamp) return '--';
        const date = new Date(timestamp);
        return date.toLocaleString('fr-FR');
    }

    showNotification(message, type) {
        // Simple notification (can be enhanced with a proper notification system)
        console.log(`[${type}] ${message}`);
        alert(message);
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.proxyManager = new ProxyManager();
});
