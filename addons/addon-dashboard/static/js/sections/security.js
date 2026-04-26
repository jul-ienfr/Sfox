/**
 * Security Dashboard Section - Dashboard Integration
 * Gestion de la sécurité: authentification JWT, rôles, permissions, audit log
 * 
 * Hérite de SectionBase pour les fonctionnalités communes
 */

class SecuritySection extends SectionBase {
    constructor(container) {
        super(container, 'security', {
            autoRefresh: true,
            refreshInterval: 30000
        });
        this.config = {};
        this.threats = [];
        this.auditLogs = [];
        this.users = [];
        this.currentUser = null;
    }

    async init() {
        await this.checkAuth();
        await this.render();
        await this.loadData();
        this.setupEventListeners();
        
        if (this.options.autoRefresh) {
            this.startAutoRefresh();
        }
    }

    /**
     * Charge toutes les données
     */
    async loadData() {
        await this.loadConfig();
        await this.loadSecurityStatus();
        await this.loadThreats();
    }

    /**
     * Vérifie si l'utilisateur est authentifié
     */
    async checkAuth() {
        const token = localStorage.getItem('auth_token');
        if (!token) {
            this.currentUser = null;
            return;
        }

        try {
            const response = await fetch('/api/auth/me', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            const data = await response.json();
            if (data.authenticated) {
                this.currentUser = data.user;
            } else {
                localStorage.removeItem('auth_token');
                this.currentUser = null;
            }
        } catch (error) {
            console.error('Auth check error:', error);
            this.currentUser = null;
        }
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

                    <!-- Auth Status Panel -->
                    <div class="auth-status-panel">
                        <div id="auth-content">
                            ${this.currentUser ? this.renderUserInfo() : this.renderLoginForm()}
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

                    <!-- User Management (Admin only) -->
                    ${this.currentUser?.role === 'admin' ? this.renderUserManagement() : ''}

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

                    <!-- User Modal (for create/edit) -->
                    <div id="user-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4 id="user-modal-title">Créer un utilisateur</h4>
                                <button class="modal-close" id="close-user-modal">&times;</button>
                            </div>
                            <form id="user-form">
                                <input type="hidden" name="user_id" id="edit-user-id">
                                <div class="form-group">
                                    <label>Nom d'utilisateur</label>
                                    <input type="text" name="username" id="user-username" required placeholder="username" minlength="3">
                                </div>
                                <div class="form-group">
                                    <label>Mot de passe <span id="password-hint">(min 4 caractères)</span></label>
                                    <input type="password" name="password" id="user-password" placeholder="••••••••" minlength="4">
                                </div>
                                <div class="form-group">
                                    <label>Email (optionnel)</label>
                                    <input type="email" name="email" id="user-email" placeholder="email@example.com">
                                </div>
                                <div class="form-group">
                                    <label>Rôle</label>
                                    <select name="role" id="user-role" required>
                                        <option value="viewer">Lecteur (lecture seule)</option>
                                        <option value="operator">Opérateur (peut lancer des checkouts)</option>
                                        <option value="admin">Administrateur (accès complet)</option>
                                    </select>
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-user">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Enregistrer</button>
                                </div>
                            </form>
                        </div>
                    </div>

                    <!-- Change Password Modal -->
                    <div id="password-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4>Changer le mot de passe</h4>
                                <button class="modal-close" id="close-password-modal">&times;</button>
                            </div>
                            <form id="password-form">
                                <div class="form-group">
                                    <label>Mot de passe actuel</label>
                                    <input type="password" name="current_password" id="current-password" required>
                                </div>
                                <div class="form-group">
                                    <label>Nouveau mot de passe</label>
                                    <input type="password" name="new_password" id="new-password" required minlength="4">
                                </div>
                                <div class="form-group">
                                    <label>Confirmer le nouveau mot de passe</label>
                                    <input type="password" name="confirm_password" id="confirm-password" required minlength="4">
                                </div>
                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-password">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Changer</button>
                                </div>
                            </form>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Render login form
     */
    renderLoginForm() {
        return `
            <div class="login-panel">
                <div class="login-header">
                    <h4>🔐 Connexion</h4>
                </div>
                <form id="login-form">
                    <div class="form-group">
                        <label>Nom d'utilisateur</label>
                        <input type="text" name="username" id="login-username" required placeholder="admin" autocomplete="username">
                    </div>
                    <div class="form-group">
                        <label>Mot de passe</label>
                        <input type="password" name="password" id="login-password" required placeholder="••••••••" autocomplete="current-password">
                    </div>
                    <div id="login-error" class="error-message hidden"></div>
                    <button type="submit" class="btn-primary btn-full">🔑 Se Connecter</button>
                </form>
                <div class="login-hint">
                    <small>Par défaut: admin / admin</small>
                </div>
            </div>
        `;
    }

    /**
     * Render user info when logged in
     */
    renderUserInfo() {
        const roleLabels = {
            'admin': '👑 Administrateur',
            'operator': '⚙️ Opérateur',
            'viewer': '👁️ Lecteur'
        };
        
        return `
            <div class="user-info-panel">
                <div class="user-avatar">
                    <span class="avatar-icon">👤</span>
                </div>
                <div class="user-details">
                    <div class="user-name">${this.escapeHtml(this.currentUser.username)}</div>
                    <div class="user-role">${roleLabels[this.currentUser.role] || this.currentUser.role}</div>
                </div>
                <div class="user-actions">
                    <button class="btn-secondary btn-sm" id="change-password-btn">🔑 Mot de passe</button>
                    <button class="btn-danger btn-sm" id="logout-btn">🚪 Déconnexion</button>
                </div>
            </div>
        `;
    }

    /**
     * Render user management panel (admin only)
     */
    renderUserManagement() {
        return `
            <div class="user-management-panel">
                <div class="subsection-header">
                    <h4>👥 Gestion des Utilisateurs</h4>
                    <button class="btn-primary" id="add-user-btn">➕ Nouvel Utilisateur</button>
                </div>
                <div class="users-list" id="users-list">
                    <div class="loading">Chargement...</div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/security/config');
            this.config = data.config || {};
            this.updateSecurityStatus();
            this.populateFeatures();
        } catch (error) {
            console.error('Erreur chargement config sécurité:', error);
        }
    }

    populateFeatures() {
        Object.keys(this.config).forEach(key => {
            const checkbox = this.$(`#${key}`);
            if (checkbox && checkbox.type === 'checkbox') {
                checkbox.checked = this.config[key];
            }
        });
    }

