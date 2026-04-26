/**
 * Proxy Management Section - Dashboard Integration
 * Gestion des proxies, rotation et validation
 * 
 * @extends SectionBase
 */

class ProxySection extends SectionBase {
    constructor(container) {
        super(container, 'proxy', {
            autoRefresh: false,
            refreshInterval: 30000
        });
        this.proxies = [];
        this.stats = {};
    }

    async loadData() {
        await this.loadProxies();
    }

    renderContent() {
        return `
            <div class="proxy-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🌐 Gestion des Proxies</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-proxy">
                                <i class="icon-plus"></i> Ajouter Proxy
                            </button>
                            <button class="btn-secondary" id="import-proxies">
                                <i class="icon-upload"></i> Importer Liste
                            </button>
                            <button class="btn-secondary" id="test-all-proxies">
                                <i class="icon-test"></i> Tester Tous
                            </button>
                        </div>
                    </div>

                    <!-- World Map -->
                    <div class="proxy-map-container" id="proxy-map-container">
                        <svg id="proxy-world-map" class="proxy-map-svg" viewBox="0 0 1000 500">
                            <!-- Simplified world map paths -->
                            <path class="map-land" d="M 150,180 L 160,170 L 180,165 L 200,170 L 220,180 L 230,200 L 220,220 L 200,225 L 180,220 L 160,210 L 150,195 Z" fill="#e5e7eb"/>
                            <path class="map-land" d="M 480,150 L 500,140 L 530,145 L 560,155 L 580,170 L 570,190 L 550,200 L 520,205 L 490,195 L 475,175 Z" fill="#e5e7eb"/>
                            <path class="map-land" d="M 600,200 L 650,180 L 700,190 L 750,210 L 780,240 L 760,280 L 720,300 L 670,290 L 630,260 L 610,230 Z" fill="#e5e7eb"/>
                            <path class="map-land" d="M 800,280 L 850,270 L 900,290 L 920,330 L 890,370 L 840,380 L 800,360 L 790,320 Z" fill="#e5e7eb"/>
                            <path class="map-land" d="M 250,350 L 280,340 L 320,360 L 350,400 L 330,430 L 290,440 L 260,420 L 245,380 Z" fill="#e5e7eb"/>
                            <!-- Proxy markers will be added dynamically -->
                            <g id="proxy-markers"></g>
                        </svg>
                        <div class="proxy-map-legend">
                            <div style="display: flex; align-items: center; gap: 8px;">
                                <span style="width: 10px; height: 10px; background: #10b981; border-radius: 50%;"></span> Actif
                            </div>
                            <div style="display: flex; align-items: center; gap: 8px;">
                                <span style="width: 10px; height: 10px; background: #6b7280; border-radius: 50%;"></span> Inactif
                            </div>
                        </div>
                        <div id="proxy-map-tooltip" class="proxy-map-tooltip" style="display: none;"></div>
                    </div>

                    <!-- Stats -->
                    <div class="proxy-stats">
                        <div class="stat-card">
                            <div class="stat-icon">📊</div>
                            <div class="stat-content">
                                <div class="stat-label">Total</div>
                                <div class="stat-value" id="proxy-total">0</div>
                            </div>
                        </div>
                        <div class="stat-card active">
                            <div class="stat-icon">✅</div>
                            <div class="stat-content">
                                <div class="stat-label">Actifs</div>
                                <div class="stat-value" id="proxy-active">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">❌</div>
                            <div class="stat-content">
                                <div class="stat-label">Inactifs</div>
                                <div class="stat-value" id="proxy-inactive">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">⚡</div>
                            <div class="stat-content">
                                <div class="stat-label">Latence Moy.</div>
                                <div class="stat-value" id="proxy-latency">0ms</div>
                            </div>
                        </div>
                    </div>

                    <!-- Filters -->
                    <div class="proxy-filters">
                        <input type="text" id="proxy-search" placeholder="🔍 Rechercher..." class="search-input">
                        <select id="proxy-filter-status" class="filter-select">
                            <option value="all">Tous les statuts</option>
                            <option value="active">Actifs</option>
                            <option value="inactive">Inactifs</option>
                            <option value="testing">En test</option>
                        </select>
                        <select id="proxy-filter-type" class="filter-select">
                            <option value="all">Tous les types</option>
                            <option value="http">HTTP</option>
                            <option value="https">HTTPS</option>
                            <option value="socks4">SOCKS4</option>
                            <option value="socks5">SOCKS5</option>
                        </select>
                        <select id="proxy-filter-country" class="filter-select">
                            <option value="all">Tous les pays</option>
                            <option value="FR">France</option>
                            <option value="US">USA</option>
                            <option value="GB">UK</option>
                            <option value="DE">Allemagne</option>
                        </select>
                    </div>

                    <!-- Proxy List -->
                    <div id="proxies-list" class="proxies-list">
                        <div class="loading">Chargement des proxies...</div>
                    </div>
                </div>

                <!-- Rotation Configuration -->
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔄 Configuration Rotation</h3>
                    </div>
                    <form id="rotation-form" class="form-grid">
                        <div class="form-group">
                            <label>Mode de Rotation</label>
                            <select name="rotation_mode">
                                <option value="sequential">Séquentiel</option>
                                <option value="random">Aléatoire</option>
                                <option value="round-robin">Round Robin</option>
                                <option value="least-used">Moins Utilisé</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label>Changer après (requêtes)</label>
                            <input type="number" name="rotate_after" value="10" min="1">
                        </div>

                        <div class="form-group">
                            <label>Timeout (secondes)</label>
                            <input type="number" name="timeout" value="10" min="1">
                        </div>

                        <div class="form-group">
                            <label>Retries Max</label>
                            <input type="number" name="max_retries" value="3" min="1">
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="auto_remove_dead" checked>
                                Supprimer automatiquement les proxies morts
                            </label>
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="enable_sticky_sessions" checked>
                                Sessions persistantes (sticky sessions)
                            </label>
                        </div>

                        <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                    </form>
                </div>
            </div>
        `;
    }

