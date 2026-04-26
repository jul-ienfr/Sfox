/**
 * Section Screenshots
 * Gestion des captures d'écran et vidéos de sessions
 * @extends SectionBase
 */

class ScreenshotsSection extends SectionBase {
    constructor(container) {
        super(container, 'screenshots', {
            autoRefresh: false
        });
        this.screenshots = [];
        this.videos = [];
        this.currentTab = 'screenshots';
        this.filters = {
            session_id: '',
            site: '',
            date_from: '',
            date_to: ''
        };
        this.lightbox = null;
        this.stats = {};
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadStats(),
            this.loadScreenshots(),
            this.loadVideos()
        ]);
    }

    renderContent() {
        return `
            <div class="screenshots-section">
                
                <!-- Header Stats -->
                <div class="screenshots-stats-header">
                    <div class="stat-card">
                        <span class="stat-value" id="stat-screenshots">0</span>
                        <span class="stat-label">Screenshots</span>
                    </div>
                    <div class="stat-card">
                        <span class="stat-value" id="stat-videos">0</span>
                        <span class="stat-label">Vidéos</span>
                    </div>
                    <div class="stat-card">
                        <span class="stat-value" id="stat-size">0 MB</span>
                        <span class="stat-label">Espace utilisé</span>
                    </div>
                    <div class="stat-card">
                        <span class="stat-value" id="stat-sessions">0</span>
                        <span class="stat-label">Sessions</span>
                    </div>
                </div>

                <!-- Tabs -->
                <div class="screenshots-tabs">
                    <button class="tab-btn active" data-tab="screenshots">📷 Screenshots</button>
                    <button class="tab-btn" data-tab="videos">🎬 Vidéos</button>
                </div>

                <!-- Filters -->
                <div class="screenshots-filters">
                    <input type="text" id="filter-session" class="form-control" placeholder="Session ID...">
                    <input type="text" id="filter-site" class="form-control" placeholder="Site...">
                    <input type="date" id="filter-date-from" class="form-control">
                    <input type="date" id="filter-date-to" class="form-control">
                    <button class="btn btn-secondary" id="btn-filter">🔍 Filtrer</button>
                    <button class="btn btn-secondary" id="btn-refresh">🔄 Rafraîchir</button>
                </div>

                <!-- Actions -->
                <div class="screenshots-actions">
                    <button class="btn btn-danger" id="btn-cleanup">🗑️ Nettoyer ancien</button>
                    <button class="btn btn-secondary" id="btn-export">📦 Exporter sélection</button>
                </div>

                <!-- Screenshots Gallery -->
                <div id="screenshots-gallery" class="media-gallery">
                    <p class="text-secondary text-center">Chargement...</p>
                </div>

                <!-- Videos Gallery (hidden by default) -->
                <div id="videos-gallery" class="media-gallery" style="display: none;">
                    <p class="text-secondary text-center">Chargement...</p>
                </div>

                <!-- Lightbox -->
                <div id="media-lightbox" class="lightbox hidden">
                    <div class="lightbox-backdrop"></div>
                    <div class="lightbox-content">
                        <button class="lightbox-close">×</button>
                        <button class="lightbox-prev">‹</button>
                        <div class="lightbox-media">
                            <img id="lightbox-image" src="" alt="">
                            <video id="lightbox-video" controls style="display: none;"></video>
                        </div>
                        <button class="lightbox-next">›</button>
                        <div class="lightbox-info">
                            <span id="lightbox-title"></span>
                            <span id="lightbox-counter"></span>
                        </div>
                    </div>
                </div>

                <!-- Cleanup Modal -->
                <div id="cleanup-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 400px;">
                        <div class="modal-header">
                            <h3>🗑️ Nettoyer les médias</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Supprimer les médias de plus de:</label>
                                <select id="cleanup-age" class="form-control">
                                    <option value="7">7 jours</option>
                                    <option value="14">14 jours</option>
                                    <option value="30" selected>30 jours</option>
                                    <option value="60">60 jours</option>
                                    <option value="90">90 jours</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>
                                    <input type="checkbox" id="cleanup-screenshots" checked>
                                    Screenshots
                                </label>
                            </div>
                            <div class="form-group">
                                <label>
                                    <input type="checkbox" id="cleanup-videos" checked>
                                    Vidéos
                                </label>
                            </div>
                            <p class="text-warning" style="margin-top: 1rem;">
                                ⚠️ Cette action est irréversible !
                            </p>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-danger" id="confirm-cleanup">Supprimer</button>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .screenshots-section { display: flex; flex-direction: column; gap: 1rem; }
                .screenshots-stats-header { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 1rem; }
                .screenshots-stats-header .stat-card { padding: 1rem; background: var(--bg-secondary); border-radius: 8px; text-align: center; }
                .screenshots-stats-header .stat-value { font-size: 1.5rem; font-weight: bold; color: var(--primary); display: block; }
                .screenshots-stats-header .stat-label { font-size: 0.85rem; color: var(--text-secondary); }
                .screenshots-tabs { display: flex; gap: 0.5rem; border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; }
                .tab-btn { padding: 0.5rem 1rem; background: none; border: none; cursor: pointer; border-radius: 4px 4px 0 0; color: var(--text-secondary); }
                .tab-btn.active { background: var(--bg-secondary); color: var(--text-primary); font-weight: 500; }
                .screenshots-filters { display: flex; gap: 0.5rem; flex-wrap: wrap; }
                .screenshots-filters .form-control { width: 150px; }
                .screenshots-actions { display: flex; gap: 0.5rem; }
                .media-gallery { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 1rem; }
                .media-item { position: relative; background: var(--bg-secondary); border-radius: 8px; overflow: hidden; cursor: pointer; aspect-ratio: 16/9; }
                .media-item img, .media-item video { width: 100%; height: 100%; object-fit: cover; }
                .media-item .media-overlay { position: absolute; bottom: 0; left: 0; right: 0; padding: 0.5rem; background: linear-gradient(transparent, rgba(0,0,0,0.8)); color: white; font-size: 0.8rem; }
                .media-item .media-checkbox { position: absolute; top: 0.5rem; left: 0.5rem; }
                .media-item .media-actions { position: absolute; top: 0.5rem; right: 0.5rem; display: none; gap: 0.25rem; }
                .media-item:hover .media-actions { display: flex; }
                .lightbox { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 9999; display: flex; align-items: center; justify-content: center; }
                .lightbox-backdrop { position: absolute; inset: 0; background: rgba(0,0,0,0.9); }
                .lightbox-content { position: relative; max-width: 90vw; max-height: 90vh; display: flex; flex-direction: column; align-items: center; }
                .lightbox-close { position: absolute; top: -2rem; right: 0; background: none; border: none; color: white; font-size: 2rem; cursor: pointer; z-index: 1; }
                .lightbox-prev, .lightbox-next { position: absolute; top: 50%; transform: translateY(-50%); background: rgba(255,255,255,0.2); border: none; color: white; font-size: 2rem; padding: 1rem; cursor: pointer; z-index: 1; }
                .lightbox-prev { left: -3rem; }
                .lightbox-next { right: -3rem; }
                .lightbox-media img, .lightbox-media video { max-width: 90vw; max-height: 80vh; object-fit: contain; }
                .lightbox-info { margin-top: 1rem; color: white; text-align: center; }
            </style>
        `;
    }

    // ========== API CALLS ==========

    async loadStats() {
        try {
            const data = await this.apiGet('/api/screenshots/stats');
            this.stats = data || {};
            this.renderStats();
        } catch (error) {
            console.error('[Screenshots] Erreur chargement stats:', error);
        }
    }

    async loadScreenshots() {
        try {
            const params = new URLSearchParams();
            if (this.filters.session_id) params.append('session_id', this.filters.session_id);
            if (this.filters.site) params.append('site', this.filters.site);
            if (this.filters.date_from) params.append('date_from', this.filters.date_from);
            if (this.filters.date_to) params.append('date_to', this.filters.date_to);
            
            const data = await this.apiGet(`/api/screenshots?${params}`);
            this.screenshots = Array.isArray(data) ? data : [];
            this.renderScreenshotsGallery();
        } catch (error) {
            console.error('[Screenshots] Erreur chargement screenshots:', error);
        }
    }

    async loadVideos() {
        try {
            const params = new URLSearchParams();
            if (this.filters.session_id) params.append('session_id', this.filters.session_id);
            if (this.filters.site) params.append('site', this.filters.site);
            if (this.filters.date_from) params.append('date_from', this.filters.date_from);
            if (this.filters.date_to) params.append('date_to', this.filters.date_to);
            
            const data = await this.apiGet(`/api/videos?${params}`);
            this.videos = Array.isArray(data) ? data : [];
            this.renderVideosGallery();
        } catch (error) {
            console.error('[Screenshots] Erreur chargement vidéos:', error);
        }
    }

    async deleteMedia(type, id) {
        try {
            const endpoint = type === 'screenshot' ? '/api/screenshots' : '/api/videos';
            await this.apiDelete(`${endpoint}/${id}`);
            this.showSuccess('Média supprimé');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors de la suppression');
        }
    }

    async cleanup(options) {
        try {
            const data = await this.apiPost('/api/screenshots/cleanup', options);
            this.showSuccess(`${data.deleted || 0} fichiers supprimés`);
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors du nettoyage');
        }
    }

    async downloadMedia(type, id) {
        try {
            const endpoint = type === 'screenshot' ? '/api/screenshots' : '/api/videos';
            window.open(`${endpoint}/${id}/download`, '_blank');
        } catch (error) {
            this.showToastError('Erreur lors du téléchargement');
        }
    }

    // ========== RENDERING ==========

    renderStats() {
        const screenshotsEl = this.$('#stat-screenshots');
        const videosEl = this.$('#stat-videos');
        const sizeEl = this.$('#stat-size');
        const sessionsEl = this.$('#stat-sessions');
        
        if (screenshotsEl) screenshotsEl.textContent = this.stats.screenshots_count || 0;
        if (videosEl) videosEl.textContent = this.stats.videos_count || 0;
        if (sizeEl) sizeEl.textContent = this.formatSize(this.stats.total_size || 0);
        if (sessionsEl) sessionsEl.textContent = this.stats.sessions_count || 0;
    }

    renderScreenshotsGallery() {
        const container = this.$('#screenshots-gallery');
        if (!container) return;
        
        if (this.screenshots.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center" style="grid-column: 1/-1;">Aucun screenshot</p>';
            return;
        }
        
        container.innerHTML = this.screenshots.map((s, i) => `
            <div class="media-item" data-type="screenshot" data-id="${s.id}" data-index="${i}">
                <input type="checkbox" class="media-checkbox" data-id="${s.id}">
                <img src="${s.thumbnail_url || s.url}" alt="${this.escapeHtml(s.filename)}" loading="lazy">
                <div class="media-overlay">
                    <div>${this.escapeHtml(s.site || 'Unknown')}</div>
                    <div>${this.timeAgo(s.created_at)}</div>
                </div>
                <div class="media-actions">
                    <button class="btn btn-sm" data-action="download" data-type="screenshot" data-id="${s.id}">⬇️</button>
                    <button class="btn btn-sm btn-danger" data-action="delete" data-type="screenshot" data-id="${s.id}">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    renderVideosGallery() {
        const container = this.$('#videos-gallery');
        if (!container) return;
        
        if (this.videos.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center" style="grid-column: 1/-1;">Aucune vidéo</p>';
            return;
        }
        
        container.innerHTML = this.videos.map((v, i) => `
            <div class="media-item" data-type="video" data-id="${v.id}" data-index="${i}">
                <input type="checkbox" class="media-checkbox" data-id="${v.id}">
                <video src="${v.url}" preload="metadata"></video>
                <div class="media-overlay">
                    <div>${this.escapeHtml(v.site || 'Unknown')} • ${this.formatDuration(v.duration)}</div>
                    <div>${this.timeAgo(v.created_at)}</div>
                </div>
                <div class="media-actions">
                    <button class="btn btn-sm" data-action="download" data-type="video" data-id="${v.id}">⬇️</button>
                    <button class="btn btn-sm btn-danger" data-action="delete" data-type="video" data-id="${v.id}">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    // ========== LIGHTBOX ==========

    openLightbox(type, index) {
        const items = type === 'screenshot' ? this.screenshots : this.videos;
        if (!items[index]) return;
        
        this.lightbox = { type, index, items };
        this.updateLightbox();
        this.$('#media-lightbox')?.classList.remove('hidden');
    }

    updateLightbox() {
        if (!this.lightbox) return;
        
        const { type, index, items } = this.lightbox;
        const item = items[index];
        
        const imageEl = this.$('#lightbox-image');
        const videoEl = this.$('#lightbox-video');
        const titleEl = this.$('#lightbox-title');
        const counterEl = this.$('#lightbox-counter');
        
        if (type === 'screenshot') {
            if (imageEl) {
                imageEl.src = item.url;
                imageEl.style.display = 'block';
            }
            if (videoEl) videoEl.style.display = 'none';
        } else {
            if (videoEl) {
                videoEl.src = item.url;
                videoEl.style.display = 'block';
            }
            if (imageEl) imageEl.style.display = 'none';
        }
        
        if (titleEl) titleEl.textContent = item.filename || item.site || 'Media';
        if (counterEl) counterEl.textContent = `${index + 1} / ${items.length}`;
    }

    closeLightbox() {
        this.$('#media-lightbox')?.classList.add('hidden');
        const videoEl = this.$('#lightbox-video');
        if (videoEl) videoEl.pause();
        this.lightbox = null;
    }

    navigateLightbox(direction) {
        if (!this.lightbox) return;
        
        const { items } = this.lightbox;
        let newIndex = this.lightbox.index + direction;
        
        if (newIndex < 0) newIndex = items.length - 1;
        if (newIndex >= items.length) newIndex = 0;
        
        this.lightbox.index = newIndex;
        this.updateLightbox();
    }

    // ========== HELPERS ==========

    formatSize(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    formatDuration(seconds) {
        if (!seconds) return '0:00';
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins}:${secs.toString().padStart(2, '0')}`;
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        // Tabs
        this.delegate('click', '.tab-btn', (e, target) => {
            const tab = target.dataset.tab;
            this.switchTab(tab);
        });
        
        // Filters
        this.delegate('click', '#btn-filter', () => this.applyFilters());
        this.delegate('click', '#btn-refresh', () => this.loadData());
        
        // Actions
        this.delegate('click', '#btn-cleanup', () => this.openCleanupModal());
        this.delegate('click', '#btn-export', () => this.exportSelection());
        
        // Modal
        this.delegate('click', '.modal-close, .modal-backdrop', () => {
            this.$('#cleanup-modal')?.classList.add('hidden');
        });
        this.delegate('click', '#confirm-cleanup', () => this.confirmCleanup());
        
        // Media items
        this.delegate('click', '.media-item', (e, target) => {
            if (target.closest('.media-checkbox') || target.closest('.media-actions')) return;
            const item = target.closest('.media-item');
            if (item) {
                const type = item.dataset.type;
                const index = parseInt(item.dataset.index);
                this.openLightbox(type, index);
            }
        });
        
        // Media actions
        this.delegate('click', '[data-action="download"]', (e, target) => {
            e.stopPropagation();
            this.downloadMedia(target.dataset.type, target.dataset.id);
        });
        
        this.delegate('click', '[data-action="delete"]', (e, target) => {
            e.stopPropagation();
            if (confirm('Supprimer ce média ?')) {
                this.deleteMedia(target.dataset.type, target.dataset.id);
            }
        });
        
        // Lightbox
        this.delegate('click', '.lightbox-backdrop, .lightbox-close', () => this.closeLightbox());
        this.delegate('click', '.lightbox-prev', () => this.navigateLightbox(-1));
        this.delegate('click', '.lightbox-next', () => this.navigateLightbox(1));
        
        // Keyboard navigation
        document.addEventListener('keydown', (e) => {
            if (!this.lightbox) return;
            if (e.key === 'Escape') this.closeLightbox();
            if (e.key === 'ArrowLeft') this.navigateLightbox(-1);
            if (e.key === 'ArrowRight') this.navigateLightbox(1);
        });
    }

    switchTab(tab) {
        this.currentTab = tab;
        
        this.$$('.tab-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.tab === tab);
        });
        
        const screenshotsGallery = this.$('#screenshots-gallery');
        const videosGallery = this.$('#videos-gallery');
        
        if (screenshotsGallery) screenshotsGallery.style.display = tab === 'screenshots' ? 'grid' : 'none';
        if (videosGallery) videosGallery.style.display = tab === 'videos' ? 'grid' : 'none';
    }

    applyFilters() {
        this.filters.session_id = this.$('#filter-session')?.value || '';
        this.filters.site = this.$('#filter-site')?.value || '';
        this.filters.date_from = this.$('#filter-date-from')?.value || '';
        this.filters.date_to = this.$('#filter-date-to')?.value || '';
        
        if (this.currentTab === 'screenshots') {
            this.loadScreenshots();
        } else {
            this.loadVideos();
        }
    }

    openCleanupModal() {
        this.$('#cleanup-modal')?.classList.remove('hidden');
    }

    async confirmCleanup() {
        const age = parseInt(this.$('#cleanup-age')?.value) || 30;
        const includeScreenshots = this.$('#cleanup-screenshots')?.checked ?? true;
        const includeVideos = this.$('#cleanup-videos')?.checked ?? true;
        
        await this.cleanup({
            older_than_days: age,
            include_screenshots: includeScreenshots,
            include_videos: includeVideos
        });
        
        this.$('#cleanup-modal')?.classList.add('hidden');
    }

    exportSelection() {
        const checkboxes = this.$$('.media-checkbox:checked');
        const ids = Array.from(checkboxes).map(cb => cb.dataset.id);
        
        if (ids.length === 0) {
            this.showWarning('Sélectionnez au moins un média');
            return;
        }
        
        this.showInfo(`Export de ${ids.length} fichiers...`);
        // TODO: Implement bulk export
    }
}

// Export
window.ScreenshotsSection = ScreenshotsSection;
window.screenshotsSection = null;
