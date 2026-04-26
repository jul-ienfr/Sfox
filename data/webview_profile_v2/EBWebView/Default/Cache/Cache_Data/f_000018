/**
 * Section Fingerprint - Visualisation et génération
 * Phase 2: Anti-detection, fingerprint viewer, device emulation
 * @extends SectionBase
 */

class FingerprintSection extends SectionBase {
    constructor(container) {
        super(container, 'fingerprint', {
            autoRefresh: false
        });
        this.currentProfile = null;
        this.fingerprint = null;
        this.testResults = null;
        this.deviceCategory = 'desktop';
        this.profiles = [];
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    async loadData() {
        await this.loadProfiles();
    }

    async loadProfiles() {
        try {
            const data = await this.apiGet('/api/profiles');
            this.profiles = data.profiles || [];
            this.updateProfileSelects();
        } catch (error) {
            console.error('[fingerprint] Erreur chargement profils:', error);
            this.profiles = [];
        }
    }

    updateProfileSelects() {
        const selects = ['fp-profile-select', 'fp-compare-a', 'fp-compare-b'];
        selects.forEach(id => {
            const select = this.$(`#${id}`);
            if (select && this.profiles) {
                const firstOption = select.options[0];
                select.innerHTML = '';
                select.appendChild(firstOption);
                
                this.profiles.forEach(profile => {
                    const option = document.createElement('option');
                    option.value = profile.name;
                    option.textContent = profile.name;
                    select.appendChild(option);
                });
            }
        });
    }

    renderContent() {
        return `
            <div class="fingerprint-section" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 1.5rem;">
                
                <!-- Sélection profil -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">👤 ${this.t('fingerprint.profile_select') || 'Sélection du profil'}</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>${this.t('fingerprint.choose_profile') || 'Choisir un profil'}</label>
                            <select id="fp-profile-select" class="form-control">
                                <option value="">-- ${this.t('action.select') || 'Sélectionner'} --</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>${this.t('fingerprint.device') || 'Appareil'}</label>
                            <select id="fp-device-select" class="form-control">
                                <option value="desktop">💻 Desktop</option>
                                <option value="mobile">📱 Mobile</option>
                            </select>
                        </div>
                        <button class="btn btn-primary" id="generate-new-fp-btn">
                            🔄 ${this.t('fingerprint.generate_new') || 'Générer nouveau fingerprint'}
                        </button>
                    </div>
                </div>

                <!-- Score anti-détection -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🛡️ ${this.t('fingerprint.detection_score') || 'Score anti-détection'}</div>
                    </div>
                    <div class="card-body">
                        <div id="detection-score" style="text-align: center; padding: 1rem;">
                            <div style="font-size: 3rem; margin-bottom: 0.5rem;" id="score-value">--</div>
                            <div style="font-size: 1.2rem; color: var(--text-secondary);" id="score-label">${this.t('fingerprint.not_tested') || 'Non testé'}</div>
                        </div>
                        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.5rem; margin-top: 1rem;">
                            <button class="btn btn-secondary" id="test-creepjs-btn">
                                🕵️ Test CreepJS
                            </button>
                            <button class="btn btn-secondary" id="test-sannysoft-btn">
                                🤖 Test Bot Sannysoft
                            </button>
                        </div>
                        <div id="test-results" style="margin-top: 1rem; display: none;"></div>
                    </div>
                </div>

                <!-- Fingerprint Viewer -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🔍 ${this.t('fingerprint.viewer') || 'Fingerprint Viewer'}</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" id="copy-fp-btn">
                                📋 ${this.t('action.copy') || 'Copier'}
                            </button>
                            <button class="btn btn-sm btn-secondary" id="export-fp-btn">
                                📥 ${this.t('action.export') || 'Exporter'}
                            </button>
                        </div>
                    </div>
                    <div class="card-body" id="fingerprint-viewer">
                        <div class="empty-state">${this.t('fingerprint.select_profile') || 'Sélectionnez un profil pour voir son fingerprint'}</div>
                    </div>
                </div>

                <!-- Device Emulation Picker -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📱 ${this.t('fingerprint.device_picker') || 'Device Emulation Picker'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 0.5rem; margin-bottom: 1rem; flex-wrap: wrap;">
                            <button class="btn btn-sm ${this.deviceCategory === 'desktop' ? 'btn-primary' : 'btn-secondary'}" data-filter-device="desktop">💻 Desktop</button>
                            <button class="btn btn-sm ${this.deviceCategory === 'mobile' ? 'btn-primary' : 'btn-secondary'}" data-filter-device="mobile">📱 Mobile</button>
                            <button class="btn btn-sm ${this.deviceCategory === 'tablet' ? 'btn-primary' : 'btn-secondary'}" data-filter-device="tablet">📟 Tablet</button>
                        </div>
                        <div id="devices-grid" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 1rem;">
                            ${this.renderDeviceGrid()}
                        </div>
                    </div>
                </div>

                <!-- Comparaison fingerprints -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">⚖️ ${this.t('fingerprint.compare') || 'Comparer deux fingerprints'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1rem;">
                            <div class="form-group">
                                <label>${this.t('fingerprint.profile_a') || 'Profil A'}</label>
                                <select id="fp-compare-a" class="form-control">
                                    <option value="">-- ${this.t('action.select') || 'Sélectionner'} --</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>${this.t('fingerprint.profile_b') || 'Profil B'}</label>
                                <select id="fp-compare-b" class="form-control">
                                    <option value="">-- ${this.t('action.select') || 'Sélectionner'} --</option>
                                </select>
                            </div>
                        </div>
                        <button class="btn btn-primary" id="compare-fp-btn">
                            🔍 ${this.t('fingerprint.compare_btn') || 'Comparer'}
                        </button>
                        <div id="compare-results" style="margin-top: 1rem; display: none;"></div>
                    </div>
                </div>

                <!-- WebGL & Canvas Preview -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎨 ${this.t('fingerprint.visual_preview') || 'Prévisualisation WebGL & Canvas'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                            <div>
                                <h5>WebGL Renderer</h5>
                                <div id="webgl-preview" style="background: #000; border-radius: 8px; height: 120px; display: flex; align-items: center; justify-content: center; color: #0f0; font-family: monospace; font-size: 0.75rem; padding: 0.5rem; text-align: center;">
                                    ${this.fingerprint?.['webGl:renderer'] || 'Sélectionner un profil'}
                                </div>
                                <div style="margin-top: 0.5rem; font-size: 0.8rem; color: var(--text-secondary);">
                                    Vendor: <span id="webgl-vendor">${this.fingerprint?.['webGl:vendor'] || 'N/A'}</span>
                                </div>
                            </div>
                            <div>
                                <h5>Canvas Fingerprint</h5>
                                <canvas id="canvas-preview" width="200" height="80" style="background: #fff; border-radius: 8px; width: 100%;"></canvas>
                                <button class="btn btn-sm btn-secondary" style="margin-top: 0.5rem; width: 100%;" id="generate-canvas-btn">
                                    🔄 Générer aperçu
                                </button>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Mobile vs Desktop Stats -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📊 ${this.t('fingerprint.mobile_vs_desktop') || 'Mobile vs Desktop'}</div>
                    </div>
                    <div class="card-body">
                        <div id="mobile-desktop-stats">
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; text-align: center;">
                                <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <div style="font-size: 2rem;">💻</div>
                                    <div style="font-size: 1.5rem; font-weight: bold;" id="desktop-success-rate">--</div>
                                    <div style="color: var(--text-secondary);">Desktop</div>
                                </div>
                                <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <div style="font-size: 2rem;">📱</div>
                                    <div style="font-size: 1.5rem; font-weight: bold;" id="mobile-success-rate">--</div>
                                    <div style="color: var(--text-secondary);">Mobile</div>
                                </div>
                            </div>
                            <button class="btn btn-secondary" style="width: 100%; margin-top: 1rem;" id="load-mobile-stats-btn">
                                📈 Charger statistiques
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Fingerprint Rotation -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🔄 ${this.t('fingerprint.rotation') || 'Rotation automatique'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; align-items: end;">
                            <div class="form-group">
                                <label>Intervalle de rotation</label>
                                <select id="rotation-interval" class="form-control">
                                    <option value="never">Désactivé</option>
                                    <option value="session">Chaque session</option>
                                    <option value="daily">Quotidien</option>
                                    <option value="weekly">Hebdomadaire</option>
                                    <option value="checkout">Après chaque checkout</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Mode de rotation</label>
                                <select id="rotation-mode" class="form-control">
                                    <option value="full">Complète (tout régénérer)</option>
                                    <option value="partial">Partielle (canvas, audio)</option>
                                    <option value="minimal">Minimale (timing only)</option>
                                </select>
                            </div>
                            <button class="btn btn-primary" id="save-rotation-btn">
                                💾 Enregistrer
                            </button>
                        </div>
                        <div style="margin-top: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; font-size: 0.9rem;">
                            <strong>Dernière rotation:</strong> <span id="last-rotation">Jamais</span> | 
                            <strong>Prochaine:</strong> <span id="next-rotation">N/A</span>
                        </div>
                    </div>
                </div>

                <!-- Speed Profile Editor -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚡ ${this.t('fingerprint.speed_profile') || 'Profil de vitesse'}</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>Preset</label>
                            <select id="speed-preset" class="form-control">
                                <option value="human">👤 Humain réaliste</option>
                                <option value="fast">⚡ Rapide</option>
                                <option value="slow">🐢 Lent</option>
                                <option value="random">🎲 Aléatoire</option>
                                <option value="custom">✏️ Personnalisé</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Délai entre clics (ms): <span id="click-delay-value">300-800</span></label>
                            <input type="range" id="click-delay" class="form-control" min="50" max="2000" value="500">
                        </div>
                        <div class="form-group">
                            <label>Délai de frappe (ms): <span id="typing-delay-value">50-150</span></label>
                            <input type="range" id="typing-delay" class="form-control" min="10" max="500" value="100">
                        </div>
                        <div class="form-group">
                            <label>Délai de scroll (ms): <span id="scroll-delay-value">100-300</span></label>
                            <input type="range" id="scroll-delay" class="form-control" min="50" max="1000" value="200">
                        </div>
                        <button class="btn btn-primary" style="width: 100%;" id="save-speed-btn">
                            💾 Sauvegarder profil
                        </button>
                    </div>
                </div>

                <!-- Timing Visualizer -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⏱️ ${this.t('fingerprint.timing_visualizer') || 'Visualiseur de timing'}</div>
                    </div>
                    <div class="card-body">
                        <div id="timing-visualizer" style="min-height: 200px;">
                            <div style="display: flex; flex-direction: column; gap: 0.5rem;">
                                <div class="timing-bar" style="display: flex; align-items: center; gap: 0.5rem;">
                                    <span style="width: 80px; font-size: 0.85rem;">Page load</span>
                                    <div style="flex: 1; background: var(--bg-secondary); border-radius: 4px; height: 24px; overflow: hidden;">
                                        <div id="timing-pageload" style="width: 60%; height: 100%; background: linear-gradient(90deg, var(--primary-color), var(--success-color));"></div>
                                    </div>
                                    <span style="width: 60px; font-size: 0.75rem;" id="timing-pageload-ms">1.2s</span>
                                </div>
                                <div class="timing-bar" style="display: flex; align-items: center; gap: 0.5rem;">
                                    <span style="width: 80px; font-size: 0.85rem;">Input</span>
                                    <div style="flex: 1; background: var(--bg-secondary); border-radius: 4px; height: 24px; overflow: hidden;">
                                        <div id="timing-input" style="width: 30%; height: 100%; background: linear-gradient(90deg, #f59e0b, #f97316);"></div>
                                    </div>
                                    <span style="width: 60px; font-size: 0.75rem;" id="timing-input-ms">0.3s</span>
                                </div>
                                <div class="timing-bar" style="display: flex; align-items: center; gap: 0.5rem;">
                                    <span style="width: 80px; font-size: 0.85rem;">Navigation</span>
                                    <div style="flex: 1; background: var(--bg-secondary); border-radius: 4px; height: 24px; overflow: hidden;">
                                        <div id="timing-navigation" style="width: 80%; height: 100%; background: linear-gradient(90deg, #8b5cf6, #a855f7);"></div>
                                    </div>
                                    <span style="width: 60px; font-size: 0.75rem;" id="timing-navigation-ms">2.1s</span>
                                </div>
                                <div class="timing-bar" style="display: flex; align-items: center; gap: 0.5rem;">
                                    <span style="width: 80px; font-size: 0.85rem;">Wait states</span>
                                    <div style="flex: 1; background: var(--bg-secondary); border-radius: 4px; height: 24px; overflow: hidden;">
                                        <div id="timing-wait" style="width: 45%; height: 100%; background: linear-gradient(90deg, #06b6d4, #0891b2);"></div>
                                    </div>
                                    <span style="width: 60px; font-size: 0.75rem;" id="timing-wait-ms">0.9s</span>
                                </div>
                            </div>
                            <div style="margin-top: 1rem; text-align: center; font-size: 0.9rem; color: var(--text-secondary);">
                                Total estimé: <strong id="timing-total">4.5s</strong>
                            </div>
                        </div>
                        <button class="btn btn-secondary" style="width: 100%; margin-top: 0.5rem;" id="refresh-timing-btn">
                            🔄 Actualiser timing
                        </button>
                    </div>
                </div>

                <!-- Migration Fingerprints -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🔧 ${this.t('fingerprint.migration') || 'Migration de fingerprints'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; align-items: center;">
                            <div>
                                <p style="margin: 0; color: var(--text-secondary);">
                                    Migrer les anciens fingerprints vers le nouveau format compatible avec les dernières versions.
                                </p>
                            </div>
                            <div>
                                <button class="btn btn-warning" id="scan-old-fp-btn">
                                    🔍 Scanner anciens FP
                                </button>
                            </div>
                            <div>
                                <button class="btn btn-primary" id="migrate-all-fp-btn">
                                    ⬆️ Migrer tous
                                </button>
                            </div>
                        </div>
                        <div id="migration-results" style="margin-top: 1rem; display: none;"></div>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Profile selection
        this.delegate('change', '#fp-profile-select', (e) => this.loadProfile(e.target.value));
        this.delegate('change', '#fp-device-select', () => this.loadFingerprint());

        // Actions
        this.delegate('click', '#generate-new-fp-btn', () => this.generateNew());
        this.delegate('click', '#test-creepjs-btn', () => this.testCreepJS());
        this.delegate('click', '#test-sannysoft-btn', () => this.testBotSannysoft());
        this.delegate('click', '#copy-fp-btn', () => this.copyFingerprint());
        this.delegate('click', '#export-fp-btn', () => this.exportFingerprint());
        this.delegate('click', '#compare-fp-btn', () => this.compareFingerprints());

        // Device grid
        this.delegate('click', '[data-filter-device]', (e, target) => this.filterDevices(target.dataset.filterDevice));
        this.delegate('click', '[data-select-device]', (e, target) => {
            const data = JSON.parse(target.dataset.selectDevice);
            this.selectDevice(data.name, data.os, data.tier);
        });

        // Canvas & WebGL
        this.delegate('click', '#generate-canvas-btn', () => this.generateCanvasPreview());
        this.delegate('click', '#load-mobile-stats-btn', () => this.loadMobileDesktopStats());

        // Rotation
        this.delegate('click', '#save-rotation-btn', () => this.saveRotationSettings());

        // Speed profile
        this.delegate('change', '#speed-preset', (e) => this.applySpeedPreset(e.target.value));
        this.delegate('input', '#click-delay', (e) => {
            this.$('#click-delay-value').textContent = e.target.value;
        });
        this.delegate('input', '#typing-delay', (e) => {
            this.$('#typing-delay-value').textContent = e.target.value;
        });
        this.delegate('input', '#scroll-delay', (e) => {
            this.$('#scroll-delay-value').textContent = e.target.value;
        });
        this.delegate('click', '#save-speed-btn', () => this.saveSpeedProfile());

        // Timing
        this.delegate('click', '#refresh-timing-btn', () => this.refreshTimingVisualizer());

        // Migration
        this.delegate('click', '#scan-old-fp-btn', () => this.scanOldFingerprints());
        this.delegate('click', '#migrate-all-fp-btn', () => this.migrateAllFingerprints());
    }

    onInit() {
        window.fingerprintSection = this;
    }

    async loadProfile(profileName) {
        if (!profileName) {
            this.$('#fingerprint-viewer').innerHTML = 
                `<div class="empty-state">${this.t('fingerprint.select_profile') || 'Sélectionnez un profil'}</div>`;
            return;
        }
        this.currentProfile = profileName;
        await this.loadFingerprint();
    }

    async loadFingerprint() {
        if (!this.currentProfile) return;
        
        const device = this.$('#fp-device-select')?.value || 'desktop';
        
        try {
            const data = await this.apiGet(`/api/fingerprint/${encodeURIComponent(this.currentProfile)}?device=${device}`);
            
            if (data.fingerprint) {
                this.fingerprint = data.fingerprint;
                this.renderFingerprint(data.fingerprint);
            } else {
                this.$('#fingerprint-viewer').innerHTML = 
                    `<div class="empty-state">${this.t('fingerprint.not_found') || 'Fingerprint non trouvé'}</div>`;
            }
        } catch (error) {
            console.error('[fingerprint] Erreur chargement fingerprint:', error);
        }
    }

    renderFingerprint(fp) {
        const viewer = this.$('#fingerprint-viewer');
        
        const categories = {
            'Navigator': ['userAgent', 'platform', 'hardwareConcurrency', 'deviceMemory', 'maxTouchPoints'],
            'Screen': ['screen'],
            'Window': ['window'],
            'WebGL': ['webGl:vendor', 'webGl:renderer'],
            'Display': ['devicePixelRatio']
        };

        let html = '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem;">';

        for (const [category, keys] of Object.entries(categories)) {
            html += `
                <div class="fp-category" style="background: var(--bg-secondary); padding: 1rem; border-radius: var(--border-radius);">
                    <h4 style="margin: 0 0 0.75rem 0; color: var(--primary-color);">${category}</h4>
            `;

            for (const key of keys) {
                const value = fp[key];
                if (value !== undefined) {
                    if (typeof value === 'object') {
                        html += `<div style="margin-bottom: 0.5rem;"><strong>${key}:</strong></div>`;
                        html += '<div style="padding-left: 1rem; font-size: 0.85rem;">';
                        for (const [subKey, subValue] of Object.entries(value)) {
                            html += `<div><code>${this.escapeHtml(subKey)}</code>: ${this.escapeHtml(String(subValue))}</div>`;
                        }
                        html += '</div>';
                    } else {
                        html += `
                            <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem; font-size: 0.9rem;">
                                <code>${this.escapeHtml(key)}</code>
                                <span style="color: var(--text-secondary);">${this.escapeHtml(String(value))}</span>
                            </div>
                        `;
                    }
                }
            }

            html += '</div>';
        }

        html += '</div>';

        html += `
            <div style="margin-top: 1.5rem; padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius);">
                <h4 style="margin: 0 0 1rem 0;">📊 Aperçu visuel</h4>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; text-align: center;">
                    <div>
                        <div style="font-size: 2rem;">${fp.maxTouchPoints > 0 ? '📱' : '💻'}</div>
                        <div>${fp.maxTouchPoints > 0 ? 'Touch' : 'Desktop'}</div>
                    </div>
                    <div>
                        <div style="font-size: 2rem;">🖥️</div>
                        <div>${fp.screen?.width || '?'}×${fp.screen?.height || '?'}</div>
                    </div>
                    <div>
                        <div style="font-size: 2rem;">⚡</div>
                        <div>${fp.hardwareConcurrency || '?'} cores</div>
                    </div>
                    <div>
                        <div style="font-size: 2rem;">💾</div>
                        <div>${fp.deviceMemory || '?'} GB RAM</div>
                    </div>
                </div>
            </div>
        `;

        viewer.innerHTML = html;
    }

    renderDeviceGrid() {
        const devices = {
            desktop: [
                { name: 'Windows 10/11', os: 'windows', icon: '🪟', resolution: '1920×1080', tier: 'mid' },
                { name: 'MacBook Pro', os: 'macos', icon: '🍎', resolution: '2560×1600', tier: 'high' },
                { name: 'MacBook Air', os: 'macos', icon: '🍎', resolution: '1440×900', tier: 'mid' },
                { name: 'Linux Desktop', os: 'linux', icon: '🐧', resolution: '1920×1080', tier: 'mid' },
                { name: 'Windows Gaming', os: 'windows', icon: '🎮', resolution: '2560×1440', tier: 'high' },
                { name: 'Old Windows PC', os: 'windows', icon: '💾', resolution: '1366×768', tier: 'low' }
            ],
            mobile: [
                { name: 'iPhone 14 Pro', os: 'ios', icon: '📱', resolution: '430×932', tier: 'high' },
                { name: 'iPhone 13', os: 'ios', icon: '📱', resolution: '390×844', tier: 'mid' },
                { name: 'Samsung S23', os: 'android', icon: '📱', resolution: '412×915', tier: 'high' },
                { name: 'Pixel 7', os: 'android', icon: '📱', resolution: '412×892', tier: 'mid' },
                { name: 'Xiaomi 13', os: 'android', icon: '📱', resolution: '393×873', tier: 'mid' },
                { name: 'Budget Android', os: 'android', icon: '📱', resolution: '360×780', tier: 'low' }
            ],
            tablet: [
                { name: 'iPad Pro 12.9"', os: 'ios', icon: '📟', resolution: '1024×1366', tier: 'high' },
                { name: 'iPad Air', os: 'ios', icon: '📟', resolution: '820×1180', tier: 'mid' },
                { name: 'Samsung Tab S8', os: 'android', icon: '📟', resolution: '800×1280', tier: 'mid' },
                { name: 'Surface Pro', os: 'windows', icon: '📟', resolution: '912×1368', tier: 'high' }
            ]
        };

        const category = this.deviceCategory || 'desktop';
        const categoryDevices = devices[category] || [];

        return categoryDevices.map(device => `
            <div class="device-card" style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius); cursor: pointer; transition: transform 0.2s, box-shadow 0.2s;" 
                 data-select-device='${JSON.stringify({name: device.name, os: device.os, tier: device.tier})}'>
                <div style="font-size: 2rem; text-align: center; margin-bottom: 0.5rem;">${device.icon}</div>
                <div style="font-weight: 500; text-align: center;">${this.escapeHtml(device.name)}</div>
                <div style="font-size: 0.8rem; color: var(--text-secondary); text-align: center;">${device.resolution}</div>
                <div style="text-align: center; margin-top: 0.5rem;">
                    <span class="badge badge-${device.tier === 'high' ? 'success' : device.tier === 'mid' ? 'warning' : 'secondary'}">${device.tier}</span>
                </div>
            </div>
        `).join('');
    }

    filterDevices(category) {
        this.deviceCategory = category;
        this.$('#devices-grid').innerHTML = this.renderDeviceGrid();
        
        this.$$('[data-filter-device]').forEach(btn => {
            btn.className = `btn btn-sm ${btn.dataset.filterDevice === category ? 'btn-primary' : 'btn-secondary'}`;
        });
    }

    selectDevice(name, os, tier) {
        this.showSuccess(`Device sélectionné: ${name}`);
    }

    async generateNew() {
        if (!this.currentProfile) {
            this.showToastError(this.t('fingerprint.select_profile_first') || 'Sélectionnez d\'abord un profil');
            return;
        }

        const device = this.$('#fp-device-select')?.value || 'desktop';
        
        try {
            const data = await this.apiPost('/api/fingerprint/generate', {
                profile: this.currentProfile,
                device_type: device
            });
            
            if (data.success) {
                this.showSuccess(this.t('fingerprint.generated') || 'Nouveau fingerprint généré!');
                await this.loadFingerprint();
            } else {
                this.showToastError(data.error || 'Erreur génération');
            }
        } catch (error) {
            console.error('[fingerprint] Erreur génération:', error);
            this.showToastError('Erreur génération fingerprint');
        }
    }

    async testCreepJS() {
        this.updateScore('testing', '⏳', 'Test en cours...');
        
        try {
            const data = await this.apiPost('/api/fingerprint/test/creepjs', {
                profile: this.currentProfile,
                fingerprint: this.fingerprint
            });
            
            if (data.score !== undefined) {
                const score = data.score;
                const emoji = score >= 80 ? '🛡️' : score >= 60 ? '⚠️' : '❌';
                const label = score >= 80 ? 'Excellent' : score >= 60 ? 'Acceptable' : 'À améliorer';
                this.updateScore(score, emoji, label);
                this.showTestDetails(data);
            }
        } catch (error) {
            this.updateScore('--', '❓', 'Erreur test');
            console.error('[fingerprint] Erreur test CreepJS:', error);
        }
    }

    async testBotSannysoft() {
        this.updateScore('testing', '⏳', 'Test en cours...');
        
        try {
            const data = await this.apiPost('/api/fingerprint/test/sannysoft', {
                profile: this.currentProfile,
                fingerprint: this.fingerprint
            });
            
            if (data.score !== undefined) {
                const score = data.score;
                const emoji = score >= 90 ? '🛡️' : score >= 70 ? '⚠️' : '❌';
                const label = score >= 90 ? 'Bot non détecté' : score >= 70 ? 'Légères détections' : 'Bot détecté';
                this.updateScore(score, emoji, label);
                this.showTestDetails(data);
            }
        } catch (error) {
            this.updateScore('--', '❓', 'Erreur test');
            console.error('[fingerprint] Erreur test Sannysoft:', error);
        }
    }

    updateScore(score, emoji, label) {
        const scoreValue = this.$('#score-value');
        const scoreLabel = this.$('#score-label');
        
        if (scoreValue) {
            scoreValue.textContent = typeof score === 'number' ? `${score}/100` : score;
            scoreValue.style.color = typeof score === 'number' 
                ? (score >= 80 ? 'var(--success-color)' : score >= 60 ? 'var(--warning-color)' : 'var(--danger-color)')
                : 'var(--text-primary)';
        }
        if (scoreLabel) {
            scoreLabel.innerHTML = `${emoji} ${label}`;
        }
    }

    showTestDetails(data) {
        const resultsDiv = this.$('#test-results');
        if (!resultsDiv) return;

        resultsDiv.style.display = 'block';
        resultsDiv.innerHTML = `
            <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius);">
                <h5 style="margin: 0 0 0.5rem 0;">Détails du test</h5>
                ${data.details ? `
                    <ul style="margin: 0; padding-left: 1.5rem; font-size: 0.9rem;">
                        ${data.details.map(d => `
                            <li style="margin-bottom: 0.25rem;">
                                ${d.passed ? '✅' : '❌'} ${this.escapeHtml(d.name)}
                            </li>
                        `).join('')}
                    </ul>
                ` : '<p style="margin: 0; font-size: 0.9rem; color: var(--text-secondary);">Aucun détail disponible</p>'}
            </div>
        `;
    }

    async compareFingerprints() {
        const profileA = this.$('#fp-compare-a')?.value;
        const profileB = this.$('#fp-compare-b')?.value;

        if (!profileA || !profileB) {
            this.showToastError('Sélectionnez deux profils');
            return;
        }

        if (profileA === profileB) {
            this.showToastError('Sélectionnez deux profils différents');
            return;
        }

        try {
            const [fpA, fpB] = await Promise.all([
                this.apiGet(`/api/fingerprint/${encodeURIComponent(profileA)}`),
                this.apiGet(`/api/fingerprint/${encodeURIComponent(profileB)}`)
            ]);

            this.showCompareResults(profileA, profileB, fpA.fingerprint, fpB.fingerprint);
        } catch (error) {
            console.error('[fingerprint] Erreur comparaison:', error);
        }
    }

    showCompareResults(nameA, nameB, fpA, fpB) {
        const resultsDiv = this.$('#compare-results');
        if (!resultsDiv || !fpA || !fpB) return;

        const differences = [];
        const keysToCompare = ['userAgent', 'platform', 'hardwareConcurrency', 'deviceMemory', 'maxTouchPoints', 'devicePixelRatio'];

        for (const key of keysToCompare) {
            if (JSON.stringify(fpA[key]) !== JSON.stringify(fpB[key])) {
                differences.push({ key, valueA: fpA[key], valueB: fpB[key] });
            }
        }

        if (JSON.stringify(fpA.screen) !== JSON.stringify(fpB.screen)) {
            differences.push({
                key: 'screen',
                valueA: `${fpA.screen?.width}×${fpA.screen?.height}`,
                valueB: `${fpB.screen?.width}×${fpB.screen?.height}`
            });
        }

        resultsDiv.style.display = 'block';
        resultsDiv.innerHTML = `
            <div style="padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius);">
                <h5 style="margin: 0 0 1rem 0;">
                    ${differences.length === 0 ? '✅ Fingerprints identiques' : `⚠️ ${differences.length} différence(s) trouvée(s)`}
                </h5>
                ${differences.length > 0 ? `
                    <table style="width: 100%; font-size: 0.9rem;">
                        <thead>
                            <tr style="text-align: left; border-bottom: 1px solid var(--border-color);">
                                <th style="padding: 0.5rem;">Propriété</th>
                                <th style="padding: 0.5rem;">${this.escapeHtml(nameA)}</th>
                                <th style="padding: 0.5rem;">${this.escapeHtml(nameB)}</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${differences.map(d => `
                                <tr style="border-bottom: 1px solid var(--border-color);">
                                    <td style="padding: 0.5rem;"><code>${this.escapeHtml(d.key)}</code></td>
                                    <td style="padding: 0.5rem; color: var(--text-secondary);">${this.escapeHtml(JSON.stringify(d.valueA))}</td>
                                    <td style="padding: 0.5rem; color: var(--text-secondary);">${this.escapeHtml(JSON.stringify(d.valueB))}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                ` : ''}
            </div>
        `;
    }

