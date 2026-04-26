/**
 * Section SMS Manager
 * Gestion des numéros virtuels et extraction OTP
 * @extends SectionBase
 */

class SMSSection extends SectionBase {
    constructor(container) {
        super(container, 'sms', {
            autoRefresh: false
        });
        this.numbers = [];
        this.messages = [];
        this.providers = [];
        this.stats = {};
        this.config = {};
        this.otpWaitingFor = null;
        this.userAutoRefreshInterval = null;
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadNumbers(),
            this.loadProviders(),
            this.loadStats(),
            this.loadConfig()
        ]);
    }

    renderContent() {
        return `
            <div class="sms-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Header avec stats -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📲 SMS Manager - Numéros Virtuels & OTP</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" id="sms-refresh-all">
                                🔄 Actualiser
                            </button>
                            <button class="btn btn-sm btn-primary" id="sms-get-number">
                                + Nouveau numéro
                            </button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="sms-stats" style="display: flex; gap: 2rem; flex-wrap: wrap;">
                            <div class="stat-item">
                                <span class="stat-value" id="stat-providers">-</span>
                                <span class="stat-label">Providers</span>
                            </div>
                            <div class="stat-item">
                                <span class="stat-value" id="stat-numbers">-</span>
                                <span class="stat-label">Numéros actifs</span>
                            </div>
                            <div class="stat-item">
                                <span class="stat-value" id="stat-messages">-</span>
                                <span class="stat-label">SMS reçus</span>
                            </div>
                            <div class="stat-item">
                                <span class="stat-value" id="stat-otp">-</span>
                                <span class="stat-label">OTP extraits</span>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Grille principale -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)); gap: 1rem;">
                    
                    <!-- Numéros virtuels -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📱 Numéros Virtuels</div>
                            <span class="badge badge-info" id="numbers-count">0</span>
                        </div>
                        <div class="card-body">
                            <div id="numbers-list" style="max-height: 300px; overflow-y: auto;">
                                <p style="color: var(--text-secondary); text-align: center;">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Configuration Providers -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">⚙️ Configuration Providers</div>
                        </div>
                        <div class="card-body">
                            <div id="providers-config">
                                <div style="margin-bottom: 1rem; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem;">
                                        <strong>Twilio</strong>
                                        <span class="badge badge-secondary" id="twilio-status">Non configuré</span>
                                    </div>
                                    <div class="form-group" style="margin-bottom: 0.5rem;">
                                        <label style="font-size: 0.85rem;">Account SID</label>
                                        <input type="text" id="twilio-account-sid" class="form-control" placeholder="AC...">
                                    </div>
                                    <div class="form-group" style="margin-bottom: 0.5rem;">
                                        <label style="font-size: 0.85rem;">Auth Token</label>
                                        <input type="password" id="twilio-auth-token" class="form-control" placeholder="Token secret">
                                    </div>
                                    <button class="btn btn-sm btn-primary" id="save-twilio">💾 Sauvegarder</button>
                                </div>

                                <div style="padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem;">
                                        <strong>Mock Provider</strong>
                                        <span class="badge badge-success">Toujours actif</span>
                                    </div>
                                    <p style="font-size: 0.85rem; color: var(--text-secondary); margin: 0;">
                                        Provider de test pour le développement.
                                    </p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Messages et OTP -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)); gap: 1rem;">
                    
                    <!-- SMS Reçus -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📨 SMS Reçus</div>
                            <div class="card-actions">
                                <select id="filter-number" class="form-control" style="width: auto; font-size: 0.85rem;">
                                    <option value="">Tous les numéros</option>
                                </select>
                            </div>
                        </div>
                        <div class="card-body">
                            <div id="messages-list" style="max-height: 350px; overflow-y: auto;">
                                <p style="color: var(--text-secondary); text-align: center;">
                                    Sélectionnez un numéro pour voir les messages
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
                            <div id="otp-waiting-section" style="margin-bottom: 1rem; display: none;">
                                <div style="padding: 1rem; background: var(--bg-warning); border-radius: 8px; text-align: center;">
                                    <div class="spinner" style="margin: 0 auto 0.5rem;"></div>
                                    <p style="margin: 0; font-weight: 500;">Attente OTP...</p>
                                    <p id="otp-waiting-number" style="margin: 0.25rem 0 0; font-size: 0.85rem;"></p>
                                    <button class="btn btn-sm btn-danger" style="margin-top: 0.5rem;" id="cancel-otp-wait">Annuler</button>
                                </div>
                            </div>

                            <div id="otp-result-section" style="margin-bottom: 1rem; display: none;">
                                <div style="padding: 1rem; background: var(--bg-success); border-radius: 8px; text-align: center;">
                                    <p style="margin: 0; font-size: 0.85rem;">OTP Reçu:</p>
                                    <p id="otp-result-code" style="margin: 0.5rem 0; font-size: 2rem; font-weight: bold; letter-spacing: 0.5rem;"></p>
                                    <button class="btn btn-sm btn-secondary" id="copy-otp">📋 Copier</button>
                                </div>
                            </div>

                            <div style="margin-bottom: 1rem;">
                                <label style="font-weight: 500; margin-bottom: 0.5rem; display: block;">Attendre OTP:</label>
                                <div style="display: flex; gap: 0.5rem;">
                                    <select id="otp-wait-number" class="form-control" style="flex: 1;">
                                        <option value="">Sélectionner un numéro</option>
                                    </select>
                                    <input type="number" id="otp-timeout" class="form-control" style="width: 80px;" value="120" placeholder="Timeout">
                                    <button class="btn btn-primary" id="start-otp-wait">⏳ Attendre</button>
                                </div>
                            </div>

                            <div>
                                <label style="font-weight: 500; margin-bottom: 0.5rem; display: block;">Extraction manuelle:</label>
                                <textarea id="otp-extract-text" class="form-control" rows="3" placeholder="Collez le texte du SMS ici..."></textarea>
                                <button class="btn btn-secondary" style="margin-top: 0.5rem;" id="manual-extract">🔍 Extraire OTP</button>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Auto-refresh -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔄 Auto-refresh</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>
                                <input type="checkbox" id="auto-refresh-enabled">
                                Activer l'auto-refresh des messages
                            </label>
                        </div>
                        <div class="form-group">
                            <label>Intervalle (secondes)</label>
                            <input type="number" id="auto-refresh-interval" class="form-control" value="10" min="5" max="60">
                        </div>
                    </div>
                </div>

                <!-- Modal: Nouveau numéro -->
                <div id="get-number-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 400px;">
                        <div class="modal-header">
                            <h3>📱 Acquérir un numéro</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Pays</label>
                                <select id="new-number-country" class="form-control">
                                    <option value="US">🇺🇸 États-Unis (+1)</option>
                                    <option value="GB">🇬🇧 Royaume-Uni (+44)</option>
                                    <option value="FR">🇫🇷 France (+33)</option>
                                    <option value="DE">🇩🇪 Allemagne (+49)</option>
                                    <option value="CA">🇨🇦 Canada (+1)</option>
                                    <option value="AU">🇦🇺 Australie (+61)</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Provider</label>
                                <select id="new-number-provider" class="form-control">
                                    <option value="">Auto (premier disponible)</option>
                                    <option value="mock">Mock (test)</option>
                                    <option value="twilio">Twilio</option>
                                </select>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="confirm-get-number">Acquérir</button>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .stat-item { display: flex; flex-direction: column; align-items: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px; min-width: 100px; }
                .stat-value { font-size: 1.5rem; font-weight: bold; color: var(--primary); }
                .stat-label { font-size: 0.85rem; color: var(--text-secondary); }
                .number-item { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                .message-item { padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                .spinner { width: 24px; height: 24px; border: 3px solid var(--bg-tertiary); border-top-color: var(--primary); border-radius: 50%; animation: spin 1s linear infinite; }
                @keyframes spin { to { transform: rotate(360deg); } }
            </style>
        `;
    }

    // ========== API CALLS ==========

    async loadNumbers() {
        try {
            const data = await this.apiGet('/api/sms/numbers');
            this.numbers = Array.isArray(data) ? data : [];
            this.renderNumbersList();
        } catch (error) {
            console.error('[SMS] Erreur chargement numéros:', error);
            this.showToastError('Erreur chargement des numéros');
        }
    }

    async getNumber(country = 'US', provider = null) {
        try {
            this.showInfo('Acquisition d\'un numéro...');
            const data = await this.apiPost('/api/sms/numbers', { country, provider });
            
            if (data.error) {
                this.showToastError(`Erreur: ${data.error}`);
                return null;
            }
            
            this.showSuccess(`✅ Numéro acquis: ${data.number}`);
            await this.loadNumbers();
            return data;
        } catch (error) {
            console.error('[SMS] Erreur acquisition numéro:', error);
            this.showToastError('Erreur acquisition numéro');
            return null;
        }
    }

    async releaseNumber(numberId) {
        try {
            const data = await this.apiDelete(`/api/sms/numbers/${numberId}`);
            if (data.success) {
                this.showSuccess('Numéro libéré');
                await this.loadNumbers();
            } else {
                this.showToastError('Échec libération du numéro');
            }
        } catch (error) {
            this.showToastError('Erreur libération numéro');
        }
    }

    async loadMessages(number) {
        try {
            const data = await this.apiGet(`/api/sms/messages/${encodeURIComponent(number)}`);
            this.messages = Array.isArray(data) ? data : [];
            this.renderMessagesList();
        } catch (error) {
            console.error('[SMS] Erreur chargement messages:', error);
            this.showToastError('Erreur chargement messages');
        }
    }

    async waitForOTP(number, timeout = 120) {
        try {
            this.otpWaitingFor = number;
            this.renderOTPWaiting(true);
            this.showInfo(`Attente OTP sur ${number}...`);
            
            const data = await this.apiGet(`/api/sms/wait-otp/${encodeURIComponent(number)}?timeout=${timeout}`);
            
            this.otpWaitingFor = null;
            this.renderOTPWaiting(false);
            
            if (data.otp) {
                this.showSuccess(`✅ OTP reçu: ${data.otp}`);
                this.displayOTP(data.otp);
                return data.otp;
            } else {
                this.showWarning('⏱️ Timeout - Aucun OTP reçu');
                return null;
            }
        } catch (error) {
            this.otpWaitingFor = null;
            this.renderOTPWaiting(false);
            this.showToastError('Erreur attente OTP');
            return null;
        }
    }

    async extractOTP(text) {
        try {
            const data = await this.apiPost('/api/sms/extract-otp', { text });
            return data.otp;
        } catch (error) {
            return null;
        }
    }

    async loadProviders() {
        try {
            const data = await this.apiGet('/api/sms/providers');
            this.providers = Array.isArray(data) ? data : [];
            this.renderProvidersList();
        } catch (error) {
            console.error('[SMS] Erreur chargement providers:', error);
        }
    }

    async loadStats() {
        try {
            const data = await this.apiGet('/api/sms/stats');
            this.stats = data || {};
            this.renderStats();
        } catch (error) {
            console.error('[SMS] Erreur chargement stats:', error);
        }
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/sms/config');
            this.config = data || {};
            this.updateConfigUI();
        } catch (error) {
            console.error('[SMS] Config endpoint non disponible:', error);
        }
    }

    async saveProviderConfig(provider, config) {
        try {
            await this.apiPost('/api/sms/config/provider', { provider, ...config });
            this.showSuccess(`Configuration ${provider} sauvegardée`);
            await this.loadProviders();
        } catch (error) {
            this.showToastError(`Erreur configuration ${provider}`);
        }
    }

    // ========== RENDERING ==========

    renderNumbersList() {
        const container = this.$('#numbers-list');
        const countBadge = this.$('#numbers-count');
        const filterSelect = this.$('#filter-number');
        const otpSelect = this.$('#otp-wait-number');
        
        if (countBadge) countBadge.textContent = this.numbers.length;
        
        // Update selects
        if (filterSelect) {
            const current = filterSelect.value;
            filterSelect.innerHTML = '<option value="">Tous les numéros</option>';
            this.numbers.forEach(n => {
                filterSelect.innerHTML += `<option value="${n.number}" ${n.number === current ? 'selected' : ''}>${n.number}</option>`;
            });
        }
        
        if (otpSelect) {
            const current = otpSelect.value;
            otpSelect.innerHTML = '<option value="">Sélectionner un numéro</option>';
            this.numbers.forEach(n => {
                otpSelect.innerHTML += `<option value="${n.number}" ${n.number === current ? 'selected' : ''}>${n.number}</option>`;
            });
        }
        
        if (!container) return;
        
        if (this.numbers.length === 0) {
            container.innerHTML = `
                <p style="color: var(--text-secondary); text-align: center;">
                    Aucun numéro actif.<br>
                    <button class="btn btn-sm btn-primary" style="margin-top: 0.5rem;" id="inline-get-number">+ Acquérir</button>
                </p>
            `;
            return;
        }
        
        container.innerHTML = this.numbers.map(n => `
            <div class="number-item">
                <span style="font-size: 1.5rem;">${this.getCountryFlag(n.country)}</span>
                <div style="flex: 1; min-width: 0;">
                    <div style="font-weight: 500; font-family: monospace;">${n.number}</div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                        ${this.escapeHtml(n.provider)} • ${n.messages_received || 0} SMS
                    </div>
                </div>
                <div style="display: flex; gap: 0.25rem;">
                    <button class="btn btn-sm btn-secondary" data-action="load-messages" data-number="${n.number}">📨</button>
                    <button class="btn btn-sm btn-primary" data-action="wait-otp" data-number="${n.number}">⏳</button>
                    <button class="btn btn-sm btn-danger" data-action="release" data-id="${n.id}">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    renderMessagesList() {
        const container = this.$('#messages-list');
        if (!container) return;
        
        if (this.messages.length === 0) {
            container.innerHTML = '<p style="color: var(--text-secondary); text-align: center;">Aucun message</p>';
            return;
        }
        
        container.innerHTML = this.messages.map(m => `
            <div class="message-item">
                <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                    <span style="font-weight: 500; font-size: 0.9rem;">${this.escapeHtml(m.sender)}</span>
                    <span style="font-size: 0.8rem; color: var(--text-secondary);">${this.formatDate(m.received_at)}</span>
                </div>
                <div style="font-size: 0.9rem;">${this.escapeHtml(m.body)}</div>
                ${m.has_otp ? `<span style="display: inline-block; margin-top: 0.5rem; padding: 0.25rem 0.5rem; background: var(--bg-success); border-radius: 4px; font-weight: bold;">OTP: ${m.otp_code}</span>` : ''}
            </div>
        `).join('');
    }

    renderProvidersList() {
        const twilioStatus = this.$('#twilio-status');
        if (twilioStatus) {
            const hasTwilio = this.providers.includes('twilio');
            twilioStatus.className = hasTwilio ? 'badge badge-success' : 'badge badge-secondary';
            twilioStatus.textContent = hasTwilio ? 'Configuré' : 'Non configuré';
        }
    }

    renderStats() {
        const providersEl = this.$('#stat-providers');
        const numbersEl = this.$('#stat-numbers');
        const messagesEl = this.$('#stat-messages');
        const otpEl = this.$('#stat-otp');
        
        if (providersEl) providersEl.textContent = this.stats.providers_configured || 0;
        if (numbersEl) numbersEl.textContent = this.stats.active_numbers || 0;
        if (messagesEl) messagesEl.textContent = this.stats.total_messages || 0;
        if (otpEl) otpEl.textContent = this.stats.otp_extracted || 0;
    }

    renderOTPWaiting(isWaiting) {
        const waitingSection = this.$('#otp-waiting-section');
        const numberSpan = this.$('#otp-waiting-number');
        
        if (waitingSection) waitingSection.style.display = isWaiting ? 'block' : 'none';
        if (numberSpan && this.otpWaitingFor) numberSpan.textContent = this.otpWaitingFor;
    }

    displayOTP(otp) {
        const resultSection = this.$('#otp-result-section');
        const codeSpan = this.$('#otp-result-code');
        
        if (resultSection && codeSpan) {
            resultSection.style.display = 'block';
            codeSpan.textContent = otp;
        }
    }

    updateConfigUI() {
        if (this.config.providers?.twilio) {
            const sidInput = this.$('#twilio-account-sid');
            if (sidInput && this.config.providers.twilio.account_sid) {
                sidInput.value = '***hidden***';
            }
        }
    }

    // ========== HELPERS ==========

    getCountryFlag(country) {
        const flags = { 'US': '🇺🇸', 'GB': '🇬🇧', 'FR': '🇫🇷', 'DE': '🇩🇪', 'CA': '🇨🇦', 'AU': '🇦🇺' };
        return flags[country] || '🌍';
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        this.delegate('click', '#sms-refresh-all', () => this.loadData());
        this.delegate('click', '#sms-get-number, #inline-get-number', () => this.openGetNumber());
        
        this.delegate('click', '.modal-close, .modal-backdrop', () => this.closeGetNumber());
        this.delegate('click', '#confirm-get-number', () => this.confirmGetNumber());
        
        this.delegate('change', '#filter-number', () => this.filterMessages());
        
        this.delegate('click', '#save-twilio', () => this.saveTwilioConfig());
        
        this.delegate('click', '#start-otp-wait', () => this.startOTPWait());
        this.delegate('click', '#cancel-otp-wait', () => this.cancelOTPWait());
        this.delegate('click', '#manual-extract', () => this.manualExtractOTP());
        this.delegate('click', '#copy-otp', () => this.copyOTP());
        
        this.delegate('change', '#auto-refresh-enabled', () => this.toggleAutoRefresh());
        
        // Number actions
        this.delegate('click', '[data-action]', (e, target) => {
            const action = target.dataset.action;
            const number = target.dataset.number;
            const id = target.dataset.id;
            
            switch (action) {
                case 'load-messages':
                    this.loadMessages(number);
                    break;
                case 'wait-otp':
                    this.quickWaitOTP(number);
                    break;
                case 'release':
                    if (confirm('Voulez-vous vraiment libérer ce numéro ?')) {
                        this.releaseNumber(id);
                    }
                    break;
            }
        });
    }

    openGetNumber() {
        this.$('#get-number-modal')?.classList.remove('hidden');
    }

    closeGetNumber() {
        this.$('#get-number-modal')?.classList.add('hidden');
    }

    async confirmGetNumber() {
        const country = this.$('#new-number-country')?.value || 'US';
        const provider = this.$('#new-number-provider')?.value || null;
        this.closeGetNumber();
        await this.getNumber(country, provider);
    }

    async quickWaitOTP(number) {
        const timeout = parseInt(this.$('#otp-timeout')?.value) || 120;
        await this.waitForOTP(number, timeout);
    }

    async startOTPWait() {
        const number = this.$('#otp-wait-number')?.value;
        const timeout = parseInt(this.$('#otp-timeout')?.value) || 120;
        
        if (!number) {
            this.showWarning('Veuillez sélectionner un numéro');
            return;
        }
        
        await this.waitForOTP(number, timeout);
    }

    cancelOTPWait() {
        this.otpWaitingFor = null;
        this.renderOTPWaiting(false);
        this.showInfo('Attente annulée');
    }

    async manualExtractOTP() {
        const text = this.$('#otp-extract-text')?.value;
        if (!text) {
            this.showWarning('Veuillez entrer du texte');
            return;
        }
        
        const otp = await this.extractOTP(text);
        if (otp) {
            this.displayOTP(otp);
            this.showSuccess(`OTP extrait: ${otp}`);
        } else {
            this.showWarning('Aucun OTP trouvé');
        }
    }

    copyOTP() {
        const otp = this.$('#otp-result-code')?.textContent;
        if (otp) {
            navigator.clipboard.writeText(otp);
            this.showSuccess('OTP copié !');
        }
    }

    async filterMessages() {
        const number = this.$('#filter-number')?.value;
        if (number) {
            await this.loadMessages(number);
        } else {
            this.messages = [];
            this.renderMessagesList();
        }
    }

    async saveTwilioConfig() {
        const accountSid = this.$('#twilio-account-sid')?.value;
        const authToken = this.$('#twilio-auth-token')?.value;
        
        if (!accountSid || accountSid === '***hidden***') {
            this.showWarning('Veuillez entrer le Account SID');
            return;
        }
        
        await this.saveProviderConfig('twilio', { account_sid: accountSid, auth_token: authToken });
    }

    toggleAutoRefresh() {
        const enabled = this.$('#auto-refresh-enabled')?.checked;
        const interval = parseInt(this.$('#auto-refresh-interval')?.value) || 10;
        
        if (this.userAutoRefreshInterval) {
            clearInterval(this.userAutoRefreshInterval);
            this.userAutoRefreshInterval = null;
        }
        
        if (enabled) {
            this.userAutoRefreshInterval = setInterval(() => {
                const selectedNumber = this.$('#filter-number')?.value;
                if (selectedNumber) this.loadMessages(selectedNumber);
                this.loadStats();
            }, interval * 1000);
            this.showSuccess(`Auto-refresh activé (${interval}s)`);
        } else {
            this.showInfo('Auto-refresh désactivé');
        }
    }

    onDestroy() {
        if (this.userAutoRefreshInterval) {
            clearInterval(this.userAutoRefreshInterval);
        }
    }
}

// Export
window.SMSSection = SMSSection;
window.smsSection = null;
