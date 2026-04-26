/**
 * Telemetry & Analytics Section - Dashboard Integration
 * Collecte et visualisation des données de télémétrie
 * 
 * @extends SectionBase
 */

class TelemetrySection extends SectionBase {
    constructor(container) {
        super(container, 'telemetry', {
            autoRefresh: true,
            refreshInterval: 60000 // Refresh every minute
        });
        
        this.config = {};
        this.metrics = {};
        this.events = [];
        this.currentPage = 1;
        this.totalPages = 1;
    }

    async loadData() {
        await Promise.all([
            this.loadConfig(),
            this.loadMetrics(),
            this.loadEvents(),
            this.loadCustomEvents()
        ]);
    }

    renderContent() {
        return `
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
            const data = await this.apiGet('/api/telemetry/config');
            this.config = data.config || {};
            this.populateForm();
            this.updateTelemetryStatus();
        } catch (error) {
            console.error('Erreur chargement config télémétrie:', error);
        }
    }

    populateForm() {
        const form = this.$('#telemetry-form');
        if (!form) return;
        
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
        const status = this.$('#telemetry-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadMetrics() {
        try {
            const data = await this.apiGet('/api/telemetry/metrics');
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
        const totalSessionsEl = this.$('#total-sessions');
        const events24hEl = this.$('#events-24h');
        const errorRateEl = this.$('#error-rate');
        const avgDurationEl = this.$('#avg-duration');
        
        if (totalSessionsEl) totalSessionsEl.textContent = this.metrics.total_sessions || 0;
        if (events24hEl) events24hEl.textContent = this.metrics.events_24h || 0;
        if (errorRateEl) errorRateEl.textContent = (this.metrics.error_rate || 0) + '%';
        if (avgDurationEl) avgDurationEl.textContent = this.formatDuration(this.metrics.avg_duration || 0);
    }

    formatDuration(seconds) {
        if (seconds < 60) return Math.round(seconds) + 's';
        if (seconds < 3600) return Math.round(seconds / 60) + 'm';
        return Math.round(seconds / 3600) + 'h';
    }

    updateChart() {
        const canvas = this.$('#activity-chart');
        const ctx = canvas?.getContext('2d');
        if (!ctx) return;

        const metricType = this.$('#chart-metric-type')?.value || 'sessions';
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
        const container = this.$('#event-distribution');
        if (!container) return;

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
                        <span class="dist-type" style="color: ${color}">${this.escapeHtml(type)}</span>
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
        const dataSizeEl = this.$('#data-size');
        const totalEventsEl = this.$('#total-events');
        const lastSyncEl = this.$('#last-sync');
        
        if (dataSizeEl) dataSizeEl.textContent = this.formatBytes(this.metrics.data_size || 0);
        if (totalEventsEl) totalEventsEl.textContent = this.metrics.total_events || 0;
        if (lastSyncEl) lastSyncEl.textContent = this.metrics.last_sync ? this.formatDate(this.metrics.last_sync) : 'Jamais';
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
            const filter = this.$('#event-type-filter')?.value || 'all';
            const search = this.$('#event-search')?.value || '';
            
            const params = new URLSearchParams({
                page,
                type: filter !== 'all' ? filter : '',
                search
            });

            const data = await this.apiGet(`/api/telemetry/events?${params}`);
            this.events = data.events || [];
            this.renderEvents();
            this.updatePagination(data.page || 1, data.total_pages || 1);
        } catch (error) {
            console.error('Erreur chargement événements:', error);
        }
    }

    renderEvents() {
        const list = this.$('#events-list');
        if (!list) return;

        if (this.events.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun événement trouvé</div>';
            return;
        }

        list.innerHTML = this.events.map(event => `
            <div class="event-item ${event.type}">
                <div class="event-icon">${this.getEventIcon(event.type)}</div>
                <div class="event-content">
                    <div class="event-name">${this.escapeHtml(event.name)}</div>
                    <div class="event-details">
                        ${event.details ? Object.entries(event.details).slice(0, 3).map(([k, v]) => 
                            `<span class="detail">${this.escapeHtml(k)}: ${this.escapeHtml(String(v))}</span>`
                        ).join('') : ''}
                    </div>
                    <div class="event-timestamp">${this.formatDate(event.timestamp)}</div>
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
        const pageInfoEl = this.$('#page-info');
        const prevBtn = this.$('#events-prev');
        const nextBtn = this.$('#events-next');
        
        if (pageInfoEl) pageInfoEl.textContent = `Page ${page} / ${totalPages}`;
        if (prevBtn) prevBtn.disabled = page <= 1;
        if (nextBtn) nextBtn.disabled = page >= totalPages;
        
        this.currentPage = page;
        this.totalPages = totalPages;
    }

    async loadCustomEvents() {
        try {
            const data = await this.apiGet('/api/telemetry/custom-events');
            this.renderCustomEvents(data.events || []);
        } catch (error) {
            console.error('Erreur chargement événements personnalisés:', error);
        }
    }