    async loadProxies() {
        try {
            const data = await this.apiGet('/api/proxy/list');
            this.proxies = data.proxies || [];
            this.renderProxies();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement proxies:', error);
            // En cas d'erreur, afficher une liste vide avec message
            this.proxies = [];
            this.renderProxies();
            this.updateStats();
            // Afficher un toast d'info plutôt qu'une erreur bloquante
            if (this.showInfo) {
                this.showInfo('Aucun proxy configuré. Ajoutez des proxies pour commencer.');
            }
        }
    }

    renderProxies(filter = {}) {
        const list = this.$('#proxies-list');
        if (!list) return;
        
        let filtered = this.proxies;

        // Apply filters
        if (filter.status && filter.status !== 'all') {
            filtered = filtered.filter(p => p.status === filter.status);
        }
        if (filter.type && filter.type !== 'all') {
            filtered = filtered.filter(p => p.type === filter.type);
        }
        if (filter.country && filter.country !== 'all') {
            filtered = filtered.filter(p => p.country === filter.country);
        }
        if (filter.search) {
            const search = filter.search.toLowerCase();
            filtered = filtered.filter(p => 
                p.host.toLowerCase().includes(search) ||
                p.country?.toLowerCase().includes(search)
            );
        }

        if (filtered.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun proxy trouvé</div>';
            return;
        }

        list.innerHTML = filtered.map(proxy => `
            <div class="proxy-item ${proxy.status}" data-id="${proxy.id}">
                <div class="proxy-status">
                    ${this.getStatusIcon(proxy.status)}
                </div>
                <div class="proxy-info">
                    <div class="proxy-header">
                        <span class="proxy-host">${this.escapeHtml(proxy.host)}:${proxy.port}</span>
                        <span class="proxy-type badge">${this.escapeHtml(proxy.type)}</span>
                        ${proxy.country ? `<span class="proxy-country">🌍 ${this.escapeHtml(proxy.country)}</span>` : ''}
                    </div>
                    <div class="proxy-details">
                        ${proxy.latency ? `<span>⚡ ${proxy.latency}ms</span>` : ''}
                        ${proxy.last_used ? `<span>🕐 Utilisé ${this.timeAgo(proxy.last_used)}</span>` : ''}
                        ${proxy.success_rate !== undefined ? `<span>📊 ${proxy.success_rate}% succès</span>` : ''}
                    </div>
                    ${proxy.auth ? '<div class="proxy-auth">🔐 Authentification requise</div>' : ''}
                </div>
                <div class="proxy-actions">
                    <button class="btn-icon" data-action="test" data-tooltip="Tester">
                        <i class="icon-test">🧪</i>
                    </button>
                    <button class="btn-icon" data-action="edit" data-tooltip="Modifier">
                        <i class="icon-edit">✏️</i>
                    </button>
                    <button class="btn-icon" data-action="delete" data-tooltip="Supprimer">
                        <i class="icon-trash">🗑️</i>
                    </button>
                </div>
            </div>
        `).join('');
    }