    updateSecurityStatus() {
        const status = this.$('#security-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadSecurityStatus() {
        try {
            const data = await this.apiGet('/api/security/status');
            this.updateSecurityLevel(data);
            this.updateStats(data);
        } catch (error) {
            console.error('Erreur chargement statut sécurité:', error);
        }
    }

    updateSecurityLevel(data) {
        const score = data.security_score || 0;
        const level = this.getSecurityLevel(score);
        
        const levelValue = this.$('#security-level-value');
        const scoreElem = this.$('#security-score');
        const levelBar = this.$('#security-level-bar');
        
        if (levelValue) levelValue.textContent = level.label;
        if (scoreElem) scoreElem.textContent = score + '/100';
        if (levelBar) {
            levelBar.style.width = score + '%';
            levelBar.className = 'level-fill ' + level.class;
        }
    }

    getSecurityLevel(score) {
        if (score >= 80) return { label: 'Excellent', class: 'excellent' };
        if (score >= 60) return { label: 'Bon', class: 'good' };
        if (score >= 40) return { label: 'Moyen', class: 'medium' };
        if (score >= 20) return { label: 'Faible', class: 'low' };
        return { label: 'Critique', class: 'critical' };
    }

    updateStats(data) {
        const threatsBlocked = this.$('#threats-blocked');
        const accessAttempts = this.$('#access-attempts');
        const activeConnections = this.$('#active-connections');
        const vulnerabilities = this.$('#vulnerabilities');
        
        if (threatsBlocked) threatsBlocked.textContent = data.threats_blocked || 0;
        if (accessAttempts) accessAttempts.textContent = data.access_attempts || 0;
        if (activeConnections) activeConnections.textContent = data.active_connections || 0;
        if (vulnerabilities) vulnerabilities.textContent = data.vulnerabilities || 0;
    }

    async loadThreats() {
        try {
            const data = await this.apiGet('/api/security/threats');
            this.threats = data.threats || [];
            this.renderThreats();
        } catch (error) {
            console.error('Erreur chargement menaces:', error);
        }
    }

    renderThreats() {
        const list = this.$('#threats-list');
        if (!list) return;
        
        const filter = this.$('#threats-filter')?.value || 'all';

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
                    <div class="threat-title">${this.escapeHtml(threat.title)}</div>
                    <div class="threat-description">${this.escapeHtml(threat.description)}</div>
                    <div class="threat-meta">
                        <span class="threat-source">Source: ${this.escapeHtml(threat.source || 'N/A')}</span>
                        <span class="threat-time">${this.formatDate(threat.detected_at)}</span>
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
            const data = await this.apiGet('/api/security/auth-logs?limit=20');
            this.renderAuthLogs(data.logs || []);
        } catch (error) {
            console.error('Erreur chargement logs auth:', error);
        }
    }