    renderCustomEvents(events) {
        const list = this.$('#custom-events-list');
        if (!list) return;

        if (events.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun événement personnalisé défini</div>';
            return;
        }

        list.innerHTML = events.map(event => `
            <div class="custom-event-item">
                <div class="event-info">
                    <div class="event-name">${this.escapeHtml(event.name)}</div>
                    <div class="event-description">${this.escapeHtml(event.description || '')}</div>
                    <div class="event-category">${this.escapeHtml(event.category)}</div>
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
        this.$('#toggle-telemetry')?.addEventListener('click', () => {
            this.toggleTelemetry();
        });

        // Export
        this.$('#export-telemetry')?.addEventListener('click', () => {
            this.exportData();
        });

        // Save config
        this.$('#telemetry-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Chart metric change
        this.$('#chart-metric-type')?.addEventListener('change', () => {
            this.updateChart();
        });

        // Events filter
        this.$('#event-type-filter')?.addEventListener('change', () => {
            this.loadEvents(1);
        });

        // Events search with debounce
        const debouncedSearch = this.debounce(() => this.loadEvents(1), 300);
        this.$('#event-search')?.addEventListener('input', debouncedSearch);

        // Refresh events
        this.$('#refresh-events')?.addEventListener('click', () => {
            this.loadEvents(this.currentPage || 1);
        });

        // Pagination
        this.$('#events-prev')?.addEventListener('click', () => {
            if (this.currentPage > 1) this.loadEvents(this.currentPage - 1);
        });

        this.$('#events-next')?.addEventListener('click', () => {
            if (this.currentPage < this.totalPages) this.loadEvents(this.currentPage + 1);
        });

        // Custom event modal
        this.$('#add-custom-event')?.addEventListener('click', () => {
            this.showCustomEventModal();
        });

        this.$('#close-event-modal')?.addEventListener('click', () => {
            this.hideCustomEventModal();
        });

        this.$('#cancel-event')?.addEventListener('click', () => {
            this.hideCustomEventModal();
        });

        this.$('#custom-event-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.createCustomEvent();
        });

        // Data management
        this.$('#sync-now')?.addEventListener('click', () => {
            this.syncNow();
        });

        this.$('#clear-old-data')?.addEventListener('click', () => {
            this.clearOldData();
        });

        this.$('#clear-all-data')?.addEventListener('click', () => {
            this.clearAllData();
        });

        // Custom event delete using delegate
        this.delegate('click', '[data-action="delete-custom"]', (e, target) => {
            const eventId = target.dataset.eventId;
            this.deleteCustomEvent(eventId);
        });
    }

    showCustomEventModal() {
        this.$('#custom-event-modal')?.classList.remove('hidden');
    }

    hideCustomEventModal() {
        this.$('#custom-event-modal')?.classList.add('hidden');
        this.$('#custom-event-form')?.reset();
    }

    async toggleTelemetry() {
        const isActive = this.config.active;

        try {
            await this.apiPost('/api/telemetry/toggle', { active: !isActive });
            this.config.active = !isActive;
            this.updateTelemetryStatus();
            this.showSuccess(`Télémétrie ${isActive ? 'désactivée' : 'activée'}`);
        } catch (error) {
            console.error('Erreur toggle telemetry:', error);
        }
    }

    async saveConfig() {
        const form = this.$('#telemetry-form');
        const formData = this.getFormData('#telemetry-form');

        // Handle checkboxes
        ['collect_performance', 'collect_errors', 'collect_user_actions', 'anonymize_data'].forEach(key => {
            formData[key] = form.elements[key]?.checked ?? false;
        });

        try {
            await this.apiPost('/api/telemetry/config', formData);
            this.config = formData;
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur sauvegarde');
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

            this.showSuccess('Export terminé');
        } catch (error) {
            console.error('Erreur export:', error);
            this.showToastError('Erreur export');
        }
    }

    async createCustomEvent() {
        const formData = this.getFormData('#custom-event-form');

        if (formData.params_schema) {
            try {
                formData.params_schema = JSON.parse(formData.params_schema);
            } catch (e) {
                this.showToastError('Schema JSON invalide');
                return;
            }
        }

        try {
            await this.apiPost('/api/telemetry/custom-events', formData);
            this.hideCustomEventModal();
            await this.loadCustomEvents();
            this.showSuccess('Événement créé');
        } catch (error) {
            console.error('Erreur création événement:', error);
            this.showToastError('Erreur création');
        }
    }

    async deleteCustomEvent(eventId) {
        if (!confirm('Supprimer cet événement personnalisé ?')) return;

        try {
            await this.apiDelete(`/api/telemetry/custom-events/${eventId}`);
            await this.loadCustomEvents();
            this.showSuccess('Événement supprimé');
        } catch (error) {
            console.error('Erreur suppression événement:', error);
        }
    }

    async syncNow() {
        try {
            await this.apiPost('/api/telemetry/sync');
            await this.loadMetrics();
            this.showSuccess('Synchronisation effectuée');
        } catch (error) {
            console.error('Erreur sync:', error);
            this.showToastError('Erreur synchronisation');
        }
    }

    async clearOldData() {
        if (!confirm('Supprimer les données plus anciennes que la période de rétention ?')) return;

        try {
            await this.apiPost('/api/telemetry/clear-old');
            await this.loadMetrics();
            this.showSuccess('Anciennes données supprimées');
        } catch (error) {
            console.error('Erreur nettoyage:', error);
        }
    }

    async clearAllData() {
        if (!confirm('⚠️ ATTENTION: Supprimer TOUTES les données de télémétrie ? Cette action est irréversible.')) return;

        try {
            await this.apiPost('/api/telemetry/clear-all');
            await this.loadMetrics();
            await this.loadEvents(1);
            this.showSuccess('Toutes les données supprimées');
        } catch (error) {
            console.error('Erreur suppression:', error);
        }
    }

    onDestroy() {
        // Auto-refresh cleanup is handled by SectionBase
    }
}

window.TelemetrySection = TelemetrySection;