    getStatusIcon(status) {
        const icons = {
            active: '✅',
            inactive: '❌',
            testing: '🔄',
            unknown: '❓'
        };
        return icons[status] || '❓';
    }

    updateStats() {
        const total = this.proxies.length;
        const active = this.proxies.filter(p => p.status === 'active' || p.active).length;
        const inactive = this.proxies.filter(p => p.status === 'inactive' || !p.active).length;
        const avgLatency = this.proxies
            .filter(p => p.latency)
            .reduce((sum, p) => sum + p.latency, 0) / total || 0;

        const totalEl = this.$('#proxy-total');
        const activeEl = this.$('#proxy-active');
        const inactiveEl = this.$('#proxy-inactive');
        const latencyEl = this.$('#proxy-latency');
        
        if (totalEl) totalEl.textContent = total;
        if (activeEl) activeEl.textContent = active;
        if (inactiveEl) inactiveEl.textContent = inactive;
        if (latencyEl) latencyEl.textContent = Math.round(avgLatency) + 'ms';
        
        // Update map markers
        this.renderMapMarkers();
    }

    /**
     * Render proxy markers on the world map
     */
    renderMapMarkers() {
        const markersGroup = this.$('#proxy-markers');
        if (!markersGroup) return;

        // Country coordinates (normalized to SVG viewBox 1000x500)
        const countryCoords = {
            'US': { x: 200, y: 200 },
            'GB': { x: 470, y: 160 },
            'UK': { x: 470, y: 160 },
            'DE': { x: 510, y: 170 },
            'FR': { x: 490, y: 185 },
            'NL': { x: 500, y: 165 },
            'JP': { x: 850, y: 200 },
            'SG': { x: 780, y: 310 },
            'AU': { x: 860, y: 380 },
            'CA': { x: 200, y: 150 },
            'BR': { x: 320, y: 370 },
            'IN': { x: 720, y: 250 },
            'XX': { x: 500, y: 250 }, // Unknown
        };

        let markersHtml = '';
        const groupedByCountry = {};

        // Group proxies by country
        for (const proxy of this.proxies) {
            const countryCode = proxy.country?.code || proxy.country || 'XX';
            if (!groupedByCountry[countryCode]) {
                groupedByCountry[countryCode] = { active: 0, inactive: 0, proxies: [] };
            }
            if (proxy.status === 'active' || proxy.active) {
                groupedByCountry[countryCode].active++;
            } else {
                groupedByCountry[countryCode].inactive++;
            }
            groupedByCountry[countryCode].proxies.push(proxy);
        }

        // Create markers
        for (const [code, data] of Object.entries(groupedByCountry)) {
            const coords = countryCoords[code] || countryCoords['XX'];
            const isActive = data.active > 0;
            const total = data.active + data.inactive;
            const radius = Math.min(15, 6 + total * 2);

            markersHtml += `
                <g class="proxy-marker" data-country="${code}" 
                   onmouseenter="window.proxySection?.showMapTooltip(event, '${code}')"
                   onmouseleave="window.proxySection?.hideMapTooltip()">
                    <circle cx="${coords.x}" cy="${coords.y}" r="${radius}"
                            class="${isActive ? 'proxy-marker-active' : 'proxy-marker-inactive'}"
                            stroke="white" stroke-width="2"/>
                    <text x="${coords.x}" y="${coords.y + 4}" text-anchor="middle" 
                          fill="white" font-size="10" font-weight="bold">${total}</text>
                </g>
            `;
        }

        markersGroup.innerHTML = markersHtml;
    }

