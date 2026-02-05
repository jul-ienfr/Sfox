/**
 * Security Dashboard Section - Dashboard Integration
 * Gestion de la sécurité: détection de menaces, authentification, permissions
 */

export class SecuritySection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.threats = [];
        this.auditLogs = [];
        this.refreshInterval = null;
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadSecurityStatus();
        await this.loadThreats();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="security-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔒 Tableau de Bord Sécurité</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="security-scan">
                                <i class="icon-shield"></i> Scanner
                            </button>
                            <button class="btn-primary" id="toggle-security">
                                <i class="icon-power"></i> <span id="security-status">Désactivé</span>
                            </button>
                        </div>
                    </div>

                    <!-- Security Level Indicator -->
                    <div class="security-level-indicator">
                        <div class="security-level" id="security-level">
                            <div class="level-icon">🛡️</div>
                            <div class="level-content">
                                <div class="level-label">Niveau de Sécurité</div>
                                <div class="level-value" id="security-level-value">Moyen</div>
                                <div class="level-bar">
                                    <div class="level-fill" id="security-level-bar"></div>
                                </div>
                            </div>
                            <div class="level-score" id="security-score">75/100</div>
                        </div>
                    </div>

                    <!-- Security Stats -->
                    <div class="security-stats">
                        <div class="stat-card">
                            <div class="stat-label">Menaces Bloquées (24h)</div>
                            <div class="stat-value" id="threats-blocked">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Tentatives d'Accès</div>
                            <div class="stat-value" id="access-attempts">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Connexions Actives</div>
                            <div class="stat-value" id="active-connections">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Vulnérabilités</div>
                            <div class="stat-value warning" id="vulnerabilities">0</div>
                        </div>
                    </div>

                    <!-- Security Features -->
                    <div class="security-features">
                        <div class="subsection-header">
                            <h4>⚙️ Fonctionnalités de Sécurité</h4>
                        </div>
                        <div class="features-grid">
                            <div class="feature-toggle">
                                <label class="toggle-label">
                                    <input type="checkbox" name="enable_firewall" id="enable_firewall" checked>
                                    <span class="toggle-switch"></span>
                                    <div class="toggle-content">
                                        <div class="toggle-title">🔥 Firewall</div>
                                        <div class="toggle-desc">Protection réseau</div>
                                    </div>
                                </label>
                            </div>

                            <div class="feature-toggle">
                                <label class="toggle-label">
                                    <input type="checkbox" name="enable_2fa" id="enable_2fa">
                                    <span class="toggle-switch"></span>
                                    <div class="toggle-content">
                                        <div class="toggle-title">🔐 Authentification 2FA</div>
                                        <div class="toggle-desc">Double authentification</div>
                                    </div>
                                </label>
                            </div>

                            <div class="feature-toggle">
                                <label class="toggle-label">
                                    <input type="checkbox" name="enable_encryption" id="enable_encryption" checked>
                                    <span class="toggle-switch"></span>
                                    <div class="toggle-content">
                                        <div class="toggle-title">🔒 Chiffrement</div>
                                        <div class="toggle-desc">Données chiffrées</div>
                                    </div>
                                </label>
                            </div>

                            <div class="feature-toggle">
                                <label class="toggle-label">
                                    <input type="checkbox" name="enable_intrusion_detection" id="enable_intrusion_detection" checked>
                                    <span class="toggle-switch"></span>
                                    <div class="toggle-content">
                                        <div class="toggle-title">👁️ Détection d'Intrusion</div>
                                        <div class="toggle-desc">Surveillance active</div>
                                    </div>
                                </label>
                            </div>

                            <div class="feature-toggle">
                                <label class="toggle-label">
                                    <input type="checkbox" name="enable_rate_limiting" id="enable_rate_limiting" checked>
                                    <span class="toggle-switch"></span>
                                    <div class="toggle-content">
                                        <div class="toggle-title">⏱️ Rate Limiting</div>
                                        <div class="toggle-desc">Limite de requêtes</div>
                                    </div>
                                </label>
                            </div>

                            <div class="feature-toggle">
                                <label class="toggle-label">
                                    <input type="checkbox" name="enable_ip_whitelist" id="enable_ip_whitelist">
                                    <span class="toggle-switch"></span>
                                    <div class="toggle-content">
                                        <div class="toggle-title">📋 Liste Blanche IP</div>
                                        <div class="toggle-desc">IPs autorisées</div>
                                    </div>
                                </label>
                            </div>
                        </div>
                        <button class="btn-primary" id="save-security-features">💾 Sauvegarder les Paramètres</button>
                    </div>

                    <!-- Threats Detection -->
                    <div class="threats-panel">
                        <div class="subsection-header">
                            <h4>🚨 Menaces Détectées</h4>
                            <div class="filter-group">
                                <select id="threats-filter">
                                    <option value="all">Toutes</option>
                                    <option value="critical">Critiques</option>
                                    <option value="high">Élevées</option>
                                    <option value="medium">Moyennes</option>
                                    <option value="low">Faibles</option>
                                </select>
                                <button class="btn-secondary" id="refresh-threats">🔄</button>
                            </div>
                        </div>
                        <div class="threats-list" id="threats-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- IP Management -->
                    <div class="ip-management-panel">
                        <div class="subsection-header">
                            <h4>🌐 Gestion des IPs</h4>
                            <button class="btn-primary" id="add-ip-btn">➕ Ajouter IP</button>
                        </div>
                        <div class="ip-tabs">
                            <button class="ip-tab active" data-tab="whitelist">Liste Blanche</button>
                            <button class="ip-tab" data-tab="blacklist">Liste Noire</button>
                        </div>
                        <div class="ip-list-container">
                            <div class="ip-list active" id="whitelist">
                                <div class="empty-state">Aucune IP en liste blanche</div>
                            </div>
                            <div class="ip-list" id="blacklist">
                                <div class="empty-state">Aucune IP en liste noire</div>
                            </div>
                        </div>
                    </div>

                    <!-- Authentication Logs -->
                    <div class="auth-logs-panel">
                        <div class="subsection-header">
                            <h4>🔑 Journaux d'Authentification</h4>
                            <button class="btn-secondary" id="refresh-auth-logs">🔄</button>
                        </div>
                        <div class="auth-logs-list" id="auth-logs-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Security Recommendations -->
                    <div class="recommendations-panel">
                        <div class="subsection-header">
                            <h4>💡 Recommandations de Sécurité</h4>
                        </div>
                        <div class="recommendations-list" id="recommendations-list">
                            <div class="empty-state">Chargement des recommandations...</div>
                        </div>
                    </div>

                    <!-- IP Add Modal -->
                    <div id="ip-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4>Ajouter une IP</h4>
                                <button class="modal-close" id="close-ip-modal">&times;</button>
                            </div>
                            <form id="ip-form">
                                <div class="form-group">
                                    <label>Adresse IP</label>
                                    <input type="text" name="ip" required placeholder="192.168.1.1">
                                </div>
                                <div class="form-group">
                                    <label>Type</label>
                                    <select name="list_type" required>
                                        <option value="whitelist">Liste Blanche</option>
                                        <option value="blacklist">Liste Noire</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Raison</label>
                                    <textarea name="reason" rows="3" placeholder="Raison de l'ajout..."></textarea>
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-ip">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Ajouter</button>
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
            const response = await fetch('/api/security/config');
            const data = await response.json();
            this.config = data.config || {};
            this.updateSecurityStatus();
            this.populateFeatures();
        } catch (error) {
            console.error('Erreur chargement config sécurité:', error);
        }
    }

    populateFeatures() {
        Object.keys(this.config).forEach(key => {
            const checkbox = document.getElementById(key);
            if (checkbox && checkbox.type === 'checkbox') {
                checkbox.checked = this.config[key];
            }
        });
    }

    updateSecurityStatus() {
        const status = document.getElementById('security-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadSecurityStatus() {
        try {
            const response = await fetch('/api/security/status');
            const data = await response.json();
            this.updateSecurityLevel(data);
            this.updateStats(data);
        } catch (error) {
            console.error('Erreur chargement statut sécurité:', error);
        }
    }

    updateSecurityLevel(data) {
        const score = data.security_score || 0;
        const level = this.getSecurityLevel(score);
        
        document.getElementById('security-level-value').textContent = level.label;
        document.getElementById('security-score').textContent = score + '/100';
        document.getElementById('security-level-bar').style.width = score + '%';
        document.getElementById('security-level-bar').className = 'level-fill ' + level.class;
    }

    getSecurityLevel(score) {
        if (score >= 80) return { label: 'Excellent', class: 'excellent' };
        if (score >= 60) return { label: 'Bon', class: 'good' };
        if (score >= 40) return { label: 'Moyen', class: 'medium' };
        if (score >= 20) return { label: 'Faible', class: 'low' };
        return { label: 'Critique', class: 'critical' };
    }

    updateStats(data) {
        document.getElementById('threats-blocked').textContent = data.threats_blocked || 0;
        document.getElementById('access-attempts').textContent = data.access_attempts || 0;
        document.getElementById('active-connections').textContent = data.active_connections || 0;
        document.getElementById('vulnerabilities').textContent = data.vulnerabilities || 0;
    }

    async loadThreats() {
        try {
            const response = await fetch('/api/security/threats');
            const data = await response.json();
            this.threats = data.threats || [];
            this.renderThreats();
        } catch (error) {
            console.error('Erreur chargement menaces:', error);
        }
    }

    renderThreats() {
        const list = document.getElementById('threats-list');
        const filter = document.getElementById('threats-filter')?.value || 'all';

        let filtered = this.threats;
        if (filter !== 'all') {
            filtered = this.threats.filter(t => t.severity === filter);
        }

        if (filtered.length === 0) {
            list.innerHTML = '<div class="empty-state">✅ Aucune menace détectée</div>';
            return;
        }

        list.innerHTML = filtered.map(threat => `
            <div class="threat-item ${threat.severity}">
                <div class="threat-icon">
                    ${this.getThreatIcon(threat.severity)}
                </div>
                <div class="threat-content">
                    <div class="threat-title">${threat.title}</div>
                    <div class="threat-description">${threat.description}</div>
                    <div class="threat-meta">
                        <span class="threat-source">Source: ${threat.source || 'N/A'}</span>
                        <span class="threat-time">${new Date(threat.detected_at).toLocaleString('fr-FR')}</span>
                    </div>
                </div>
                <div class="threat-actions">
                    <button class="btn-danger btn-sm" data-action="block" data-threat-id="${threat.id}">
                        🚫 Bloquer
                    </button>
                    <button class="btn-secondary btn-sm" data-action="dismiss" data-threat-id="${threat.id}">
                        ✅ Ignorer
                    </button>
                </div>
            </div>
        `).join('');
    }

    getThreatIcon(severity) {
        const icons = {
            'critical': '🔴',
            'high': '🟠',
            'medium': '🟡',
            'low': '🟢'
        };
        return icons[severity] || '⚪';
    }

    async loadAuthLogs() {
        try {
            const response = await fetch('/api/security/auth-logs?limit=20');
            const data = await response.json();
            this.renderAuthLogs(data.logs || []);
        } catch (error) {
            console.error('Erreur chargement logs auth:', error);
        }
    }

    renderAuthLogs(logs) {
        const list = document.getElementById('auth-logs-list');

        if (logs.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun log d\'authentification</div>';
            return;
        }

        list.innerHTML = logs.map(log => `
            <div class="auth-log-item ${log.success ? 'success' : 'failed'}">
                <div class="log-icon">${log.success ? '✅' : '❌'}</div>
                <div class="log-content">
                    <div class="log-user">${log.username || 'Inconnu'}</div>
                    <div class="log-ip">IP: ${log.ip_address}</div>
                    <div class="log-time">${new Date(log.timestamp).toLocaleString('fr-FR')}</div>
                </div>
                <div class="log-status">
                    <span class="status-badge ${log.success ? 'success' : 'failed'}">
                        ${log.success ? 'Succès' : 'Échec'}
                    </span>
                </div>
            </div>
        `).join('');
    }

    async loadIPLists() {
        try {
            const response = await fetch('/api/security/ip-lists');
            const data = await response.json();
            this.renderIPList('whitelist', data.whitelist || []);
            this.renderIPList('blacklist', data.blacklist || []);
        } catch (error) {
            console.error('Erreur chargement IP lists:', error);
        }
    }

    renderIPList(listType, ips) {
        const list = document.getElementById(listType);

        if (ips.length === 0) {
            list.innerHTML = `<div class="empty-state">Aucune IP en ${listType === 'whitelist' ? 'liste blanche' : 'liste noire'}</div>`;
            return;
        }

        list.innerHTML = ips.map(entry => `
            <div class="ip-item">
                <div class="ip-address">${entry.ip}</div>
                <div class="ip-reason">${entry.reason || 'Aucune raison'}</div>
                <div class="ip-date">Ajoutée: ${new Date(entry.added_at).toLocaleDateString('fr-FR')}</div>
                <button class="btn-danger btn-sm" data-action="remove-ip" data-ip="${entry.ip}" data-list="${listType}">
                    🗑️
                </button>
            </div>
        `).join('');
    }

    async loadRecommendations() {
        try {
            const response = await fetch('/api/security/recommendations');
            const data = await response.json();
            this.renderRecommendations(data.recommendations || []);
        } catch (error) {
            console.error('Erreur chargement recommandations:', error);
        }
    }

    renderRecommendations(recommendations) {
        const list = document.getElementById('recommendations-list');

        if (recommendations.length === 0) {
            list.innerHTML = '<div class="empty-state">✅ Tout est conforme</div>';
            return;
        }

        list.innerHTML = recommendations.map(rec => `
            <div class="recommendation-item ${rec.priority}">
                <div class="rec-icon">💡</div>
                <div class="rec-content">
                    <div class="rec-title">${rec.title}</div>
                    <div class="rec-description">${rec.description}</div>
                </div>
                <div class="rec-priority">
                    <span class="priority-badge ${rec.priority}">${rec.priority}</span>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Toggle security
        document.getElementById('toggle-security')?.addEventListener('click', () => {
            this.toggleSecurity();
        });

        // Security scan
        document.getElementById('security-scan')?.addEventListener('click', () => {
            this.runSecurityScan();
        });

        // Save features
        document.getElementById('save-security-features')?.addEventListener('click', () => {
            this.saveFeatures();
        });

        // Refresh threats
        document.getElementById('refresh-threats')?.addEventListener('click', () => {
            this.loadThreats();
        });

        // Refresh auth logs
        document.getElementById('refresh-auth-logs')?.addEventListener('click', () => {
            this.loadAuthLogs();
        });

        // Threats filter
        document.getElementById('threats-filter')?.addEventListener('change', () => {
            this.renderThreats();
        });

        // IP tabs
        this.container.querySelectorAll('.ip-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                this.switchIPTab(e.target.dataset.tab);
            });
        });

        // Add IP
        document.getElementById('add-ip-btn')?.addEventListener('click', () => {
            this.showIPModal();
        });

        // Close IP modal
        document.getElementById('close-ip-modal')?.addEventListener('click', () => {
            this.hideIPModal();
        });

        document.getElementById('cancel-ip')?.addEventListener('click', () => {
            this.hideIPModal();
        });

        // IP form
        document.getElementById('ip-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.addIP();
        });

        // Threat actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (!action) return;

            const threatId = action.dataset.threatId;
            const ip = action.dataset.ip;
            const listType = action.dataset.list;

            switch (action.dataset.action) {
                case 'block':
                    this.blockThreat(threatId);
                    break;
                case 'dismiss':
                    this.dismissThreat(threatId);
                    break;
                case 'remove-ip':
                    this.removeIP(ip, listType);
                    break;
            }
        });

        // Initial loads
        this.loadAuthLogs();
        this.loadIPLists();
        this.loadRecommendations();
    }

    switchIPTab(tabName) {
        this.container.querySelectorAll('.ip-tab').forEach(t => t.classList.remove('active'));
        this.container.querySelector(`[data-tab="${tabName}"]`)?.classList.add('active');

        this.container.querySelectorAll('.ip-list').forEach(l => l.classList.remove('active'));
        document.getElementById(tabName)?.classList.add('active');
    }

    showIPModal() {
        document.getElementById('ip-modal').classList.remove('hidden');
    }

    hideIPModal() {
        document.getElementById('ip-modal').classList.add('hidden');
        document.getElementById('ip-form').reset();
    }

    async addIP() {
        const form = document.getElementById('ip-form');
        const formData = new FormData(form);
        const data = Object.fromEntries(formData);

        try {
            const response = await fetch('/api/security/ip-lists', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });

            if (response.ok) {
                this.hideIPModal();
                await this.loadIPLists();
                this.showToast('IP ajoutée', 'success');
            }
        } catch (error) {
            console.error('Erreur ajout IP:', error);
            this.showToast('Erreur ajout IP', 'error');
        }
    }

    async removeIP(ip, listType) {
        if (!confirm(`Retirer ${ip} de la ${listType === 'whitelist' ? 'liste blanche' : 'liste noire'} ?`)) return;

        try {
            const response = await fetch(`/api/security/ip-lists/${listType}/${ip}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadIPLists();
                this.showToast('IP retirée', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression IP:', error);
        }
    }

    async toggleSecurity() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/security/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateSecurityStatus();
                this.showToast(`Sécurité ${isActive ? 'désactivée' : 'activée'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle security:', error);
        }
    }

    async runSecurityScan() {
        const btn = document.getElementById('security-scan');
        btn.disabled = true;
        btn.innerHTML = '<i class="icon-spinner"></i> Scan en cours...';

        try {
            const response = await fetch('/api/security/scan', { method: 'POST' });
            if (response.ok) {
                await this.loadSecurityStatus();
                await this.loadThreats();
                await this.loadRecommendations();
                this.showToast('Scan terminé', 'success');
            }
        } catch (error) {
            console.error('Erreur scan:', error);
            this.showToast('Erreur scan', 'error');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="icon-shield"></i> Scanner';
        }
    }

    async saveFeatures() {
        const features = {};
        this.container.querySelectorAll('.feature-toggle input[type="checkbox"]').forEach(cb => {
            features[cb.name] = cb.checked;
        });

        try {
            const response = await fetch('/api/security/features', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(features)
            });

            if (response.ok) {
                this.showToast('Paramètres sauvegardés', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde features:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async blockThreat(threatId) {
        try {
            const response = await fetch(`/api/security/threats/${threatId}/block`, {
                method: 'POST'
            });

            if (response.ok) {
                await this.loadThreats();
                this.showToast('Menace bloquée', 'success');
            }
        } catch (error) {
            console.error('Erreur blocage menace:', error);
        }
    }

    async dismissThreat(threatId) {
        try {
            const response = await fetch(`/api/security/threats/${threatId}/dismiss`, {
                method: 'POST'
            });

            if (response.ok) {
                await this.loadThreats();
                this.showToast('Menace ignorée', 'success');
            }
        } catch (error) {
            console.error('Erreur dismiss menace:', error);
        }
    }

    startAutoRefresh() {
        this.refreshInterval = setInterval(() => {
            this.loadSecurityStatus();
            this.loadThreats();
        }, 30000);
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

window.SecuritySection = SecuritySection;
