/**
 * Section Error Analysis & Debug
 * Phase 5: Dashboard erreurs, screenshots, vidéos, debug tools
 * @extends SectionBase
 */

class ErrorsSection extends SectionBase {
    constructor(container) {
        super(container, 'errors', {
            autoRefresh: false
        });
        this.errors = [];
        this.screenshots = [];
        this.videos = [];
        this.patterns = [];
        this.selectedError = null;
        this.filter = 'all';
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    async loadData() {
        await Promise.all([
            this.loadErrors(),
            this.loadPatterns(),
            this.loadScreenshots(),
            this.loadVideos()
        ]);
    }

    async loadErrors() {
        try {
            const data = await this.apiGet('/api/errors');
            this.errors = data.errors || [];
        } catch (error) {
            console.error('[errors] Erreur chargement erreurs:', error);
            this.errors = [];
        }
    }

    async loadPatterns() {
        try {
            const data = await this.apiGet('/api/errors/patterns');
            this.patterns = data.patterns || [];
        } catch (error) {
            console.error('[errors] Erreur chargement patterns:', error);
            this.patterns = this._calculatePatternsFromErrors();
        }
    }

    async loadScreenshots() {
        try {
            const data = await this.apiGet('/api/screenshots');
            this.screenshots = data.screenshots || [];
        } catch (error) {
            this.screenshots = [];
        }
    }

    async loadVideos() {
        try {
            const data = await this.apiGet('/api/videos');
            this.videos = data.videos || [];
        } catch (error) {
            this.videos = [];
        }
    }

    _calculatePatternsFromErrors() {
        const patterns = {};
        this.errors.forEach(error => {
            const key = `${error.type}:${error.message?.split(' ')[0] || 'unknown'}`;
            if (!patterns[key]) {
                patterns[key] = { pattern: error.message, count: 0, lastSeen: error.timestamp };
            }
            patterns[key].count++;
            if (error.timestamp > patterns[key].lastSeen) {
                patterns[key].lastSeen = error.timestamp;
            }
        });
        return Object.values(patterns).filter(p => p.count >= 2).sort((a, b) => b.count - a.count).slice(0, 5);
    }

    getStats() {
        const total = this.errors.length;
        const critical = this.errors.filter(e => 
            (e.status === 'new' || !e.resolved) && 
            (e.type === 'payment' || e.type === 'captcha' || e.category === 'payment')
        ).length;
        const today = this.errors.filter(e => {
            const ts = e.timestamp || '';
            return ts.startsWith(new Date().toISOString().slice(0, 10));
        }).length;
        const resolved = this.errors.filter(e => e.status === 'resolved' || e.resolved).length;
        return { total, critical, today, resolved };
    }

    renderContent() {
        const stats = this.getStats();

        return `
            <div class="errors-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Statistiques erreurs -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                    <div class="card" style="text-align: center; padding: 1rem;">
                        <div style="font-size: 2rem;" id="total-errors">${stats.total}</div>
                        <div style="color: var(--text-secondary);">${this.t('errors.total') || 'Total erreurs'}</div>
                    </div>
                    <div class="card" style="text-align: center; padding: 1rem;">
                        <div style="font-size: 2rem; color: var(--danger-color);" id="critical-errors">${stats.critical}</div>
                        <div style="color: var(--text-secondary);">${this.t('errors.critical') || 'Critiques'}</div>
                    </div>
                    <div class="card" style="text-align: center; padding: 1rem;">
                        <div style="font-size: 2rem; color: var(--warning-color);" id="today-errors">${stats.today}</div>
                        <div style="color: var(--text-secondary);">${this.t('errors.today') || "Aujourd'hui"}</div>
                    </div>
                    <div class="card" style="text-align: center; padding: 1rem;">
                        <div style="font-size: 2rem; color: var(--success-color);" id="resolved-errors">${stats.resolved}</div>
                        <div style="color: var(--text-secondary);">${this.t('errors.resolved') || 'Résolues'}</div>
                    </div>
                </div>

                <!-- Filtres et recherche -->
                <div class="card">
                    <div class="card-body" style="display: flex; gap: 1rem; flex-wrap: wrap; align-items: center;">
                        <input type="search" id="error-search" class="form-control" placeholder="🔍 Rechercher..." style="width: 200px;">
                        <select id="error-type-filter" class="form-control" style="width: 150px;">
                            <option value="all">${this.t('filter.all') || 'Tous types'}</option>
                            <option value="selector">Sélecteur</option>
                            <option value="timeout">Timeout</option>
                            <option value="network">Réseau</option>
                            <option value="captcha">CAPTCHA</option>
                            <option value="payment">Paiement</option>
                        </select>
                        <select id="error-status-filter" class="form-control" style="width: 150px;">
                            <option value="all">${this.t('filter.all') || 'Tous statuts'}</option>
                            <option value="new">Nouveau</option>
                            <option value="investigating">En cours</option>
                            <option value="resolved">Résolu</option>
                        </select>
                        <button class="btn btn-secondary" id="refresh-errors-btn">
                            🔄 ${this.t('action.refresh') || 'Actualiser'}
                        </button>
                    </div>
                </div>

                <!-- Patterns d'erreurs -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔍 ${this.t('errors.patterns') || 'Patterns d\'erreurs fréquentes'}</div>
                    </div>
                    <div class="card-body" id="error-patterns">
                        ${this.renderPatterns()}
                    </div>
                </div>

                <!-- Timeline des erreurs -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📅 ${this.t('errors.timeline') || 'Timeline des erreurs'}</div>
                    </div>
                    <div class="card-body">
                        <div id="errors-timeline" style="max-height: 400px; overflow-y: auto;">
                            ${this.renderErrors()}
                        </div>
                    </div>
                </div>

                <!-- Galerie Screenshots -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📸 ${this.t('errors.screenshots') || 'Screenshots d\'erreurs'}</div>
                        <span class="card-badge" id="screenshots-count">${this.screenshots.length}</span>
                    </div>
                    <div class="card-body">
                        <div id="screenshots-gallery" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 1rem;">
                            ${this.renderScreenshots()}
                        </div>
                    </div>
                </div>

                <!-- Galerie Vidéos -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🎬 ${this.t('errors.videos') || 'Enregistrements vidéo'}</div>
                        <span class="card-badge" id="videos-count">${this.videos.length}</span>
                    </div>
                    <div class="card-body">
                        <div id="videos-gallery" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;">
                            ${this.renderVideos()}
                        </div>
                    </div>
                </div>

                <!-- Debug Tools Panel -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🔧 ${this.t('errors.debug_tools') || 'Outils de Debug'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem;">
                            <button class="btn btn-secondary" id="open-network-btn">🌐 Network Inspector</button>
                            <button class="btn btn-secondary" id="open-console-btn">📝 Console JS</button>
                            <button class="btn btn-secondary" id="open-element-btn">🔍 Element Inspector</button>
                            <button class="btn btn-secondary" id="extract-screenshots-btn">📸 Extraire de vidéo</button>
                        </div>
                    </div>
                </div>

                ${this.renderModals()}
            </div>
        `;
    }

    renderErrors() {
        const typeFilter = this.$('#error-type-filter')?.value || 'all';
        const statusFilter = this.$('#error-status-filter')?.value || 'all';
        const search = this.$('#error-search')?.value?.toLowerCase() || '';

        let filtered = this.errors;
        if (typeFilter !== 'all') filtered = filtered.filter(e => e.type === typeFilter);
        if (statusFilter !== 'all') filtered = filtered.filter(e => e.status === statusFilter);
        if (search) {
            filtered = filtered.filter(e => 
                e.message?.toLowerCase().includes(search) || e.site?.toLowerCase().includes(search)
            );
        }

        if (filtered.length === 0) {
            return `<div class="empty-state">${this.t('errors.none') || 'Aucune erreur trouvée'}</div>`;
        }

        const typeIcons = { selector: '🎯', timeout: '⏱️', network: '🌐', captcha: '🤖', payment: '💳' };
        const statusColors = { new: 'danger', investigating: 'warning', resolved: 'success' };

        return filtered.map(error => `
            <div class="error-item" style="display: flex; gap: 1rem; padding: 1rem; border-left: 3px solid var(--${statusColors[error.status] || 'info'}-color); background: var(--card-bg); margin-bottom: 0.5rem; border-radius: var(--border-radius); cursor: pointer;" data-error-id="${error.id}">
                <div style="font-size: 1.5rem;">${typeIcons[error.type] || '❓'}</div>
                <div style="flex: 1;">
                    <div style="display: flex; justify-content: space-between; align-items: start;">
                        <div>
                            <strong>${this.escapeHtml(error.site || 'unknown')}</strong>
                            <span class="badge badge-${statusColors[error.status] || 'info'}" style="margin-left: 0.5rem;">${error.status}</span>
                        </div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">
                            ${this.formatDate(error.timestamp)}
                        </div>
                    </div>
                    <div style="margin-top: 0.25rem; color: var(--text-secondary);">${this.escapeHtml(error.message)}</div>
                    ${error.screenshot ? '<span style="font-size: 0.8rem; color: var(--primary-color);">📸 Screenshot disponible</span>' : ''}
                </div>
            </div>
        `).join('');
    }

    renderPatterns() {
        if (this.patterns.length === 0) {
            return `<div class="empty-state">${this.t('errors.no_patterns') || 'Aucun pattern détecté'}</div>`;
        }

        return this.patterns.map(pattern => `
            <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; border-bottom: 1px solid var(--border-color);">
                <div>
                    <div style="font-weight: 500;">${this.escapeHtml((pattern.pattern || pattern.message || 'Erreur inconnue').substring(0, 50))}...</div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                        ${pattern.sites ? `Sites: ${pattern.sites.slice(0, 3).join(', ')}${pattern.sites.length > 3 ? '...' : ''}` : ''}
                    </div>
                </div>
                <div style="text-align: right;">
                    <div style="font-size: 1.2rem; font-weight: bold; color: var(--danger-color);">${pattern.count}×</div>
                    <div style="font-size: 0.75rem; color: var(--text-secondary);">
                        ${pattern.lastSeen ? this.formatDate(pattern.lastSeen, { day: '2-digit', month: '2-digit' }) : ''}
                    </div>
                </div>
            </div>
        `).join('');
    }

    renderScreenshots() {
        if (this.screenshots.length === 0) {
            return `<div class="empty-state">${this.t('errors.no_screenshots') || 'Aucun screenshot'}</div>`;
        }

        return this.screenshots.map(ss => `
            <div class="screenshot-card" style="cursor: pointer; border-radius: var(--border-radius); overflow: hidden; background: var(--bg-secondary);" data-screenshot-path="${this.escapeHtml(ss.path)}" data-screenshot-site="${this.escapeHtml(ss.site || 'unknown')}">
                <div style="height: 120px; background: linear-gradient(45deg, var(--primary-color), var(--secondary-color)); display: flex; align-items: center; justify-content: center;">
                    <span style="font-size: 3rem;">📸</span>
                </div>
                <div style="padding: 0.75rem;">
                    <div style="font-weight: 500; font-size: 0.9rem;">${this.escapeHtml(ss.site || 'unknown')}</div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                        ${this.formatDate(ss.timestamp)}
                    </div>
                </div>
            </div>
        `).join('');
    }

    renderVideos() {
        if (this.videos.length === 0) {
            return `<div class="empty-state">${this.t('errors.no_videos') || 'Aucune vidéo'}</div>`;
        }

        return this.videos.map(vid => `
            <div class="video-card" style="cursor: pointer; border-radius: var(--border-radius); overflow: hidden; background: var(--bg-secondary);" data-video-path="${this.escapeHtml(vid.path)}" data-video-site="${this.escapeHtml(vid.site || 'unknown')}">
                <div style="height: 150px; background: linear-gradient(135deg, #1a1a2e, #16213e); display: flex; align-items: center; justify-content: center; position: relative;">
                    <span style="font-size: 3rem;">🎬</span>
                    <div style="position: absolute; bottom: 0.5rem; right: 0.5rem; background: rgba(0,0,0,0.7); padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.8rem;">
                        ${Math.floor((vid.duration || 0) / 60)}:${String((vid.duration || 0) % 60).padStart(2, '0')}
                    </div>
                    <div style="position: absolute; top: 0.5rem; right: 0.5rem;">
                        <span class="badge badge-${vid.status === 'success' ? 'success' : 'danger'}">${vid.status || 'unknown'}</span>
                    </div>
                </div>
                <div style="padding: 0.75rem;">
                    <div style="font-weight: 500;">${this.escapeHtml(vid.site || 'unknown')}</div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                        ${this.formatDate(vid.timestamp)}
                    </div>
                </div>
            </div>
        `).join('');
    }

    renderModals() {
        return `
            <!-- Error Details Modal -->
            <div id="error-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="error-modal"></div>
                <div class="modal-content" style="max-width: 800px; max-height: 90vh; overflow: auto;">
                    <div class="modal-header">
                        <h3 id="error-modal-title">${this.t('errors.details') || 'Détails de l\'erreur'}</h3>
                        <button class="modal-close" data-modal-close="error-modal">×</button>
                    </div>
                    <div class="modal-body" id="error-modal-content"></div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="error-modal">${this.t('action.close') || 'Fermer'}</button>
                        <button class="btn btn-success" id="mark-resolved-btn">${this.t('errors.mark_resolved') || 'Marquer résolu'}</button>
                    </div>
                </div>
            </div>

            <!-- Video Player Modal -->
            <div id="video-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="video-modal"></div>
                <div class="modal-content" style="max-width: 900px;">
                    <div class="modal-header">
                        <h3 id="video-modal-title">${this.t('errors.video_player') || 'Lecteur vidéo'}</h3>
                        <button class="modal-close" data-modal-close="video-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <video id="video-player" controls style="width: 100%; border-radius: var(--border-radius);">
                            <source id="video-source" src="" type="video/webm">
                        </video>
                        <div id="video-timeline-markers" style="margin-top: 1rem;"></div>
                    </div>
                </div>
            </div>

            <!-- Screenshot Modal -->
            <div id="screenshot-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="screenshot-modal"></div>
                <div class="modal-content" style="max-width: 1000px;">
                    <div class="modal-header">
                        <h3 id="screenshot-modal-title">${this.t('errors.screenshot_viewer') || 'Visualiseur'}</h3>
                        <button class="modal-close" data-modal-close="screenshot-modal">×</button>
                    </div>
                    <div class="modal-body" style="text-align: center;">
                        <img id="screenshot-image" src="" alt="Screenshot" style="max-width: 100%; border-radius: var(--border-radius);">
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Filters
        this.delegate('keyup', '#error-search', () => this.filterErrors());
        this.delegate('change', '#error-type-filter', () => this.filterErrors());
        this.delegate('change', '#error-status-filter', () => this.filterErrors());
        this.delegate('click', '#refresh-errors-btn', () => this.refreshErrors());

        // Error items
        this.delegate('click', '[data-error-id]', (e, target) => this.showErrorDetails(target.dataset.errorId));
        this.delegate('click', '#mark-resolved-btn', () => this.markResolved());

        // Screenshots
        this.delegate('click', '[data-screenshot-path]', (e, target) => {
            this.showScreenshot(target.dataset.screenshotPath, target.dataset.screenshotSite);
        });

        // Videos
        this.delegate('click', '[data-video-path]', (e, target) => {
            this.playVideo(target.dataset.videoPath, target.dataset.videoSite);
        });

        // Debug tools
        this.delegate('click', '#open-network-btn', () => this.showInfo('Network Inspector disponible dans les DevTools'));
        this.delegate('click', '#open-console-btn', () => this.showInfo('Console JS disponible dans les DevTools'));
        this.delegate('click', '#open-element-btn', () => this.showInfo('Element Inspector disponible dans les DevTools'));
        this.delegate('click', '#extract-screenshots-btn', () => this.showInfo('Sélectionnez une vidéo puis utilisez pause + screenshot'));

        // Modal close
        this.delegate('click', '[data-modal-close]', (e, target) => {
            const modalId = target.dataset.modalClose;
            if (modalId === 'video-modal') {
                const player = this.$('#video-player');
                if (player) player.pause();
            }
            this.$(`#${modalId}`)?.classList.add('hidden');
        });
    }

    onInit() {
        window.errorsSection = this;
    }

    filterErrors() {
        this.$('#errors-timeline').innerHTML = this.renderErrors();
    }

    async refreshErrors() {
        this.showInfo(this.t('action.refreshing') || 'Actualisation...');
        await this.loadData();
        await this.render();
        this.showSuccess(this.t('action.refreshed') || 'Données actualisées');
    }

    showErrorDetails(errorId) {
        const error = this.errors.find(e => e.id === errorId);
        if (!error) return;

        this.selectedError = error;
        const modal = this.$('#error-modal');
        const content = this.$('#error-modal-content');
        const title = this.$('#error-modal-title');

        title.textContent = `Erreur: ${error.site}`;

        content.innerHTML = `
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem;">
                <div>
                    <h4>${this.t('errors.info') || 'Informations'}</h4>
                    <table style="width: 100%; font-size: 0.9rem;">
                        <tr><td><strong>ID:</strong></td><td>${this.escapeHtml(error.id)}</td></tr>
                        <tr><td><strong>Site:</strong></td><td>${this.escapeHtml(error.site)}</td></tr>
                        <tr><td><strong>Type:</strong></td><td>${this.escapeHtml(error.type)}</td></tr>
                        <tr><td><strong>Status:</strong></td><td><span class="badge badge-${error.status === 'resolved' ? 'success' : 'warning'}">${error.status}</span></td></tr>
                        <tr><td><strong>Date:</strong></td><td>${this.formatDate(error.timestamp)}</td></tr>
                        <tr><td><strong>Run ID:</strong></td><td>${error.run_id || 'N/A'}</td></tr>
                    </table>
                </div>
                <div>
                    <h4>${this.t('errors.message') || 'Message'}</h4>
                    <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius); font-family: monospace; font-size: 0.85rem;">
                        ${this.escapeHtml(error.message)}
                    </div>
                    
                    <h4 style="margin-top: 1rem;">${this.t('errors.suggestion') || 'Suggestion de correction'}</h4>
                    <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius);">
                        ${this.getSuggestion(error)}
                    </div>
                </div>
            </div>
        `;

        modal.classList.remove('hidden');
    }

    getSuggestion(error) {
        if (error.suggestions && error.suggestions.length > 0) {
            return error.suggestions.map(s => `• ${this.escapeHtml(s)}`).join('<br>');
        }
        
        const suggestions = {
            selector: '🔧 Vérifiez que le sélecteur existe sur la page.',
            timeout: '⏰ Augmentez le timeout dans la configuration.',
            network: '🌐 Vérifiez votre connexion internet et les proxies.',
            captcha: '🤖 Vérifiez le solde de votre service CAPTCHA.',
            payment: '💳 Vérifiez les informations de carte.'
        };
        return suggestions[error.type] || '📝 Analysez les logs pour plus de détails.';
    }

    markResolved() {
        if (!this.selectedError) return;
        
        const error = this.errors.find(e => e.id === this.selectedError.id);
        if (error) {
            error.status = 'resolved';
            this.filterErrors();
            const stats = this.getStats();
            this.$('#total-errors').textContent = stats.total;
            this.$('#critical-errors').textContent = stats.critical;
            this.$('#resolved-errors').textContent = stats.resolved;
        }
        this.$('#error-modal')?.classList.add('hidden');
        this.selectedError = null;
        this.showSuccess(this.t('errors.marked_resolved') || 'Erreur marquée comme résolue');
    }

    showScreenshot(path, site) {
        const modal = this.$('#screenshot-modal');
        const image = this.$('#screenshot-image');
        const title = this.$('#screenshot-modal-title');

        title.textContent = `Screenshot: ${site}`;
        image.src = path;
        image.onerror = () => {
            image.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"><rect fill="%23333" width="100%" height="100%"/><text fill="%23666" x="50%" y="50%" text-anchor="middle">Image non disponible</text></svg>';
        };

        modal.classList.remove('hidden');
    }

    playVideo(path, site) {
        const modal = this.$('#video-modal');
        const player = this.$('#video-player');
        const source = this.$('#video-source');
        const title = this.$('#video-modal-title');

        title.textContent = `Vidéo: ${site}`;
        source.src = path;
        player.load();

        modal.classList.remove('hidden');
    }
}

// Export
window.ErrorsSection = ErrorsSection;