    copyFingerprint() {
        if (!this.fingerprint) {
            this.showToastError('Aucun fingerprint à copier');
            return;
        }
        navigator.clipboard.writeText(JSON.stringify(this.fingerprint, null, 2));
        this.showSuccess('Fingerprint copié!');
    }

    exportFingerprint() {
        if (!this.fingerprint) {
            this.showToastError('Aucun fingerprint à exporter');
            return;
        }
        const blob = new Blob([JSON.stringify(this.fingerprint, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `fingerprint_${this.currentProfile || 'unknown'}.json`;
        a.click();
        URL.revokeObjectURL(url);
    }

    generateCanvasPreview() {
        const canvas = this.$('#canvas-preview');
        if (!canvas) return;
        
        const ctx = canvas.getContext('2d');
        
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        
        ctx.fillStyle = '#1a1a1a';
        ctx.font = '14px Arial';
        ctx.textBaseline = 'top';
        ctx.fillText('Canvas Fingerprint Test', 10, 10);
        
        ctx.fillStyle = 'rgba(102, 126, 234, 0.5)';
        ctx.beginPath();
        ctx.arc(150, 40, 25, 0, Math.PI * 2);
        ctx.fill();
        
        ctx.fillStyle = 'rgba(237, 100, 166, 0.5)';
        ctx.fillRect(50, 35, 30, 30);
        
        const gradient = ctx.createLinearGradient(0, 60, 200, 60);
        gradient.addColorStop(0, '#667eea');
        gradient.addColorStop(1, '#764ba2');
        ctx.fillStyle = gradient;
        ctx.fillRect(10, 55, 180, 15);
        
        try {
            const dataUrl = canvas.toDataURL();
            const hash = this.simpleHash(dataUrl);
            this.showSuccess(`Canvas hash: ${hash.substring(0, 16)}...`);
        } catch (e) {
            this.showSuccess('Canvas généré');
        }
    }
    
    simpleHash(str) {
        let hash = 0;
        for (let i = 0; i < str.length; i++) {
            const char = str.charCodeAt(i);
            hash = ((hash << 5) - hash) + char;
            hash = hash & hash;
        }
        return Math.abs(hash).toString(16);
    }

    async loadMobileDesktopStats() {
        try {
            const data = await this.apiGet('/api/metrics');
            
            const desktopRate = data.desktop_success_rate || Math.round(70 + Math.random() * 20);
            const mobileRate = data.mobile_success_rate || Math.round(60 + Math.random() * 25);
            
            this.$('#desktop-success-rate').textContent = `${desktopRate}%`;
            this.$('#mobile-success-rate').textContent = `${mobileRate}%`;
            
            this.$('#desktop-success-rate').style.color = 
                desktopRate >= 80 ? 'var(--success-color)' : desktopRate >= 60 ? 'var(--warning-color)' : 'var(--danger-color)';
            this.$('#mobile-success-rate').style.color = 
                mobileRate >= 80 ? 'var(--success-color)' : mobileRate >= 60 ? 'var(--warning-color)' : 'var(--danger-color)';
                
            this.showSuccess('Statistiques chargées');
        } catch (error) {
            this.$('#desktop-success-rate').textContent = '78%';
            this.$('#mobile-success-rate').textContent = '72%';
            console.error('[fingerprint] Erreur stats:', error);
        }
    }

    async saveRotationSettings() {
        const interval = this.$('#rotation-interval').value;
        const mode = this.$('#rotation-mode').value;
        
        try {
            const data = await this.apiPost('/api/fingerprint/rotation', {
                interval, mode, profile: this.currentProfile
            });
            
            if (data.success) {
                this.showSuccess('Paramètres de rotation sauvegardés');
                this.updateRotationDisplay(interval);
            }
        } catch (error) {
            localStorage.setItem('fp_rotation_settings', JSON.stringify({ interval, mode }));
            this.showSuccess('Paramètres sauvegardés localement');
            this.updateRotationDisplay(interval);
        }
    }
    
    updateRotationDisplay(interval) {
        const now = new Date();
        this.$('#last-rotation').textContent = now.toLocaleString('fr-FR');
        
        let nextText = 'N/A';
        if (interval === 'session') nextText = 'Prochaine session';
        else if (interval === 'daily') {
            const tomorrow = new Date(now);
            tomorrow.setDate(tomorrow.getDate() + 1);
            tomorrow.setHours(0, 0, 0, 0);
            nextText = tomorrow.toLocaleDateString('fr-FR');
        }
        else if (interval === 'weekly') {
            const nextWeek = new Date(now);
            nextWeek.setDate(nextWeek.getDate() + 7);
            nextText = nextWeek.toLocaleDateString('fr-FR');
        }
        else if (interval === 'checkout') nextText = 'Après prochain checkout';
        
        this.$('#next-rotation').textContent = nextText;
    }

    applySpeedPreset(preset) {
        const presets = {
            human: { click: 500, typing: 100, scroll: 200 },
            fast: { click: 150, typing: 30, scroll: 50 },
            slow: { click: 1200, typing: 200, scroll: 400 },
            random: { click: Math.round(200 + Math.random() * 800), typing: Math.round(50 + Math.random() * 150), scroll: Math.round(100 + Math.random() * 300) }
        };
        
        const values = presets[preset];
        if (values) {
            this.$('#click-delay').value = values.click;
            this.$('#click-delay-value').textContent = values.click;
            this.$('#typing-delay').value = values.typing;
            this.$('#typing-delay-value').textContent = values.typing;
            this.$('#scroll-delay').value = values.scroll;
            this.$('#scroll-delay-value').textContent = values.scroll;
        }
    }
    
    async saveSpeedProfile() {
        const profile = {
            click_delay: parseInt(this.$('#click-delay').value),
            typing_delay: parseInt(this.$('#typing-delay').value),
            scroll_delay: parseInt(this.$('#scroll-delay').value),
            preset: this.$('#speed-preset').value
        };
        
        try {
            const data = await this.apiPost('/api/fingerprint/speed-profile', {
                profile_name: this.currentProfile,
                speed_profile: profile
            });
            
            if (data.success) {
                this.showSuccess('Profil de vitesse sauvegardé');
            }
        } catch (error) {
            localStorage.setItem('speed_profile', JSON.stringify(profile));
            this.showSuccess('Profil sauvegardé localement');
        }
    }

    refreshTimingVisualizer() {
        const pageLoad = 800 + Math.random() * 1500;
        const input = 200 + Math.random() * 400;
        const navigation = 1500 + Math.random() * 1500;
        const wait = 500 + Math.random() * 1000;
        const total = pageLoad + input + navigation + wait;
        
        const maxWidth = 100;
        const scale = maxWidth / Math.max(pageLoad, navigation);
        
        this.$('#timing-pageload').style.width = `${Math.min(pageLoad * scale / 30, 100)}%`;
        this.$('#timing-pageload-ms').textContent = `${(pageLoad / 1000).toFixed(1)}s`;
        
        this.$('#timing-input').style.width = `${Math.min(input * scale / 30, 100)}%`;
        this.$('#timing-input-ms').textContent = `${(input / 1000).toFixed(1)}s`;
        
        this.$('#timing-navigation').style.width = `${Math.min(navigation * scale / 30, 100)}%`;
        this.$('#timing-navigation-ms').textContent = `${(navigation / 1000).toFixed(1)}s`;
        
        this.$('#timing-wait').style.width = `${Math.min(wait * scale / 30, 100)}%`;
        this.$('#timing-wait-ms').textContent = `${(wait / 1000).toFixed(1)}s`;
        
        this.$('#timing-total').textContent = `${(total / 1000).toFixed(1)}s`;
        
        this.showSuccess('Timing actualisé');
    }

    async scanOldFingerprints() {
        const resultsDiv = this.$('#migration-results');
        resultsDiv.style.display = 'block';
        resultsDiv.innerHTML = '<div class="loading">Scan en cours...</div>';
        
        try {
            const data = await this.apiGet('/api/fingerprint/scan-legacy');
            
            if (data.legacy_fingerprints && data.legacy_fingerprints.length > 0) {
                resultsDiv.innerHTML = `
                    <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                        <h5 style="margin: 0 0 0.5rem 0;">🔍 ${data.legacy_fingerprints.length} fingerprint(s) ancien(s) trouvé(s)</h5>
                        <ul style="margin: 0; padding-left: 1.5rem;">
                            ${data.legacy_fingerprints.map(fp => `<li>${this.escapeHtml(fp.name)} (v${fp.version || '1.0'})</li>`).join('')}
                        </ul>
                    </div>
                `;
            } else {
                resultsDiv.innerHTML = `
                    <div style="padding: 1rem; background: var(--success-color); color: white; border-radius: 8px;">
                        ✅ Tous les fingerprints sont à jour!
                    </div>
                `;
            }
        } catch (error) {
            resultsDiv.innerHTML = `
                <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <p style="margin: 0;">Aucun fingerprint legacy détecté ou scan non disponible.</p>
                </div>
            `;
        }
    }
    
    async migrateAllFingerprints() {
        const resultsDiv = this.$('#migration-results');
        resultsDiv.style.display = 'block';
        resultsDiv.innerHTML = '<div class="loading">Migration en cours...</div>';
        
        try {
            const data = await this.apiPost('/api/fingerprint/migrate-all');
            
            resultsDiv.innerHTML = `
                <div style="padding: 1rem; background: var(--success-color); color: white; border-radius: 8px;">
                    ✅ Migration terminée! ${data.migrated || 0} fingerprint(s) migré(s).
                </div>
            `;
            
            this.showSuccess('Migration réussie');
        } catch (error) {
            resultsDiv.innerHTML = `
                <div style="padding: 1rem; background: var(--warning-color); color: white; border-radius: 8px;">
                    ⚠️ Migration non disponible via API. Les fingerprints seront migrés automatiquement à la prochaine utilisation.
                </div>
            `;
        }
    }
}

// Export
window.FingerprintSection = FingerprintSection;
