/**
 * Section Email Manager
 * Gestion des comptes email et extraction OTP
 * @extends SectionBase
 */

class EmailSection extends SectionBase {
    constructor(container) {
        super(container, 'email', {
            autoRefresh: false
        });
        this.accounts = [];
        this.emails = [];
        this.currentAccount = null;
        this.stats = {};
        this.userAutoRefreshInterval = null;
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadAccounts(),
            this.loadStats()
        ]);
    }

    renderContent() {
        return `
            <div class="email-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Header avec stats -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📧 Email Manager - Comptes & OTP</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" id="email-refresh-all">
                                🔄 Actualiser
                            </button>
                            <button class="btn btn-sm btn-primary" id="email-add-account">
                                + Ajouter un compte
                            </button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="email-stats" style="display: flex; gap: 2rem; flex-wrap: wrap;">
                            <div class="stat-item">
                                <span class="stat-value" id="stat-accounts">-</span>
                                <span class="stat-label">Comptes</span>
                            </div>
                            <div class="stat-item">
                                <span class="stat-value" id="stat-emails-total">-</span>
                                <span class="stat-label">Emails reçus</span>
                            </div>
                            <div class="stat-item">
                                <span class="stat-value" id="stat-disposables">-</span>
                                <span class="stat-label">Jetables</span>
                            </div>
                            <div class="stat-item">
                                <span class="stat-value" id="stat-email-otp">-</span>
                                <span class="stat-label">OTP extraits</span>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Grille principale -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)); gap: 1rem;">
                    
                    <!-- Comptes Email -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">👤 Comptes Email</div>
                            <span class="badge badge-info" id="accounts-count">0</span>
                        </div>
                        <div class="card-body">
                            <div id="accounts-list" style="max-height: 300px; overflow-y: auto;">
                                <p style="color: var(--text-secondary); text-align: center;">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Emails Jetables -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🗑️ Emails Jetables</div>
                        </div>
                        <div class="card-body">
                            <p style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 1rem;">
                                Générez un email jetable pour les inscriptions temporaires.
                            </p>
                            <div style="display: flex; gap: 0.5rem; margin-bottom: 1rem;">
                                <select id="disposable-provider" class="form-control" style="flex: 1;">
                                    <option value="guerrilla">Guerrilla Mail</option>
                                    <option value="10min">10 Minute Mail</option>
                                    <option value="tempmail">Temp-Mail</option>
                                </select>
                                <button class="btn btn-primary" id="generate-disposable">Générer</button>
                            </div>
                            <div id="disposable-result" style="display: none;">
                                <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <div style="display: flex; align-items: center; gap: 0.5rem;">
                                        <input type="text" id="disposable-address" class="form-control" readonly style="font-family: monospace;">
                                        <button class="btn btn-sm btn-secondary" id="copy-disposable">📋</button>
                                    </div>
                                    <p id="disposable-expiry" style="font-size: 0.85rem; color: var(--text-secondary); margin: 0.5rem 0 0;"></p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Emails & OTP -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)); gap: 1rem;">
                    
                    <!-- Emails Reçus -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📨 Emails Reçus</div>
                            <div class="card-actions">
                                <select id="filter-account" class="form-control" style="width: auto; font-size: 0.85rem;">
                                    <option value="">Sélectionner un compte</option>
                                </select>
                                <button class="btn btn-sm btn-secondary" id="check-emails">Vérifier</button>
                            </div>
                        </div>
                        <div class="card-body">
                            <div id="emails-list" style="max-height: 350px; overflow-y: auto;">
                                <p style="color: var(--text-secondary); text-align: center;">
                                    Sélectionnez un compte pour voir les emails
                                </p>
                            </div>
                        </div>
                    </div>

                    <!-- Extraction OTP -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🔐 Extraction OTP</div>
                        </div>
                        <div class="card-body">
                            <div id="email-otp-result" style="margin-bottom: 1rem; display: none;">
                                <div style="padding: 1rem; background: var(--bg-success); border-radius: 8px; text-align: center;">
                                    <p style="margin: 0; font-size: 0.85rem;">OTP/Code trouvé:</p>
                                    <p id="email-otp-code" style="margin: 0.5rem 0; font-size: 2rem; font-weight: bold; letter-spacing: 0.3rem;"></p>
                                    <button class="btn btn-sm btn-secondary" id="copy-email-otp">📋 Copier</button>
                                </div>
                            </div>

                            <div style="margin-bottom: 1rem;">
                                <label style="font-weight: 500; margin-bottom: 0.5rem; display: block;">Attendre OTP par email:</label>
                                <div style="display: flex; gap: 0.5rem;">
                                    <select id="otp-email-account" class="form-control" style="flex: 1;">
                                        <option value="">Sélectionner un compte</option>
                                    </select>
                                    <input type="number" id="email-otp-timeout" class="form-control" style="width: 80px;" value="180" placeholder="Timeout">
                                    <button class="btn btn-primary" id="start-email-otp-wait">⏳ Attendre</button>
                                </div>
                            </div>

                            <div style="margin-bottom: 1rem;">
                                <label style="font-weight: 500; margin-bottom: 0.5rem; display: block;">Filtrer par expéditeur:</label>
                                <input type="text" id="otp-sender-filter" class="form-control" placeholder="ex: noreply@amazon.fr">
                            </div>

                            <div>
                                <label style="font-weight: 500; margin-bottom: 0.5rem; display: block;">Extraction manuelle:</label>
                                <textarea id="email-otp-text" class="form-control" rows="3" placeholder="Collez le contenu de l'email ici..."></textarea>
                                <button class="btn btn-secondary" style="margin-top: 0.5rem;" id="manual-email-extract">🔍 Extraire</button>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Auto-refresh & Settings -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚙️ Paramètres</div>
                    </div>
                    <div class="card-body" style="display: flex; gap: 2rem; flex-wrap: wrap;">
                        <div class="form-group">
                            <label>
                                <input type="checkbox" id="email-auto-refresh">
                                Auto-refresh des emails
                            </label>
                        </div>
                        <div class="form-group">
                            <label>Intervalle (secondes)</label>
                            <input type="number" id="email-refresh-interval" class="form-control" value="30" min="10" max="300" style="width: 100px;">
                        </div>
                    </div>
                </div>

                <!-- Modal: Ajouter compte -->
                <div id="add-account-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 450px;">
                        <div class="modal-header">
                            <h3>👤 Ajouter un compte email</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Adresse email *</label>
                                <input type="email" id="new-email-address" class="form-control" placeholder="exemple@gmail.com">
                            </div>
                            <div class="form-group">
                                <label>Mot de passe / App Password</label>
                                <input type="password" id="new-email-password" class="form-control" placeholder="Mot de passe ou token">
                            </div>
                            <div class="form-group">
                                <label>Provider</label>
                                <select id="new-email-provider" class="form-control">
                                    <option value="auto">Auto-détection</option>
                                    <option value="gmail">Gmail (IMAP)</option>
                                    <option value="outlook">Outlook/Hotmail</option>
                                    <option value="yahoo">Yahoo</option>
                                    <option value="imap">IMAP personnalisé</option>
                                </select>
                            </div>
                            <div id="imap-custom-fields" style="display: none;">
                                <div class="form-group">
                                    <label>Serveur IMAP</label>
                                    <input type="text" id="new-imap-server" class="form-control" placeholder="imap.exemple.com">
                                </div>
                                <div class="form-group">
                                    <label>Port</label>
                                    <input type="number" id="new-imap-port" class="form-control" value="993">
                                </div>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="confirm-add-account">Ajouter</button>
                        </div>
                    </div>
                </div>

                <!-- Modal: Voir email -->
                <div id="view-email-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 600px;">
                        <div class="modal-header">
                            <h3 id="view-email-subject">Email</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div style="margin-bottom: 1rem; padding-bottom: 1rem; border-bottom: 1px solid var(--border);">
                                <p style="margin: 0;"><strong>De:</strong> <span id="view-email-from"></span></p>
                                <p style="margin: 0.25rem 0 0;"><strong>Date:</strong> <span id="view-email-date"></span></p>
                            </div>
                            <div id="view-email-body" style="max-height: 400px; overflow-y: auto;"></div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-primary" id="extract-from-view">🔍 Extraire OTP</button>
                            <button class="btn btn-secondary modal-close">Fermer</button>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .stat-item { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px; min-width: 100px; }
                .stat-value { font-size: 1.5rem; font-weight: bold; color: var(--primary); }
                .stat-label { font-size: 0.85rem; color: var(--text-secondary); }
                .account-item { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; cursor: pointer; transition: background 0.2s; }
                .account-item:hover { background: var(--bg-tertiary); }
                .account-item.active { border: 2px solid var(--primary); }
                .email-item { padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; cursor: pointer; transition: background 0.2s; }
                .email-item:hover { background: var(--bg-tertiary); }
                .email-item.unread { border-left: 3px solid var(--primary); }
            </style>
        `;
    }

    // ========== API CALLS ==========

    async loadAccounts() {
        try {
            const data = await this.apiGet('/api/email/accounts');
            this.accounts = Array.isArray(data) ? data : [];
            this.renderAccountsList();
        } catch (error) {
            console.error('[Email] Erreur chargement comptes:', error);
        }
    }

    async loadStats() {
        try {
            const data = await this.apiGet('/api/email/stats');
            this.stats = data || {};
            this.renderStats();
        } catch (error) {
            console.error('[Email] Erreur chargement stats:', error);
        }
    }

    async addAccount(accountData) {
        try {
            const result = await this.apiPost('/api/email/accounts', accountData);
            if (result.error) {
                this.showToastError(`Erreur: ${result.error}`);
                return false;
            }
            this.showSuccess('Compte ajouté avec succès');
            await this.loadAccounts();
            return true;
        } catch (error) {
            console.error('[Email] Erreur ajout compte:', error);
            this.showToastError('Erreur lors de l\'ajout du compte');
            return false;
        }
    }

    async deleteAccount(accountId) {
        try {
            await this.apiDelete(`/api/email/accounts/${accountId}`);
            this.showSuccess('Compte supprimé');
            await this.loadAccounts();
        } catch (error) {
            this.showToastError('Erreur lors de la suppression');
        }
    }

    async loadEmails(accountId, options = {}) {
        try {
            const params = new URLSearchParams({
                limit: options.limit || 50,
                folder: options.folder || 'INBOX'
            });
            const data = await this.apiGet(`/api/email/accounts/${accountId}/emails?${params}`);
            this.emails = Array.isArray(data) ? data : [];
            this.currentAccount = accountId;
            this.renderEmailsList();
        } catch (error) {
            console.error('[Email] Erreur chargement emails:', error);
            this.showToastError('Erreur chargement des emails');
        }
    }

    async getEmail(accountId, emailId) {
        try {
            return await this.apiGet(`/api/email/accounts/${accountId}/emails/${emailId}`);
        } catch (error) {
            console.error('[Email] Erreur récupération email:', error);
            return null;
        }
    }

    async generateDisposable(provider = 'guerrilla') {
        try {
            this.showInfo('Génération en cours...');
            const data = await this.apiPost('/api/email/disposable', { provider });
            
            if (data.error) {
                this.showToastError(`Erreur: ${data.error}`);
                return null;
            }
            
            this.showSuccess('Email jetable généré');
            return data;
        } catch (error) {
            console.error('[Email] Erreur génération email jetable:', error);
            this.showToastError('Erreur génération');
            return null;
        }
    }

    async waitForOTP(accountId, options = {}) {
        try {
            const params = new URLSearchParams({
                timeout: options.timeout || 180,
                ...(options.sender && { sender: options.sender })
            });
            
            this.showInfo('Attente d\'un email avec OTP...');
            const data = await this.apiGet(`/api/email/accounts/${accountId}/wait-otp?${params}`);
            
            if (data.otp) {
                this.showSuccess(`OTP trouvé: ${data.otp}`);
                return data.otp;
            } else {
                this.showWarning('Timeout - Aucun OTP trouvé');
                return null;
            }
        } catch (error) {
            console.error('[Email] Erreur attente OTP:', error);
            this.showToastError('Erreur lors de l\'attente');
            return null;
        }
    }

    async extractOTP(text) {
        try {
            const data = await this.apiPost('/api/email/extract-otp', { text });
            return data.otp;
        } catch (error) {
            return null;
        }
    }

    // ========== RENDERING ==========

    renderAccountsList() {
        const container = this.$('#accounts-list');
        const countBadge = this.$('#accounts-count');
        const filterSelect = this.$('#filter-account');
        const otpSelect = this.$('#otp-email-account');
        
        if (countBadge) countBadge.textContent = this.accounts.length;
        
        // Update selects
        const updateSelect = (select) => {
            if (!select) return;
            const current = select.value;
            select.innerHTML = '<option value="">Sélectionner un compte</option>';
            this.accounts.forEach(a => {
                select.innerHTML += `<option value="${a.id}" ${a.id === current ? 'selected' : ''}>${this.escapeHtml(a.email)}</option>`;
            });
        };
        
        updateSelect(filterSelect);
        updateSelect(otpSelect);
        
        if (!container) return;
        
        if (this.accounts.length === 0) {
            container.innerHTML = `
                <p style="color: var(--text-secondary); text-align: center;">
                    Aucun compte configuré.<br>
                    <button class="btn btn-sm btn-primary" style="margin-top: 0.5rem;" id="inline-add-account">+ Ajouter</button>
                </p>
            `;
            return;
        }
        
        container.innerHTML = this.accounts.map(a => `
            <div class="account-item ${this.currentAccount === a.id ? 'active' : ''}" data-id="${a.id}">
                <span style="font-size: 1.5rem;">${this.getProviderIcon(a.provider)}</span>
                <div style="flex: 1; min-width: 0;">
                    <div style="font-weight: 500; overflow: hidden; text-overflow: ellipsis;">${this.escapeHtml(a.email)}</div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                        ${a.emails_count || 0} emails • ${a.provider}
                    </div>
                </div>
                <button class="btn btn-sm btn-danger" data-action="delete" data-id="${a.id}">🗑️</button>
            </div>
        `).join('');
    }

    renderEmailsList() {
        const container = this.$('#emails-list');
        if (!container) return;
        
        if (this.emails.length === 0) {
            container.innerHTML = '<p style="color: var(--text-secondary); text-align: center;">Aucun email</p>';
            return;
        }
        
        container.innerHTML = this.emails.map(e => `
            <div class="email-item ${!e.read ? 'unread' : ''}" data-account="${this.currentAccount}" data-email="${e.id}">
                <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                    <span style="font-weight: ${!e.read ? 'bold' : 'normal'}; font-size: 0.9rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${this.escapeHtml(e.from)}</span>
                    <span style="font-size: 0.8rem; color: var(--text-secondary); flex-shrink: 0; margin-left: 0.5rem;">${this.timeAgo(e.date)}</span>
                </div>
                <div style="font-size: 0.9rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${this.escapeHtml(e.subject)}</div>
                ${e.has_otp ? '<span class="badge badge-success" style="margin-top: 0.25rem;">OTP détecté</span>' : ''}
            </div>
        `).join('');
    }

    renderStats() {
        const accountsEl = this.$('#stat-accounts');
        const emailsEl = this.$('#stat-emails-total');
        const disposablesEl = this.$('#stat-disposables');
        const otpEl = this.$('#stat-email-otp');
        
        if (accountsEl) accountsEl.textContent = this.stats.accounts_count || 0;
        if (emailsEl) emailsEl.textContent = this.stats.total_emails || 0;
        if (disposablesEl) disposablesEl.textContent = this.stats.disposable_used || 0;
        if (otpEl) otpEl.textContent = this.stats.otp_extracted || 0;
    }

    // ========== HELPERS ==========

    getProviderIcon(provider) {
        const icons = {
            'gmail': '📧',
            'outlook': '📬',
            'yahoo': '📪',
            'disposable': '🗑️',
            'imap': '📥'
        };
        return icons[provider] || '✉️';
    }

    displayOTP(otp) {
        const resultSection = this.$('#email-otp-result');
        const codeSpan = this.$('#email-otp-code');
        
        if (resultSection && codeSpan) {
            resultSection.style.display = 'block';
            codeSpan.textContent = otp;
        }
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        this.delegate('click', '#email-refresh-all', () => this.loadData());
        this.delegate('click', '#email-add-account, #inline-add-account', () => this.openAddAccount());
        
        this.delegate('click', '.modal-close, .modal-backdrop', (e) => {
            this.$('#add-account-modal')?.classList.add('hidden');
            this.$('#view-email-modal')?.classList.add('hidden');
        });
        
        this.delegate('change', '#new-email-provider', () => this.toggleIMAPFields());
        this.delegate('click', '#confirm-add-account', () => this.confirmAddAccount());
        
        this.delegate('change', '#filter-account', () => this.onAccountSelect());
        this.delegate('click', '#check-emails', () => this.checkEmails());
        
        this.delegate('click', '#generate-disposable', () => this.onGenerateDisposable());
        this.delegate('click', '#copy-disposable', () => this.copyDisposable());
        
        this.delegate('click', '#start-email-otp-wait', () => this.startOTPWait());
        this.delegate('click', '#manual-email-extract', () => this.manualExtract());
        this.delegate('click', '#copy-email-otp', () => this.copyOTP());
        this.delegate('click', '#extract-from-view', () => this.extractFromView());
        
        this.delegate('change', '#email-auto-refresh', () => this.toggleAutoRefresh());
        
        // Account click to select
        this.delegate('click', '.account-item', (e, target) => {
            if (target.closest('[data-action]')) return;
            const id = target.dataset.id || target.closest('.account-item')?.dataset.id;
            if (id) {
                this.selectAccount(id);
            }
        });
        
        // Delete account
        this.delegate('click', '[data-action="delete"]', (e, target) => {
            e.stopPropagation();
            const id = target.dataset.id;
            if (confirm('Supprimer ce compte ?')) {
                this.deleteAccount(id);
            }
        });
        
        // Email click to view
        this.delegate('click', '.email-item', (e, target) => {
            const item = target.closest('.email-item');
            if (item) {
                this.viewEmail(item.dataset.account, item.dataset.email);
            }
        });
    }

    openAddAccount() {
        this.$('#add-account-modal')?.classList.remove('hidden');
    }

    toggleIMAPFields() {
        const provider = this.$('#new-email-provider')?.value;
        const customFields = this.$('#imap-custom-fields');
        if (customFields) {
            customFields.style.display = provider === 'imap' ? 'block' : 'none';
        }
    }

    async confirmAddAccount() {
        const email = this.$('#new-email-address')?.value;
        const password = this.$('#new-email-password')?.value;
        const provider = this.$('#new-email-provider')?.value || 'auto';
        
        if (!email) {
            this.showWarning('Adresse email requise');
            return;
        }
        
        const accountData = { email, password, provider };
        
        if (provider === 'imap') {
            accountData.imap_server = this.$('#new-imap-server')?.value;
            accountData.imap_port = parseInt(this.$('#new-imap-port')?.value) || 993;
        }
        
        const success = await this.addAccount(accountData);
        if (success) {
            this.$('#add-account-modal')?.classList.add('hidden');
            this.$('#new-email-address').value = '';
            this.$('#new-email-password').value = '';
        }
    }

    selectAccount(id) {
        this.currentAccount = id;
        this.$$('.account-item').forEach(el => {
            el.classList.toggle('active', el.dataset.id === id);
        });
        this.loadEmails(id);
        
        // Update filter select
        const filterSelect = this.$('#filter-account');
        if (filterSelect) filterSelect.value = id;
    }

    onAccountSelect() {
        const id = this.$('#filter-account')?.value;
        if (id) {
            this.selectAccount(id);
        }
    }

    checkEmails() {
        if (this.currentAccount) {
            this.loadEmails(this.currentAccount);
        } else {
            this.showWarning('Sélectionnez d\'abord un compte');
        }
    }

    async onGenerateDisposable() {
        const provider = this.$('#disposable-provider')?.value || 'guerrilla';
        const result = await this.generateDisposable(provider);
        
        if (result?.email) {
            const resultSection = this.$('#disposable-result');
            const addressInput = this.$('#disposable-address');
            const expiryText = this.$('#disposable-expiry');
            
            if (resultSection) resultSection.style.display = 'block';
            if (addressInput) addressInput.value = result.email;
            if (expiryText && result.expires_at) {
                expiryText.textContent = `Expire: ${this.formatDate(result.expires_at)}`;
            }
        }
    }

    copyDisposable() {
        const email = this.$('#disposable-address')?.value;
        if (email) {
            navigator.clipboard.writeText(email);
            this.showSuccess('Email copié !');
        }
    }

    async startOTPWait() {
        const accountId = this.$('#otp-email-account')?.value;
        const timeout = parseInt(this.$('#email-otp-timeout')?.value) || 180;
        const sender = this.$('#otp-sender-filter')?.value;
        
        if (!accountId) {
            this.showWarning('Sélectionnez un compte');
            return;
        }
        
        const otp = await this.waitForOTP(accountId, { timeout, sender });
        if (otp) {
            this.displayOTP(otp);
        }
    }

    async manualExtract() {
        const text = this.$('#email-otp-text')?.value;
        if (!text) {
            this.showWarning('Entrez du texte à analyser');
            return;
        }
        
        const otp = await this.extractOTP(text);
        if (otp) {
            this.displayOTP(otp);
            this.showSuccess(`OTP trouvé: ${otp}`);
        } else {
            this.showWarning('Aucun OTP trouvé');
        }
    }

    copyOTP() {
        const otp = this.$('#email-otp-code')?.textContent;
        if (otp) {
            navigator.clipboard.writeText(otp);
            this.showSuccess('OTP copié !');
        }
    }

    async viewEmail(accountId, emailId) {
        const email = await this.getEmail(accountId, emailId);
        if (!email) return;
        
        this.$('#view-email-subject').textContent = email.subject || 'Sans sujet';
        this.$('#view-email-from').textContent = email.from || 'Inconnu';
        this.$('#view-email-date').textContent = this.formatDate(email.date);
        this.$('#view-email-body').innerHTML = email.html_body || `<pre style="white-space: pre-wrap;">${this.escapeHtml(email.text_body || '')}</pre>`;
        
        // Store for extraction
        this._currentEmailBody = email.text_body || email.html_body || '';
        
        this.$('#view-email-modal')?.classList.remove('hidden');
    }

    async extractFromView() {
        if (this._currentEmailBody) {
            const otp = await this.extractOTP(this._currentEmailBody);
            if (otp) {
                this.displayOTP(otp);
                this.showSuccess(`OTP trouvé: ${otp}`);
            } else {
                this.showWarning('Aucun OTP trouvé');
            }
        }
    }

    toggleAutoRefresh() {
        const enabled = this.$('#email-auto-refresh')?.checked;
        const interval = parseInt(this.$('#email-refresh-interval')?.value) || 30;
        
        if (this.userAutoRefreshInterval) {
            clearInterval(this.userAutoRefreshInterval);
            this.userAutoRefreshInterval = null;
        }
        
        if (enabled && this.currentAccount) {
            this.userAutoRefreshInterval = setInterval(() => {
                this.loadEmails(this.currentAccount);
            }, interval * 1000);
            this.showSuccess(`Auto-refresh activé (${interval}s)`);
        } else if (enabled) {
            this.showWarning('Sélectionnez d\'abord un compte');
            this.$('#email-auto-refresh').checked = false;
        }
    }

    onDestroy() {
        if (this.userAutoRefreshInterval) {
            clearInterval(this.userAutoRefreshInterval);
        }
    }
}

// Export
window.EmailSection = EmailSection;
window.emailSection = null;