    /**
     * Show tooltip on map hover
     */
    showMapTooltip(event, countryCode) {
        const tooltip = this.$('#proxy-map-tooltip');
        if (!tooltip) return;

        const countryNames = {
            'US': 'United States',
            'GB': 'United Kingdom',
            'UK': 'United Kingdom',
            'DE': 'Germany',
            'FR': 'France',
            'NL': 'Netherlands',
            'JP': 'Japan',
            'SG': 'Singapore',
            'AU': 'Australia',
            'CA': 'Canada',
            'BR': 'Brazil',
            'IN': 'India',
            'XX': 'Unknown',
        };

        const proxiesInCountry = this.proxies.filter(p => {
            const code = p.country?.code || p.country || 'XX';
            return code === countryCode;
        });

        const active = proxiesInCountry.filter(p => p.status === 'active' || p.active).length;
        const inactive = proxiesInCountry.length - active;

        tooltip.innerHTML = `
            <strong>${countryNames[countryCode] || countryCode}</strong><br>
            ✅ ${active} actif(s)<br>
            ❌ ${inactive} inactif(s)
        `;
        tooltip.style.display = 'block';
        tooltip.style.left = (event.clientX + 10) + 'px';
        tooltip.style.top = (event.clientY + 10) + 'px';
    }

    hideMapTooltip() {
        const tooltip = this.$('#proxy-map-tooltip');
        if (tooltip) tooltip.style.display = 'none';
    }