    renderAuthLogs(logs) {
        const list = this.$('#auth-logs-list');
        if (!list) return;

        if (logs.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun log d\'authentification</div>';
            return;
        }

        list.innerHTML = logs.map(log => `
            <div class="auth-log-item ${log.success ? 'success' : 'failed'}">
                <div class="log-icon">${log.success ? '✅' : '❌'}</div>
                <div class="log-content">
                    <div class="log-user">${this.escapeHtml(log.username || 'Inconnu')}</div>
                    <div class="log-ip">IP: ${this.escapeHtml(log.ip_address || 'N/A')}</div>
                    <div class="log-time">${this.formatDate(log.timestamp)}</div>
                </div>
                <div class="log-status">
                    <span class="status-badge ${log.success ? 'success' : 'failed'}">
                        ${log.success ? 'Succès' : 'Échec'}
                    </span>
                </div>
            </div>
        `).join('');
    }

    async loadUsers() {
        if (this.currentUser?.role !== 'admin') return;
        
        const token = localStorage.getItem('auth_token');
        try {
            const response = await fetch('/api/security/users', {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            const data = await response.json();
            this.users = data.users || [];
            this.renderUsers();
        } catch (error) {
            console.error('Erreur chargement utilisateurs:', error);
        }
    }

    renderUsers() {
        const list = this.$('#users-list');
        if (!list) return;

        if (this.users.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun utilisateur</div>';
            return;
        }

        const roleLabels = {
            'admin': '👑 Admin',
            'operator': '⚙️ Opérateur',
            'viewer': '👁️ Lecteur'
        };

        list.innerHTML = this.users.map(user => `
            <div class="user-item ${user.active ? '' : 'inactive'}">
                <div class="user-avatar-small">👤</div>
                <div class="user-info">
                    <div class="user-name">${this.escapeHtml(user.username)}</div>
                    <div class="user-meta">
                        <span class="user-role-badge ${user.role}">${roleLabels[user.role] || user.role}</span>
                        ${user.email ? `<span class="user-email">${this.escapeHtml(user.email)}</span>` : ''}
                        ${user.last_login ? `<span class="user-last-login">Dernière connexion: ${this.formatDate(user.last_login, { hour: undefined, minute: undefined })}</span>` : ''}
                    </div>
                </div>
                <div class="user-actions">
                    <button class="btn-secondary btn-sm" data-action="edit-user" data-user-id="${user.id}">
                        ✏️ Modifier
                    </button>
                    ${user.username !== this.currentUser?.username ? `
                        <button class="btn-danger btn-sm" data-action="delete-user" data-user-id="${user.id}">
                            🗑️ Supprimer
                        </button>
                    ` : ''}
                </div>
            </div>
        `).join('');
    }

    async loadIPLists() {
        try {
            const data = await this.apiGet('/api/security/ip-lists');
            this.renderIPList('whitelist', data.whitelist || []);
            this.renderIPList('blacklist', data.blacklist || []);
        } catch (error) {
            console.error('Erreur chargement IP lists:', error);
        }
    }

    renderIPList(listType, ips) {
        const list = this.$(`#${listType}`);
        if (!list) return;

        if (ips.length === 0) {
            list.innerHTML = `<div class="empty-state">Aucune IP en ${listType === 'whitelist' ? 'liste blanche' : 'liste noire'}</div>`;
            return;
        }

        list.innerHTML = ips.map(entry => `
            <div class="ip-item">
                <div class="ip-address">${this.escapeHtml(entry.ip)}</div>
                <div class="ip-reason">${this.escapeHtml(entry.reason || 'Aucune raison')}</div>
                <div class="ip-date">Ajoutée: ${this.formatDate(entry.added_at, { hour: undefined, minute: undefined })}</div>
                <button class="btn-danger btn-sm" data-action="remove-ip" data-ip="${entry.ip}" data-list="${listType}">
                    🗑️
                </button>
            </div>
        `).join('');
    }

    async loadRecommendations() {
        try {
            const data = await this.apiGet('/api/security/recommendations');
            this.renderRecommendations(data.recommendations || []);
        } catch (error) {
            console.error('Erreur chargement recommandations:', error);
        }
    }

    renderRecommendations(recommendations) {
        const list = this.$('#recommendations-list');
        if (!list) return;

        if (recommendations.length === 0) {
            list.innerHTML = '<div class="empty-state">✅ Tout est conforme</div>';
            return;
        }

        list.innerHTML = recommendations.map(rec => `
            <div class="recommendation-item ${rec.priority}">
                <div class="rec-icon">💡</div>
                <div class="rec-content">
                    <div class="rec-title">${this.escapeHtml(rec.title)}</div>
                    <div class="rec-description">${this.escapeHtml(rec.description)}</div>
                </div>
                <div class="rec-priority">
                    <span class="priority-badge ${rec.priority}">${rec.priority}</span>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Login form
        this.$('#login-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleLogin();
        });

        // Logout button
        this.$('#logout-btn')?.addEventListener('click', () => {
            this.handleLogout();
        });

        // Change password button
        this.$('#change-password-btn')?.addEventListener('click', () => {
            this.showPasswordModal();
        });

        // Password form
        this.$('#password-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleChangePassword();
        });

        // Close password modal
        this.$('#close-password-modal')?.addEventListener('click', () => {
            this.hidePasswordModal();
        });
        this.$('#cancel-password')?.addEventListener('click', () => {
            this.hidePasswordModal();
        });

        // Toggle security
        this.$('#toggle-security')?.addEventListener('click', () => {
            this.toggleSecurity();
        });

        // Security scan
        this.$('#security-scan')?.addEventListener('click', () => {
            this.runSecurityScan();
        });

        // Save features
        this.$('#save-security-features')?.addEventListener('click', () => {
            this.saveFeatures();
        });

        // Refresh threats
        this.$('#refresh-threats')?.addEventListener('click', () => {
            this.loadThreats();
        });

        // Refresh auth logs
        this.$('#refresh-auth-logs')?.addEventListener('click', () => {
            this.loadAuthLogs();
        });

        // Threats filter
        this.$('#threats-filter')?.addEventListener('change', () => {
            this.renderThreats();
        });

        // IP tabs
        this.$$('.ip-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                this.switchIPTab(e.target.dataset.tab);
            });
        });

        // Add IP
        this.$('#add-ip-btn')?.addEventListener('click', () => {
            this.showIPModal();
        });

        // Close IP modal
        this.$('#close-ip-modal')?.addEventListener('click', () => {
            this.hideIPModal();
        });

        this.$('#cancel-ip')?.addEventListener('click', () => {
            this.hideIPModal();
        });

        // IP form
        this.$('#ip-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.addIP();
        });

        // Add user button
        this.$('#add-user-btn')?.addEventListener('click', () => {
            this.showUserModal();
        });

        // Close user modal
        this.$('#close-user-modal')?.addEventListener('click', () => {
            this.hideUserModal();
        });
        this.$('#cancel-user')?.addEventListener('click', () => {
            this.hideUserModal();
        });

        // User form
        this.$('#user-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleUserSubmit();
        });

        // Action delegation using inherited delegate method
        this.delegate('click', '[data-action]', (e, target) => {
            const action = target.dataset.action;
            const threatId = target.dataset.threatId;
            const ip = target.dataset.ip;
            const listType = target.dataset.list;
            const userId = target.dataset.userId;

            switch (action) {
                case 'block':
                    this.blockThreat(threatId);
                    break;
                case 'dismiss':
                    this.dismissThreat(threatId);
                    break;
                case 'remove-ip':
                    this.removeIP(ip, listType);
                    break;
                case 'edit-user':
                    this.editUser(userId);
                    break;
                case 'delete-user':
                    this.deleteUser(userId);
                    break;
            }
        });

        // Initial loads
        this.loadAuthLogs();
        this.loadIPLists();
        this.loadRecommendations();
        if (this.currentUser?.role === 'admin') {
            this.loadUsers();
        }
    }

    // ==================== Authentication ====================

    async handleLogin() {
        const username = this.$('#login-username').value;
        const password = this.$('#login-password').value;
        const errorDiv = this.$('#login-error');

        try {
            const data = await this.apiPost('/api/auth/login', { username, password });

            if (data.authenticated) {
                localStorage.setItem('auth_token', data.token);
                this.currentUser = data.user;
                this.showSuccess('Connexion réussie');
                // Re-render the page to show user info and admin features
                await this.render();
                this.setupEventListeners();
                await this.loadSecurityStatus();
            } else {
                if (errorDiv) {
                    errorDiv.textContent = data.error || 'Identifiants invalides';
                    errorDiv.classList.remove('hidden');
                }
            }
        } catch (error) {
            console.error('Erreur login:', error);
            if (errorDiv) {
                errorDiv.textContent = 'Erreur de connexion au serveur';
                errorDiv.classList.remove('hidden');
            }
        }
    }

    async handleLogout() {
        const token = localStorage.getItem('auth_token');
        
        try {
            await fetch('/api/auth/logout', {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({})
            });
        } catch (error) {
            console.error('Erreur logout:', error);
        }

        localStorage.removeItem('auth_token');
        this.currentUser = null;
        this.showInfo('Déconnexion réussie');
        
        // Re-render to show login form
        await this.render();
        this.setupEventListeners();
    }

    showPasswordModal() {
        this.$('#password-modal')?.classList.remove('hidden');
        this.$('#password-form')?.reset();
    }

    hidePasswordModal() {
        this.$('#password-modal')?.classList.add('hidden');
    }

    async handleChangePassword() {
        const currentPassword = this.$('#current-password').value;
        const newPassword = this.$('#new-password').value;
        const confirmPassword = this.$('#confirm-password').value;
        const token = localStorage.getItem('auth_token');

        if (newPassword !== confirmPassword) {
            this.showToastError('Les mots de passe ne correspondent pas');
            return;
        }

        try {
            const response = await fetch('/api/auth/change-password', {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({
                    current_password: currentPassword,
                    new_password: newPassword
                })
            });

            const data = await response.json();

            if (data.success) {
                this.hidePasswordModal();
                this.showSuccess('Mot de passe modifié');
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('Erreur changement mot de passe:', error);
            this.showToastError('Erreur serveur');
        }
    }

    // ==================== User Management ====================

    showUserModal(user = null) {
        const modal = this.$('#user-modal');
        const title = this.$('#user-modal-title');
        const form = this.$('#user-form');
        const passwordInput = this.$('#user-password');
        const passwordHint = this.$('#password-hint');
        
        form?.reset();
        
        if (user) {
            // Edit mode
            title.textContent = 'Modifier l\'utilisateur';
            this.$('#edit-user-id').value = user.id;
            this.$('#user-username').value = user.username;
            this.$('#user-username').disabled = true;
            this.$('#user-email').value = user.email || '';
            this.$('#user-role').value = user.role;
            passwordInput.required = false;
            passwordHint.textContent = '(laisser vide pour ne pas changer)';
        } else {
            // Create mode
            title.textContent = 'Créer un utilisateur';
            this.$('#edit-user-id').value = '';
            this.$('#user-username').disabled = false;
            passwordInput.required = true;
            passwordHint.textContent = '(min 4 caractères)';
        }
        
        modal?.classList.remove('hidden');
    }

    hideUserModal() {
        this.$('#user-modal')?.classList.add('hidden');
        this.$('#user-username').disabled = false;
    }

    async handleUserSubmit() {
        const userId = this.$('#edit-user-id').value;
        const username = this.$('#user-username').value;
        const password = this.$('#user-password').value;
        const email = this.$('#user-email').value;
        const role = this.$('#user-role').value;
        const token = localStorage.getItem('auth_token');

        try {
            let response;
            
            if (userId) {
                // Update existing user
                const updateData = { role, email };
                if (password) updateData.password = password;
                
                response = await fetch(`/api/security/users/${userId}/update`, {
                    method: 'POST',
                    headers: { 
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${token}`
                    },
                    body: JSON.stringify(updateData)
                });
            } else {
                // Create new user
                response = await fetch('/api/auth/register', {
                    method: 'POST',
                    headers: { 
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${token}`
                    },
                    body: JSON.stringify({ username, password, role, email })
                });
            }

            const data = await response.json();

            if (data.success) {
                this.hideUserModal();
                await this.loadUsers();
                this.showSuccess(userId ? 'Utilisateur modifié' : 'Utilisateur créé');
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('Erreur gestion utilisateur:', error);
            this.showToastError('Erreur serveur');
        }
    }

    editUser(userId) {
        const user = this.users.find(u => u.id == userId);
        if (user) {
            this.showUserModal(user);
        }
    }

    async deleteUser(userId) {
        if (!confirm('Supprimer cet utilisateur ?')) return;
        
        const token = localStorage.getItem('auth_token');
        
        try {
            const response = await fetch(`/api/security/users/${userId}/delete`, {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                }
            });

            const data = await response.json();

            if (data.success) {
                await this.loadUsers();
                this.showSuccess('Utilisateur supprimé');
            } else {
                this.showToastError(data.error || 'Erreur');
            }
        } catch (error) {
            console.error('Erreur suppression utilisateur:', error);
            this.showToastError('Erreur serveur');
        }
    }

    // ==================== IP & Threats ====================

    switchIPTab(tabName) {
        this.$$('.ip-tab').forEach(t => t.classList.remove('active'));
        this.$(`[data-tab="${tabName}"]`)?.classList.add('active');

        this.$$('.ip-list').forEach(l => l.classList.remove('active'));
        this.$(`#${tabName}`)?.classList.add('active');
    }

    showIPModal() {
        this.$('#ip-modal')?.classList.remove('hidden');
    }

    hideIPModal() {
        this.$('#ip-modal')?.classList.add('hidden');
        this.$('#ip-form')?.reset();
    }

    async addIP() {
        const form = this.$('#ip-form');
        const data = this.getFormData(form);

        try {
            await this.apiPost('/api/security/ip-lists', data);
            this.hideIPModal();
            await this.loadIPLists();
            this.showSuccess('IP ajoutée');
        } catch (error) {
            console.error('Erreur ajout IP:', error);
            this.showToastError('Erreur ajout IP');
        }
    }

    async removeIP(ip, listType) {
        if (!confirm(`Retirer ${ip} de la ${listType === 'whitelist' ? 'liste blanche' : 'liste noire'} ?`)) return;

        try {
            await this.apiDelete(`/api/security/ip-lists/${listType}/${ip}`);
            await this.loadIPLists();
            this.showSuccess('IP retirée');
        } catch (error) {
            console.error('Erreur suppression IP:', error);
        }
    }

    async toggleSecurity() {
        const isActive = this.config.active;

        try {
            await this.apiPost('/api/security/toggle', { active: !isActive });
            this.config.active = !isActive;
            this.updateSecurityStatus();
            this.showSuccess(`Sécurité ${isActive ? 'désactivée' : 'activée'}`);
        } catch (error) {
            console.error('Erreur toggle security:', error);
        }
    }

    async runSecurityScan() {
        const btn = this.$('#security-scan');
        if (!btn) return;
        
        btn.disabled = true;
        btn.innerHTML = '<i class="icon-spinner"></i> Scan en cours...';

        try {
            await this.apiPost('/api/security/scan', {});
            await this.loadSecurityStatus();
            await this.loadThreats();
            await this.loadRecommendations();
            this.showSuccess('Scan terminé');
        } catch (error) {
            console.error('Erreur scan:', error);
            this.showToastError('Erreur scan');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="icon-shield"></i> Scanner';
        }
    }

    async saveFeatures() {
        const features = {};
        this.$$('.feature-toggle input[type="checkbox"]').forEach(cb => {
            features[cb.name] = cb.checked;
        });

        try {
            await this.apiPost('/api/security/features', features);
            this.showSuccess('Paramètres sauvegardés');
        } catch (error) {
            console.error('Erreur sauvegarde features:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    async blockThreat(threatId) {
        try {
            await this.apiPost(`/api/security/threats/${threatId}/block`, {});
            await this.loadThreats();
            this.showSuccess('Menace bloquée');
        } catch (error) {
            console.error('Erreur blocage menace:', error);
        }
    }

    async dismissThreat(threatId) {
        try {
            await this.apiPost(`/api/security/threats/${threatId}/dismiss`, {});
            await this.loadThreats();
            this.showSuccess('Menace ignorée');
        } catch (error) {
            console.error('Erreur dismiss menace:', error);
        }
    }

    /**
     * Nettoyage (surcharge de SectionBase)
     */
    onDestroy() {
        // L'auto-refresh est géré par SectionBase.destroy()
    }
}

window.SecuritySection = SecuritySection;
