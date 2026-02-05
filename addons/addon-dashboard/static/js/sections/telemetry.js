/**
 * Telemetry & Analytics Section - Dashboard Integration
 * Collecte et visualisation des données de télémétrie
 */

export class TelemetrySection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.metrics = {};
        this.events = [];
        this.refreshInterval = null;
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadMetrics();
        await this.loadEvents();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="telemetry-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📊 Télémétrie & Analytics</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="export-telemetry">
                                <i class="icon-download"></i> Exporter
                            </button>
                            <button class="btn-primary" id="toggle-telemetry">
                                <i class="icon-power"></i> <span id="telemetry-status">Désactivé</span>
                            </button>
                        </div>
                    </div>

                    <!-- Overview Stats -->
                    <div class="telemetry-stats">
                        <div class="stat-card">
                            <div class="stat-label">Sessions Totales</div>
                            <div class="stat-value" id="total-sessions">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Événements (24h)</div>
                            <div class="stat-value" id="events-24h">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Taux d'Erreur</div>
                            <div class="stat-value" id="error-rate">0%</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Durée Moyenne</div>
                            <div class="stat-value" id="avg-duration">0s</div>
                        </div>
                    </div>

                    <!-- Usage Chart -->
                    <div class="chart-container">
                        <div class="subsection-header">
                            <h4>📈 Activité (7 derniers jours)</h4>
                            <select id="chart-metric-type">
                                <option value="sessions">Sessions</option>
                                <option value="events">Événements</option>
                                <option value="errors">Erreurs</option>
                            </select>
                        </div>
                        <canvas id="activity-chart" width="800" height="250"></canvas>
                    </div>

                    <!-- Event Types Distribution -->
                    <div class="distribution-container">
                        <div class="subsection-header">
                            <h4>📊 Distribution des Événements</h4>
                        </div>
                        <div class="distribution-grid" id="event-distribution">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration Télémétrie</h4>
                        </div>
                        <form id="telemetry-form" class="form-grid">
                            <div class="form-group">
                                <label>Niveau de collecte</label>
                                <select name="collection_level">
                                    <option value="minimal">Minimal</option>
                                    <option value="standard">Standard</option>
                                    <option value="detailed">Détaillé</option>
                                    <option value="debug">Debug</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Rétention (jours)</label>
                                <input type="number" name="retention_days" value="30" min="1" max="365">
                            </div>

                            <div class="form-group">
                                <label>Intervalle d'envoi (secondes)</label>
                                <input type="number" name="send_interval" value="60" min="10" max="3600">
                            </div>

                            <div class="form-group">
                                <label>Taille max batch</label>
                                <input type="number" name="batch_size" value="100" min="10" max="1000">
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="collect_performance" checked>
                                    Collecter métriques de performance
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="collect_errors" checked>
                                    Collecter les erreurs
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="collect_user_actions" checked>
                                    Collecter actions utilisateur
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="anonymize_data">
                                    Anonymiser les données
                                </label>
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                        </form>
                    </div>

                    <!-- Events Filter -->
                    <div class="events-panel">
                        <div class="subsection-header">
                            <h4>📝 Événements Récents</h4>
                            <div class="filter-group">
                                <select id="event-type-filter">
                                    <option value="all">Tous</option>
                                    <option value="checkout">Checkout</option>
                                    <option value="navigation">Navigation</option>
                                    <option value="error">Erreurs</option>
                                    <option value="performance">Performance</option>
                                    <option value="user_action">Actions utilisateur</option>
                                </select>
                                <input type="text" id="event-search" placeholder="Rechercher...">
                                <button class="btn-secondary" id="refresh-events">🔄</button>
                            </div>
                        </div>
                        <div class="events-list" id="events-list">
                            <div class="loading">Chargement des événements...</div>
                        </div>
                        <div class="pagination" id="events-pagination">
                            <button class="btn-secondary" id="events-prev" disabled>← Précédent</button>
                            <span class="page-info" id="page-info">Page 1</span>
                            <button class="btn-secondary" id="events-next">Suivant →</button>
                        </div>
                    </div>

                    <!-- Custom Events -->
                    <div class="custom-events-panel">
                        <div class="subsection-header">
                            <h4>🎯 Événements Personnalisés</h4>
                            <button class="btn-primary" id="add-custom-event">➕ Créer</button>
                        </div>
                        <div class="custom-events-list" id="custom-events-list">
                            <div class="empty-state">Aucun événement personnalisé défini</div>
                        </div>
                    </div>

                    <!-- Data Management -->
                    <div class="data-management-panel">
                        <div class="subsection-header">
                            <h4>🗂️ Gestion des Données</h4>
                        </div>
                        <div class="data-actions">
                            <div class="data-stat">
                                <span class="stat-label">Données stockées:</span>
                                <span class="stat-value" id="data-size">-- MB</span>
                            </div>
                            <div class="data-stat">
                                <span class="stat-label">Événements totaux:</span>
                                <span class="stat-value" id="total-events">--</span>
                            </div>
                            <div class="data-stat">
                                <span class="stat-label">Dernière synchronisation:</span>
                                <span class="stat-value" id="last-sync">--</span>
                            </div>
                        </div>
                        <div class="data-buttons">
                            <button class="btn-secondary" id="sync-now">🔄 Synchroniser maintenant</button>
                            <button class="btn-secondary" id="clear-old-data">🧹 Nettoyer anciennes données</button>
                            <button class="btn-danger" id="clear-all-data">🗑️ Supprimer toutes les données</button>
                        </div>
                    </div>

                    <!-- Custom Event Modal -->
                    <div id="custom-event-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4>Créer un Événement Personnalisé</h4>
                                <button class="modal-close" id="close-event-modal">&times;</button>
                            </div>
                            <form id="custom-event-form">
                                <div class="form-group">
                                    <label>Nom de l'événement</label>
                                    <input type="text" name="name" required placeholder="Ex: product_viewed">
                                </div>
                                <div class="form-group">
                                    <label>Description</label>
                                    <textarea name="description" rows="2" placeholder="Description de l'événement"></textarea>
                                </div>
                                <div class="form-group">
                                    <label>Catégorie</label>
                                    <select name="category">
                                        <option value="checkout">Checkout</option>
                                        <option value="navigation">Navigation</option>
                                        <option value="user_action">Action utilisateur</option>
                                        <option value="custom">Personnalisé</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Paramètres (JSON schema)</label>
                                    <textarea name="params_schema" rows="4" placeholder='{"product_id": "string", "price": "number"}'></textarea>
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-event">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Créer</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/telemetry/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
            this.updateTelemetryStatus();
        } catch (error) {
            console.error('Erreur chargement config télémétrie:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('telemetry-form');
        Object.keys(this.config).forEach(key => {
            const field = form.elements[key];
            if (field) {
                if (field.type === 'checkbox') {
                    field.checked = this.config[key];
                } else {
                    field.value = this.config[key];
                }
            }
        });
    }

    updateTelemetryStatus() {
        const status = document.getElementById('telemetry-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadMetrics() {
        try {
            const response = await fetch('/api/telemetry/metrics');
            const data = await response.json();
            this.metrics = data;
            this.updateMetricsDisplay();
            this.updateChart();
            this.updateDistribution();
            this.updateDataManagement();
        } catch (error) {
            console.error('Erreur chargement métriques télémétrie:', error);
        }
    }

    updateMetricsDisplay() {
        document.getElementById('total-sessions').textContent = this.metrics.total_sessions || 0;
        document.getElementById('events-24h').textContent = this.metrics.events_24h || 0;
        document.getElementById('error-rate').textContent = (this.metrics.error_rate || 0) + '%';
        document.getElementById('avg-duration').textContent = 
            this.formatDuration(this.metrics.avg_duration || 0);
    }

    formatDuration(seconds) {
        if (seconds < 60) return Math.round(seconds) + 's';
        if (seconds < 3600) return Math.round(seconds / 60) + 'm';
        return Math.round(seconds / 3600) + 'h';
    }

    updateChart() {
        const canvas = document.getElementById('activity-chart');
        const ctx = canvas?.getContext('2d');
        if (!ctx) return;

        const metricType = document.getElementById('chart-metric-type')?.value || 'sessions';
        const data = this.metrics.daily_stats || [];

        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw grid
        ctx.strokeStyle = '#e0e0e0';
        ctx.lineWidth = 1;
        for (let i = 0; i <= 5; i++) {
            const y = (canvas.height / 5) * i;
            ctx.beginPath();
            ctx.moveTo(50, y);
            ctx.lineTo(canvas.width, y);
            ctx.stroke();
        }

        if (data.length > 0) {
            const values = data.map(d => d[metricType] || 0);
            const maxVal = Math.max(...values, 1);

            const barWidth = (canvas.width - 60) / data.length - 5;
            const barColor = metricType === 'errors' ? '#f44336' : '#4CAF50';

            // Draw bars
            ctx.fillStyle = barColor;
            data.forEach((item, index) => {
                const x = 55 + index * (barWidth + 5);
                const value = item[metricType] || 0;
                const height = (value / maxVal) * (canvas.height - 40);
                const y = canvas.height - 30 - height;

                ctx.fillRect(x, y, barWidth, height);

                // Draw label
                ctx.fillStyle = '#666';
                ctx.font = '10px Arial';
                ctx.textAlign = 'center';
                ctx.fillText(item.date?.slice(5) || '', x + barWidth / 2, canvas.height - 10);
                ctx.fillStyle = barColor;
            });
        }
    }

    updateDistribution() {
        const distribution = this.metrics.event_distribution || {};
        const container = document.getElementById('event-distribution');

        if (Object.keys(distribution).length === 0) {
            container.innerHTML = '<div class="empty-state">Aucune donnée</div>';
            return;
        }

        const total = Object.values(distribution).reduce((a, b) => a + b, 0);
        const colors = {
            'checkout': '#4CAF50',
            'navigation': '#2196F3',
            'error': '#f44336',
            'performance': '#FF9800',
            'user_action': '#9C27B0'
        };

        container.innerHTML = Object.entries(distribution).map(([type, count]) => {
            const percentage = ((count / total) * 100).toFixed(1);
            const color = colors[type] || '#666';
            return `
                <div class="distribution-item">
                    <div class="dist-header">
                        <span class="dist-type" style="color: ${color}">${type}</span>
                        <span class="dist-count">${count}</span>
                    </div>
                    <div class="dist-bar-wrapper">
                        <div class="dist-bar" style="width: ${percentage}%; background: ${color}"></div>
                    </div>
                    <div class="dist-percentage">${percentage}%</div>
                </div>
            `;
        }).join('');
    }

    updateDataManagement() {
        document.getElementById('data-size').textContent = 
            this.formatBytes(this.metrics.data_size || 0);
        document.getElementById('total-events').textContent = 
            this.metrics.total_events || 0;
        document.getElementById('last-sync').textContent = 
            this.metrics.last_sync ? new Date(this.metrics.last_sync).toLocaleString('fr-FR') : 'Jamais';
    }

    formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    async loadEvents(page = 1) {
        try {
            const filter = document.getElementById('event-type-filter')?.value || 'all';
            const search = document.getElementById('event-search')?.value || '';
            
            const params = new URLSearchParams({
                page,
                type: filter !== 'all' ? filter : '',
                search
            });

            const response = await fetch(`/api/telemetry/events?${params}`);
            const data = await response.json();
            this.events = data.events || [];
            this.renderEvents();
            this.updatePagination(data.page || 1, data.total_pages || 1);
        } catch (error) {
            console.error('Erreur chargement événements:', error);
        }
    }

    renderEvents() {
        const list = document.getElementById('events-list');

        if (this.events.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun événement trouvé</div>';
            return;
        }

        list.innerHTML = this.events.map(event => `
            <div class="event-item ${event.type}">
                <div class="event-icon">${this.getEventIcon(event.type)}</div>
                <div class="event-content">
                    <div class="event-name">${event.name}</div>
                    <div class="event-details">
                        ${event.details ? Object.entries(event.details).slice(0, 3).map(([k, v]) => 
                            `<span class="detail">${k}: ${v}</span>`
                        ).join('') : ''}
                    </div>
                    <div class="event-timestamp">${new Date(event.timestamp).toLocaleString('fr-FR')}</div>
                </div>
                <div class="event-session">Session: ${event.session_id?.slice(0, 8) || 'N/A'}</div>
            </div>
        `).join('');
    }

    getEventIcon(type) {
        const icons = {
            'checkout': '🛒',
            'navigation': '🔗',
            'error': '❌',
            'performance': '⚡',
            'user_action': '👆'
        };
        return icons[type] || '📝';
    }

    updatePagination(page, totalPages) {
        document.getElementById('page-info').textContent = `Page ${page} / ${totalPages}`;
        document.getElementById('events-prev').disabled = page <= 1;
        document.getElementById('events-next').disabled = page >= totalPages;
        
        this.currentPage = page;
        this.totalPages = totalPages;
    }

    async loadCustomEvents() {
        try {
            const response = await fetch('/api/telemetry/custom-events');
            const data = await response.json();
            this.renderCustomEvents(data.events || []);
        } catch (error) {
            console.error('Erreur chargement événements personnalisés:', error);
        }
    }

    renderCustomEvents(events) {
        const list = document.getElementById('custom-events-list');

        if (events.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun événement personnalisé défini</div>';
            return;
        }

        list.innerHTML = events.map(event => `
            <div class="custom-event-item">
                <div class="event-info">
                    <div class="event-name">${event.name}</div>
                    <div class="event-description">${event.description || ''}</div>
                    <div class="event-category">${event.category}</div>
                </div>
                <div class="event-stats">
                    <span class="trigger-count">Déclenchements: ${event.trigger_count || 0}</span>
                </div>
                <div class="event-actions">
                    <button class="btn-danger btn-sm" data-action="delete-custom" data-event-id="${event.id}">
                        🗑️
                    </button>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Toggle telemetry
        document.getElementById('toggle-telemetry')?.addEventListener('click', () => {
            this.toggleTelemetry();
        });

        // Export
        document.getElementById('export-telemetry')?.addEventListener('click', () => {
            this.exportData();
        });

        // Save config
        document.getElementById('telemetry-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Chart metric change
        document.getElementById('chart-metric-type')?.addEventListener('change', () => {
            this.updateChart();
        });

        // Events filter
        document.getElementById('event-type-filter')?.addEventListener('change', () => {
            this.loadEvents(1);
        });

        // Events search
        let searchTimeout;
        document.getElementById('event-search')?.addEventListener('input', (e) => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => this.loadEvents(1), 300);
        });

        // Refresh events
        document.getElementById('refresh-events')?.addEventListener('click', () => {
            this.loadEvents(this.currentPage || 1);
        });

        // Pagination
        document.getElementById('events-prev')?.addEventListener('click', () => {
            if (this.currentPage > 1) this.loadEvents(this.currentPage - 1);
        });

        document.getElementById('events-next')?.addEventListener('click', () => {
            if (this.currentPage < this.totalPages) this.loadEvents(this.currentPage + 1);
        });

        // Custom event modal
        document.getElementById('add-custom-event')?.addEventListener('click', () => {
            this.showCustomEventModal();
        });

        document.getElementById('close-event-modal')?.addEventListener('click', () => {
            this.hideCustomEventModal();
        });

        document.getElementById('cancel-event')?.addEventListener('click', () => {
            this.hideCustomEventModal();
        });

        document.getElementById('custom-event-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.createCustomEvent();
        });

        // Data management
        document.getElementById('sync-now')?.addEventListener('click', () => {
            this.syncNow();
        });

        document.getElementById('clear-old-data')?.addEventListener('click', () => {
            this.clearOldData();
        });

        document.getElementById('clear-all-data')?.addEventListener('click', () => {
            this.clearAllData();
        });

        // Custom event delete
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action="delete-custom"]');
            if (action) {
                const eventId = action.dataset.eventId;
                this.deleteCustomEvent(eventId);
            }
        });

        // Initial load
        this.loadCustomEvents();
    }

    showCustomEventModal() {
        document.getElementById('custom-event-modal').classList.remove('hidden');
    }

    hideCustomEventModal() {
        document.getElementById('custom-event-modal').classList.add('hidden');
        document.getElementById('custom-event-form').reset();
    }

    async toggleTelemetry() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/telemetry/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateTelemetryStatus();
                this.showToast(`Télémétrie ${isActive ? 'désactivée' : 'activée'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle telemetry:', error);
        }
    }

    async saveConfig() {
        const form = document.getElementById('telemetry-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        // Handle checkboxes
        ['collect_performance', 'collect_errors', 'collect_user_actions', 'anonymize_data'].forEach(key => {
            config[key] = form.elements[key].checked;
        });

        try {
            const response = await fetch('/api/telemetry/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.config = config;
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async exportData() {
        try {
            const response = await fetch('/api/telemetry/export');
            const blob = await response.blob();
            
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `telemetry_export_${new Date().toISOString().slice(0, 10)}.json`;
            a.click();
            window.URL.revokeObjectURL(url);

            this.showToast('Export terminé', 'success');
        } catch (error) {
            console.error('Erreur export:', error);
            this.showToast('Erreur export', 'error');
        }
    }

    async createCustomEvent() {
        const form = document.getElementById('custom-event-form');
        const formData = new FormData(form);
        const event = Object.fromEntries(formData);

        if (event.params_schema) {
            try {
                event.params_schema = JSON.parse(event.params_schema);
            } catch (e) {
                this.showToast('Schema JSON invalide', 'error');
                return;
            }
        }

        try {
            const response = await fetch('/api/telemetry/custom-events', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(event)
            });

            if (response.ok) {
                this.hideCustomEventModal();
                await this.loadCustomEvents();
                this.showToast('Événement créé', 'success');
            }
        } catch (error) {
            console.error('Erreur création événement:', error);
            this.showToast('Erreur création', 'error');
        }
    }

    async deleteCustomEvent(eventId) {
        if (!confirm('Supprimer cet événement personnalisé ?')) return;

        try {
            const response = await fetch(`/api/telemetry/custom-events/${eventId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadCustomEvents();
                this.showToast('Événement supprimé', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression événement:', error);
        }
    }

    async syncNow() {
        try {
            const response = await fetch('/api/telemetry/sync', { method: 'POST' });
            if (response.ok) {
                await this.loadMetrics();
                this.showToast('Synchronisation effectuée', 'success');
            }
        } catch (error) {
            console.error('Erreur sync:', error);
            this.showToast('Erreur synchronisation', 'error');
        }
    }

    async clearOldData() {
        if (!confirm('Supprimer les données plus anciennes que la période de rétention ?')) return;

        try {
            const response = await fetch('/api/telemetry/clear-old', { method: 'POST' });
            if (response.ok) {
                await this.loadMetrics();
                this.showToast('Anciennes données supprimées', 'success');
            }
        } catch (error) {
            console.error('Erreur nettoyage:', error);
        }
    }

    async clearAllData() {
        if (!confirm('⚠️ ATTENTION: Supprimer TOUTES les données de télémétrie ? Cette action est irréversible.')) return;

        try {
            const response = await fetch('/api/telemetry/clear-all', { method: 'POST' });
            if (response.ok) {
                await this.loadMetrics();
                await this.loadEvents(1);
                this.showToast('Toutes les données supprimées', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression:', error);
        }
    }

    startAutoRefresh() {
        this.refreshInterval = setInterval(() => {
            this.loadMetrics();
        }, 60000); // Refresh every minute
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

window.TelemetrySection = TelemetrySection;