    setupEventListeners() {
        // Add proxy
        this.$('#add-proxy')?.addEventListener('click', () => {
            this.showAddModal();
        });

        // Import proxies
        this.$('#import-proxies')?.addEventListener('click', () => {
            this.showImportModal();
        });

        // Test all
        this.$('#test-all-proxies')?.addEventListener('click', () => {
            this.testAllProxies();
        });

        // Search and filters
        this.$('#proxy-search')?.addEventListener('input', () => {
            this.applyFilters();
        });

        ['proxy-filter-status', 'proxy-filter-type', 'proxy-filter-country'].forEach(id => {
            this.$(`#${id}`)?.addEventListener('change', () => {
                this.applyFilters();
            });
        });

        // Proxy actions (using delegate from SectionBase)
        this.delegate('click', '[data-action]', (e, target) => {
            const item = target.closest('.proxy-item');
            const proxyId = item?.dataset.id;
            
            switch (target.dataset.action) {
                case 'test':
                    this.testProxy(proxyId);
                    break;
                case 'edit':
                    this.editProxy(proxyId);
                    break;
                case 'delete':
                    this.deleteProxy(proxyId);
                    break;
            }
        });

        // Rotation form
        this.$('#rotation-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveRotationConfig();
        });
    }

    applyFilters() {
        const filters = {
            search: this.$('#proxy-search')?.value,
            status: this.$('#proxy-filter-status')?.value,
            type: this.$('#proxy-filter-type')?.value,
            country: this.$('#proxy-filter-country')?.value
        };
        this.renderProxies(filters);
    }

    async testProxy(id) {
        try {
            const data = await this.apiPost(`/api/proxy/test/${id}`);
            this.showSuccess(data.success ? 'Proxy opérationnel' : 'Proxy inactif');
            await this.loadProxies();
        } catch (error) {
            console.error('Erreur test proxy:', error);
            this.showToastError('Erreur lors du test');
        }
    }

    async testAllProxies() {
        if (!confirm('Tester tous les proxies ? Cela peut prendre du temps.')) return;
        
        try {
            await this.apiPost('/api/proxy/test-all');
            this.showInfo('Test de tous les proxies lancé');
            // Refresh après quelques secondes
            setTimeout(() => this.loadProxies(), 5000);
        } catch (error) {
            console.error('Erreur test tous proxies:', error);
            this.showToastError('Erreur lors du test');
        }
    }

    async deleteProxy(id) {
        if (!confirm('Supprimer ce proxy ?')) return;
        
        try {
            await this.apiDelete(`/api/proxy/${id}`);
            this.showSuccess('Proxy supprimé');
            await this.loadProxies();
        } catch (error) {
            console.error('Erreur suppression proxy:', error);
            this.showToastError('Erreur lors de la suppression');
        }
    }

    async saveRotationConfig() {
        const formData = this.getFormData('#rotation-form');
        
        try {
            await this.apiPost('/api/proxy/rotation-config', formData);
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur lors de la sauvegarde');
        }
    }

    /**
     * Afficher le modal d'ajout de proxy
     */
    showAddModal() {
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'add-proxy-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="window.proxySection?.closeAddModal()"></div>
            <div class="modal-content" style="max-width: 500px;">
                <div class="modal-header">
                    <h3>➕ Ajouter un Proxy</h3>
                    <button class="btn-icon" onclick="window.proxySection?.closeAddModal()">✕</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Type *</label>
                        <select id="add-proxy-type" class="form-input" required>
                            <option value="http">HTTP</option>
                            <option value="https">HTTPS</option>
                            <option value="socks4">SOCKS4</option>
                            <option value="socks5">SOCKS5</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Hôte *</label>
                        <input type="text" id="add-proxy-host" class="form-input" placeholder="proxy.example.com ou 192.168.1.1" required>
                    </div>
                    <div class="form-group">
                        <label>Port *</label>
                        <input type="number" id="add-proxy-port" class="form-input" placeholder="8080" min="1" max="65535" required>
                    </div>
                    <div class="form-group">
                        <label>Pays (code ISO)</label>
                        <input type="text" id="add-proxy-country" class="form-input" placeholder="FR, US, DE..." maxlength="2">
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="add-proxy-auth"> Authentification requise
                        </label>
                    </div>
                    <div id="proxy-auth-fields" style="display: none;">
                        <div class="form-group">
                            <label>Nom d'utilisateur</label>
                            <input type="text" id="add-proxy-username" class="form-input">
                        </div>
                        <div class="form-group">
                            <label>Mot de passe</label>
                            <input type="password" id="add-proxy-password" class="form-input">
                        </div>
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <button class="btn btn-secondary" onclick="window.proxySection?.closeAddModal()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.proxySection?.doAddProxy()">➕ Ajouter</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        // Toggle auth fields
        document.getElementById('add-proxy-auth')?.addEventListener('change', (e) => {
            document.getElementById('proxy-auth-fields').style.display = e.target.checked ? 'block' : 'none';
        });
    }

    closeAddModal() {
        document.getElementById('add-proxy-modal')?.remove();
    }

    /**
     * Exécuter l'ajout du proxy
     */
    async doAddProxy() {
        const type = document.getElementById('add-proxy-type')?.value;
        const host = document.getElementById('add-proxy-host')?.value.trim();
        const port = parseInt(document.getElementById('add-proxy-port')?.value);
        const country = document.getElementById('add-proxy-country')?.value.trim().toUpperCase();
        const needsAuth = document.getElementById('add-proxy-auth')?.checked;
        const username = document.getElementById('add-proxy-username')?.value;
        const password = document.getElementById('add-proxy-password')?.value;

        if (!host) {
            this.showToastError('Veuillez entrer l\'hôte du proxy');
            return;
        }
        if (!port || port < 1 || port > 65535) {
            this.showToastError('Veuillez entrer un port valide (1-65535)');
            return;
        }

        try {
            const payload = {
                type,
                host,
                port,
                country: country || null,
                active: true,
                status: 'unknown'
            };

            if (needsAuth && username) {
                payload.auth = { username, password };
            }

            await this.apiPost('/api/proxy/add', payload);
            this.closeAddModal();
            this.showSuccess('Proxy ajouté avec succès');
            await this.loadProxies();
        } catch (error) {
            console.error('Erreur ajout proxy:', error);
            this.showToastError(error.message || 'Erreur lors de l\'ajout');
        }
    }

    /**
     * Afficher le modal d'import de proxies
     */
    showImportModal() {
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'import-proxy-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="window.proxySection?.closeImportModal()"></div>
            <div class="modal-content" style="max-width: 600px;">
                <div class="modal-header">
                    <h3>📥 Importer des Proxies</h3>
                    <button class="btn-icon" onclick="window.proxySection?.closeImportModal()">✕</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Format</label>
                        <select id="import-proxy-format" class="form-input">
                            <option value="host:port">host:port</option>
                            <option value="host:port:user:pass">host:port:user:pass</option>
                            <option value="type://host:port">type://host:port</option>
                            <option value="type://user:pass@host:port">type://user:pass@host:port</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Type par défaut</label>
                        <select id="import-proxy-type" class="form-input">
                            <option value="http">HTTP</option>
                            <option value="https">HTTPS</option>
                            <option value="socks4">SOCKS4</option>
                            <option value="socks5">SOCKS5</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Liste de proxies (un par ligne)</label>
                        <textarea id="import-proxy-list" class="form-input" rows="10" 
                            placeholder="192.168.1.1:8080&#10;proxy.example.com:3128&#10;10.0.0.1:1080:user:pass"
                            oninput="document.getElementById('import-count').textContent = this.value.split('\\n').filter(l => l.trim()).length"></textarea>
                        <div style="margin-top: 0.5rem; color: var(--text-secondary); font-size: 0.85rem;">
                            <span id="import-count">0</span> proxy(s) détecté(s)
                        </div>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="import-proxy-test"> Tester les proxies après import
                        </label>
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <button class="btn btn-secondary" onclick="window.proxySection?.closeImportModal()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.proxySection?.doImportProxies()">📥 Importer</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    closeImportModal() {
        document.getElementById('import-proxy-modal')?.remove();
    }

    /**
     * Exécuter l'import des proxies
     */
    async doImportProxies() {
        const format = document.getElementById('import-proxy-format')?.value;
        const defaultType = document.getElementById('import-proxy-type')?.value;
        const proxyList = document.getElementById('import-proxy-list')?.value || '';
        const testAfterImport = document.getElementById('import-proxy-test')?.checked;

        const lines = proxyList.split('\n').map(l => l.trim()).filter(l => l);
        
        if (lines.length === 0) {
            this.showToastError('Veuillez entrer au moins un proxy');
            return;
        }

        try {
            const result = await this.apiPost('/api/proxy/import', {
                proxies: lines,
                format,
                default_type: defaultType,
                test_after_import: testAfterImport
            });

            this.closeImportModal();
            this.showSuccess(`${result.imported || lines.length} proxy(s) importé(s)`);
            await this.loadProxies();
            
            if (testAfterImport) {
                this.showInfo('Test des proxies en cours...');
            }
        } catch (error) {
            console.error('Erreur import proxies:', error);
            this.showToastError(error.message || 'Erreur lors de l\'import');
        }
    }

    /**
     * Éditer un proxy existant
     */
    async editProxy(id) {
        // Trouver le proxy dans la liste
        const proxy = this.proxies.find(p => p.id === id || p.id === parseInt(id));
        if (!proxy) {
            this.showToastError('Proxy non trouvé');
            return;
        }

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'edit-proxy-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="window.proxySection?.closeEditModal()"></div>
            <div class="modal-content" style="max-width: 500px;">
                <div class="modal-header">
                    <h3>✏️ Modifier le Proxy</h3>
                    <button class="btn-icon" onclick="window.proxySection?.closeEditModal()">✕</button>
                </div>
                <div class="modal-body">
                    <input type="hidden" id="edit-proxy-id" value="${proxy.id}">
                    <div class="form-group">
                        <label>Type *</label>
                        <select id="edit-proxy-type" class="form-input" required>
                            <option value="http" ${proxy.type === 'http' ? 'selected' : ''}>HTTP</option>
                            <option value="https" ${proxy.type === 'https' ? 'selected' : ''}>HTTPS</option>
                            <option value="socks4" ${proxy.type === 'socks4' ? 'selected' : ''}>SOCKS4</option>
                            <option value="socks5" ${proxy.type === 'socks5' ? 'selected' : ''}>SOCKS5</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Hôte *</label>
                        <input type="text" id="edit-proxy-host" class="form-input" value="${this.escapeHtml(proxy.host || '')}" required>
                    </div>
                    <div class="form-group">
                        <label>Port *</label>
                        <input type="number" id="edit-proxy-port" class="form-input" value="${proxy.port || ''}" min="1" max="65535" required>
                    </div>
                    <div class="form-group">
                        <label>Pays (code ISO)</label>
                        <input type="text" id="edit-proxy-country" class="form-input" value="${this.escapeHtml(proxy.country || '')}" maxlength="2">
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="edit-proxy-active" ${proxy.active || proxy.status === 'active' ? 'checked' : ''}> Actif
                        </label>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="edit-proxy-auth" ${proxy.auth ? 'checked' : ''}> Authentification requise
                        </label>
                    </div>
                    <div id="edit-proxy-auth-fields" style="display: ${proxy.auth ? 'block' : 'none'};">
                        <div class="form-group">
                            <label>Nom d'utilisateur</label>
                            <input type="text" id="edit-proxy-username" class="form-input" value="${this.escapeHtml(proxy.auth?.username || '')}">
                        </div>
                        <div class="form-group">
                            <label>Mot de passe</label>
                            <input type="password" id="edit-proxy-password" class="form-input" value="${proxy.auth?.password || ''}">
                        </div>
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <button class="btn btn-secondary" onclick="window.proxySection?.closeEditModal()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.proxySection?.doUpdateProxy()">💾 Sauvegarder</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        // Toggle auth fields
        document.getElementById('edit-proxy-auth')?.addEventListener('change', (e) => {
            document.getElementById('edit-proxy-auth-fields').style.display = e.target.checked ? 'block' : 'none';
        });
    }

    closeEditModal() {
        document.getElementById('edit-proxy-modal')?.remove();
    }

    /**
     * Exécuter la mise à jour du proxy
     */
    async doUpdateProxy() {
        const id = document.getElementById('edit-proxy-id')?.value;
        const type = document.getElementById('edit-proxy-type')?.value;
        const host = document.getElementById('edit-proxy-host')?.value.trim();
        const port = parseInt(document.getElementById('edit-proxy-port')?.value);
        const country = document.getElementById('edit-proxy-country')?.value.trim().toUpperCase();
        const active = document.getElementById('edit-proxy-active')?.checked;
        const needsAuth = document.getElementById('edit-proxy-auth')?.checked;
        const username = document.getElementById('edit-proxy-username')?.value;
        const password = document.getElementById('edit-proxy-password')?.value;

        if (!host) {
            this.showToastError('Veuillez entrer l\'hôte du proxy');
            return;
        }
        if (!port || port < 1 || port > 65535) {
            this.showToastError('Veuillez entrer un port valide (1-65535)');
            return;
        }

        try {
            const payload = {
                type,
                host,
                port,
                country: country || null,
                active,
                status: active ? 'active' : 'inactive'
            };

            if (needsAuth && username) {
                payload.auth = { username, password };
            } else {
                payload.auth = null;
            }

            await this.apiPut(`/api/proxy/${id}`, payload);
            this.closeEditModal();
            this.showSuccess('Proxy mis à jour');
            await this.loadProxies();
        } catch (error) {
            console.error('Erreur mise à jour proxy:', error);
            this.showToastError(error.message || 'Erreur lors de la mise à jour');
        }
    }

    onDestroy() {
        // Cleanup
    }
}

window.ProxySection = ProxySection;
window.proxySection = null;

// Initialiser quand le DOM est prêt
document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('#proxy-section, .proxy-section');
    if (container) {
        window.proxySection = new ProxySection(container);
    }
});