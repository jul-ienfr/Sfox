/**
 * Section Bots & Notifications Avancées
 * Phase 8: Telegram, Discord, Email, SMS, Webhooks
 * Version 2.0 - Avec vrais appels backend
 * 
 * Hérite de SectionBase pour les fonctionnalités communes
 */

class NotificationsSection extends SectionBase {
    constructor(container) {
        super(container, 'notifications', {
            autoRefresh: false
        });
        this.config = {};
        this.history = [];
        this.alerts = [];
        this.rules = [];
        this.templates = {};
        this.groupingConfig = {};
        window.notificationsSection = this;
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    // ========== API CALLS ==========

    async loadData() {
        await Promise.all([
            this.loadConfig(),
            this.loadHistory(),
            this.loadRules(),
            this.loadGroupingConfig()
        ]);
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/notifications/config');
            if (data.success) {
                this.config = data.config || {};
                this.updateUIFromConfig();
            }
        } catch (error) {
            console.error('[Notifications] Erreur chargement config:', error);
        }
    }

    async saveChannelConfig(channel, channelConfig) {
        try {
            // Merge avec la config existante
            const newConfig = { ...this.config, ...channelConfig };
            
            const data = await this.apiPost('/api/notifications/config', newConfig);
            
            if (data.success) {
                this.config = data.config || newConfig;
                this.showSuccess(`Configuration ${channel} sauvegardée`);
                this.updateChannelStatus(channel, true);
            } else {
                this.showToastError(`Erreur: ${data.error}`);
            }
        } catch (error) {
            console.error(`[Notifications] Erreur sauvegarde ${channel}:`, error);
            this.showToastError(`Erreur sauvegarde ${channel}`);
        }
    }

    async testNotification(channel, testConfig = {}) {
        try {
            this.showInfo(`Test ${channel} en cours...`);
            
            const data = await this.apiPost('/api/notifications/test', { channel, ...testConfig });
            
            if (data.success) {
                this.showSuccess(`✅ Test ${channel} réussi !`);
                return true;
            } else {
                this.showToastError(`❌ Échec test ${channel}: ${data.error || 'Erreur inconnue'}`);
                return false;
            }
        } catch (error) {
            console.error(`[Notifications] Erreur test ${channel}:`, error);
            this.showToastError(`Erreur test ${channel}`);
            return false;
        }
    }

    async loadHistory() {
        try {
            const data = await this.apiGet('/api/notifications/history');
            if (data.success) {
                this.history = data.history || [];
                this.renderHistory();
            }
        } catch (error) {
            console.error('[Notifications] Erreur chargement historique:', error);
        }
    }
    
    renderHistory() {
        const historyContainer = this.$('#notifications-history');
        if (!historyContainer) return;
        
        if (this.history.length === 0) {
            historyContainer.innerHTML = '<p style="color: var(--text-secondary); text-align: center;">Aucune notification envoyée</p>';
            return;
        }
        
        historyContainer.innerHTML = this.history.slice(0, 20).map(notif => `
            <div style="display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; margin-bottom: 0.5rem;">
                <span style="font-size: 1.2rem;">${notif.success ? '✅' : '❌'}</span>
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(notif.title || 'Notification')}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${this.escapeHtml(notif.channel || 'unknown')} • ${this.timeAgo(notif.timestamp)}
                    </div>
                </div>
            </div>
        `).join('');
    }

    async clearHistory() {
        try {
            const data = await this.apiPost('/api/notifications/history/clear', {});
            if (data.success) {
                this.history = [];
                this.renderHistory();
                this.showSuccess('Historique effacé');
            }
        } catch (error) {
            console.error('[Notifications] Erreur effacement historique:', error);
        }
    }

    updateUIFromConfig() {
        // Telegram
        if (this.config.telegram_bot_token) {
            const tokenInput = this.$('#telegram-token');
            if (tokenInput) tokenInput.value = '***hidden***';
            this.updateChannelStatus('telegram', true);
        }
        if (this.config.telegram_chat_id) {
            const chatInput = this.$('#telegram-chat-id');
            if (chatInput) chatInput.value = this.config.telegram_chat_id;
        }

        // Discord
        if (this.config.discord_webhook) {
            const webhookInput = this.$('#discord-webhook');
            if (webhookInput) webhookInput.value = '***hidden***';
            this.updateChannelStatus('discord', true);
        }

        // Slack
        if (this.config.slack_webhook) {
            const slackInput = this.$('#slack-webhook');
            if (slackInput) slackInput.value = '***hidden***';
            this.updateChannelStatus('slack', true);
        }

        // Email
        if (this.config.email_smtp_host) {
            this.$('#smtp-host')?.setAttribute('value', this.config.email_smtp_host);
            this.$('#smtp-port')?.setAttribute('value', this.config.email_smtp_port || 587);
            this.$('#smtp-user')?.setAttribute('value', this.config.email_smtp_user || '');
            this.updateChannelStatus('email', true);
        }

        // Webhook custom
        if (this.config.webhook_url) {
            this.$('#custom-webhook-url')?.setAttribute('value', this.config.webhook_url);
            this.updateChannelStatus('webhook', true);
        }

        // Quiet hours
        if (this.config.quiet_hours_enabled !== undefined) {
            const quietCheckbox = this.$('#quiet-hours-enabled');
            if (quietCheckbox) quietCheckbox.checked = this.config.quiet_hours_enabled;
        }
    }

    updateChannelStatus(channel, connected) {
        const statusEl = this.$(`#${channel}-status`);
        if (statusEl) {
            if (connected) {
                statusEl.className = 'badge badge-success';
                statusEl.textContent = 'Connecté';
            } else {
                statusEl.className = 'badge badge-secondary';
                statusEl.textContent = 'Non configuré';
            }
        }
    }

    async render() {
        if (!this.container) return;

        this.container.innerHTML = `
            <div class="notifications-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Header -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🔔 Bots & Notifications</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 1rem; flex-wrap: wrap;">
                            <button class="btn btn-primary" onclick="window.notificationsSection.addChannel()">
                                + Ajouter canal
                            </button>
                            <button class="btn btn-secondary" onclick="window.notificationsSection.testAllChannels()">
                                🧪 Tester tous
                            </button>
                            <button class="btn btn-secondary" onclick="window.notificationsSection.openTemplates()">
                                📝 Templates
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Channels Grid -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem;">
                    
                    <!-- Telegram -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📱 Telegram</div>
                            <span class="badge badge-success" id="telegram-status">Connecté</span>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>Bot Token</label>
                                <input type="password" id="telegram-token" class="form-control" placeholder="123456:ABC-DEF..." value="***hidden***">
                            </div>
                            <div class="form-group">
                                <label>Chat ID</label>
                                <input type="text" id="telegram-chat-id" class="form-control" placeholder="-1001234567890" value="-100123456">
                            </div>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" onclick="window.notificationsSection.testTelegram()">🧪 Test</button>
                                <button class="btn btn-primary" onclick="window.notificationsSection.saveTelegram()">💾 Sauver</button>
                            </div>
                            <div style="margin-top: 1rem; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; font-size: 0.85rem;">
                                <strong>Commandes bot:</strong><br>
                                /status - Voir le statut<br>
                                /queue - Voir la queue<br>
                                /checkout [url] - Lancer checkout
                            </div>
                        </div>
                    </div>

                    <!-- Discord -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">💬 Discord</div>
                            <span class="badge badge-warning" id="discord-status">Webhook only</span>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>Webhook URL</label>
                                <input type="url" id="discord-webhook" class="form-control" placeholder="https://discord.com/api/webhooks/...">
                            </div>
                            <div class="form-group">
                                <label>Bot Token (optionnel)</label>
                                <input type="password" id="discord-bot-token" class="form-control" placeholder="Pour commandes slash">
                            </div>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" onclick="window.notificationsSection.testDiscord()">🧪 Test</button>
                                <button class="btn btn-primary" onclick="window.notificationsSection.saveDiscord()">💾 Sauver</button>
                            </div>
                        </div>
                    </div>

                    <!-- Slack -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">💼 Slack</div>
                            <span class="badge badge-secondary" id="slack-status">Non configuré</span>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>Webhook URL</label>
                                <input type="url" id="slack-webhook" class="form-control" placeholder="https://hooks.slack.com/services/...">
                            </div>
                            <div class="form-group">
                                <label>Channel</label>
                                <input type="text" id="slack-channel" class="form-control" placeholder="#checkout-alerts">
                            </div>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" onclick="window.notificationsSection.testSlack()">🧪 Test</button>
                                <button class="btn btn-primary" onclick="window.notificationsSection.saveSlack()">💾 Sauver</button>
                            </div>
                        </div>
                    </div>

                    <!-- Email -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📧 Email (SMTP)</div>
                            <span class="badge badge-secondary" id="email-status">Non configuré</span>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>SMTP Host</label>
                                <input type="text" id="smtp-host" class="form-control" placeholder="smtp.gmail.com">
                            </div>
                            <div style="display: grid; grid-template-columns: 2fr 1fr; gap: 0.5rem;">
                                <div class="form-group">
                                    <label>Username</label>
                                    <input type="text" id="smtp-user" class="form-control" placeholder="email@gmail.com">
                                </div>
                                <div class="form-group">
                                    <label>Port</label>
                                    <input type="number" id="smtp-port" class="form-control" value="587">
                                </div>
                            </div>
                            <div class="form-group">
                                <label>Password</label>
                                <input type="password" id="smtp-pass" class="form-control" placeholder="App password">
                            </div>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" onclick="window.notificationsSection.testEmail()">🧪 Test</button>
                                <button class="btn btn-primary" onclick="window.notificationsSection.saveEmail()">💾 Sauver</button>
                            </div>
                        </div>
                    </div>

                    <!-- SMS (Twilio) -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📲 SMS (Twilio)</div>
                            <span class="badge badge-secondary" id="sms-status">Non configuré</span>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>Account SID</label>
                                <input type="text" id="twilio-sid" class="form-control" placeholder="AC...">
                            </div>
                            <div class="form-group">
                                <label>Auth Token</label>
                                <input type="password" id="twilio-token" class="form-control" placeholder="Token secret">
                            </div>
                            <div class="form-group">
                                <label>From Number</label>
                                <input type="tel" id="twilio-from" class="form-control" placeholder="+1234567890">
                            </div>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" onclick="window.notificationsSection.testSMS()">🧪 Test</button>
                                <button class="btn btn-primary" onclick="window.notificationsSection.saveSMS()">💾 Sauver</button>
                            </div>
                        </div>
                    </div>

                    <!-- Custom Webhook -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🔗 Webhook Custom</div>
                            <span class="badge badge-secondary" id="webhook-status">Non configuré</span>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>URL</label>
                                <input type="url" id="custom-webhook-url" class="form-control" placeholder="https://your-api.com/webhook">
                            </div>
                            <div class="form-group">
                                <label>Headers (JSON)</label>
                                <textarea id="custom-webhook-headers" class="form-control" rows="2" placeholder='{"Authorization": "Bearer ..."}'></textarea>
                            </div>
                            <div style="display: flex; gap: 0.5rem;">
                                <button class="btn btn-secondary" onclick="window.notificationsSection.testWebhook()">🧪 Test</button>
                                <button class="btn btn-primary" onclick="window.notificationsSection.saveWebhook()">💾 Sauver</button>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Alert Rules -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">⚡ Règles d'alertes</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-primary" onclick="window.notificationsSection.addAlertRule()">+ Nouvelle règle</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="alert-rules-list" style="display: grid; gap: 0.75rem;">
                            ${this.renderAlertRules()}
                        </div>
                    </div>
                </div>

                <!-- Alert Grouping -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📦 Groupage des alertes</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>
                                <input type="checkbox" id="group-similar" checked> Grouper les alertes similaires
                            </label>
                        </div>
                        <div class="form-group">
                            <label>Délai de groupage</label>
                            <select id="group-delay" class="form-control">
                                <option value="60">1 minute</option>
                                <option value="300" selected>5 minutes</option>
                                <option value="900">15 minutes</option>
                                <option value="3600">1 heure</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Max alertes par groupe</label>
                            <input type="number" id="group-max" class="form-control" value="10" min="1" max="100">
                        </div>
                        <button class="btn btn-primary" style="width: 100%;" onclick="window.notificationsSection.saveGroupingConfig()">
                            💾 Sauvegarder groupage
                        </button>
                    </div>
                </div>

                <!-- Multi-Channel Routing -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔀 Routage multi-canal</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; gap: 0.5rem;">
                            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <span style="flex: 1;">Checkout réussi</span>
                                <label><input type="checkbox" name="success-telegram" checked> 📱</label>
                                <label><input type="checkbox" name="success-discord" checked> 💬</label>
                                <label><input type="checkbox" name="success-email"> 📧</label>
                                <label><input type="checkbox" name="success-sms"> 📲</label>
                            </div>
                            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <span style="flex: 1;">Checkout échoué</span>
                                <label><input type="checkbox" name="failure-telegram" checked> 📱</label>
                                <label><input type="checkbox" name="failure-discord" checked> 💬</label>
                                <label><input type="checkbox" name="failure-email"> 📧</label>
                                <label><input type="checkbox" name="failure-sms"> 📲</label>
                            </div>
                            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <span style="flex: 1;">Erreur critique</span>
                                <label><input type="checkbox" name="critical-telegram" checked> 📱</label>
                                <label><input type="checkbox" name="critical-discord" checked> 💬</label>
                                <label><input type="checkbox" name="critical-email" checked> 📧</label>
                                <label><input type="checkbox" name="critical-sms" checked> 📲</label>
                            </div>
                            <div style="display: flex; align-items: center; gap: 1rem; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <span style="flex: 1;">Rapport quotidien</span>
                                <label><input type="checkbox" name="daily-telegram"> 📱</label>
                                <label><input type="checkbox" name="daily-discord"> 💬</label>
                                <label><input type="checkbox" name="daily-email" checked> 📧</label>
                                <label><input type="checkbox" name="daily-sms"> 📲</label>
                            </div>
                        </div>
                        <button class="btn btn-primary" style="width: 100%; margin-top: 1rem;" onclick="window.notificationsSection.saveRouting()">
                            💾 Sauvegarder le routage
                        </button>
                    </div>
                </div>

                <!-- Historique des notifications -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📜 Historique des envois</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.notificationsSection.loadHistory()">🔄 Actualiser</button>
                            <button class="btn btn-sm btn-danger" onclick="window.notificationsSection.clearHistory()">🗑️ Effacer</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="notifications-history" style="max-height: 300px; overflow-y: auto;">
                            <p style="color: var(--text-secondary); text-align: center;">Chargement...</p>
                        </div>
                    </div>
                </div>

                <!-- Templates Modal -->
                <div id="templates-modal" class="modal hidden">
                    <div class="modal-backdrop" onclick="window.notificationsSection.closeTemplates()"></div>
                    <div class="modal-content" style="max-width: 700px;">
                        <div class="modal-header">
                            <h3>📝 Templates de messages</h3>
                            <button class="modal-close" onclick="window.notificationsSection.closeTemplates()">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Template: Succès</label>
                                <textarea id="template-success" class="form-control" rows="3">✅ Checkout réussi!
Site: {{site}}
Produit: {{product}}
Prix: {{price}}</textarea>
                            </div>
                            <div class="form-group">
                                <label>Template: Échec</label>
                                <textarea id="template-failure" class="form-control" rows="3">❌ Checkout échoué
Site: {{site}}
Erreur: {{error}}
Tentatives: {{attempts}}</textarea>
                            </div>
                            <div class="form-group">
                                <label>Template: Rapport</label>
                                <textarea id="template-report" class="form-control" rows="4">📊 Rapport du {{date}}
Total: {{total}} checkouts
Succès: {{success}} ({{rate}}%)
Coût: {{cost}}€</textarea>
                            </div>
                            <div style="font-size: 0.85rem; color: var(--text-secondary);">
                                Variables disponibles: {{site}}, {{product}}, {{price}}, {{error}}, {{date}}, {{total}}, {{success}}, {{rate}}, {{cost}}
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-primary" onclick="window.notificationsSection.saveTemplates()">💾 Sauvegarder</button>
                        </div>
                    </div>
                </div>

                <!-- Add Rule Modal -->
                <div id="add-rule-modal" class="modal hidden">
                    <div class="modal-backdrop" onclick="window.notificationsSection.closeAddRule()"></div>
                    <div class="modal-content" style="max-width: 500px;">
                        <div class="modal-header">
                            <h3>➕ Nouvelle règle d'alerte</h3>
                            <button class="modal-close" onclick="window.notificationsSection.closeAddRule()">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Condition</label>
                                <select id="rule-condition" class="form-control">
                                    <option value="failure_count">Échecs consécutifs ≥</option>
                                    <option value="success_rate">Taux de succès <</option>
                                    <option value="cost_daily">Coût journalier ></option>
                                    <option value="site_failure">Échec sur site spécifique</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Valeur</label>
                                <input type="text" id="rule-value" class="form-control" placeholder="3">
                            </div>
                            <div class="form-group">
                                <label>Canaux</label>
                                <div style="display: flex; gap: 1rem;">
                                    <label><input type="checkbox" name="new-rule-telegram" checked> Telegram</label>
                                    <label><input type="checkbox" name="new-rule-discord" checked> Discord</label>
                                    <label><input type="checkbox" name="new-rule-email"> Email</label>
                                    <label><input type="checkbox" name="new-rule-sms"> SMS</label>
                                </div>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary" onclick="window.notificationsSection.closeAddRule()">Annuler</button>
                            <button class="btn btn-primary" onclick="window.notificationsSection.saveNewRule()">Ajouter</button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Charger la config au démarrage
        this.loadData();
    }

    async loadRules() {
        try {
            const data = await this.apiGet('/api/notifications/rules');
            if (data.success && data.rules) {
                this.rules = data.rules;
                this.updateRulesDisplay();
                return true;
            }
        } catch (error) {
            console.warn('[Notifications] Erreur chargement règles:', error);
            // Valeurs par défaut
            this.rules = [
                { id: 1, condition: 'failure_count', value: 3, channels: ['telegram', 'discord'], active: true },
                { id: 2, condition: 'success_rate', value: 50, channels: ['telegram', 'email'], active: true },
                { id: 3, condition: 'cost_daily', value: 10, channels: ['email'], active: false },
                { id: 4, condition: 'site_failure', value: 'nike.com', channels: ['telegram', 'discord', 'sms'], active: true }
            ];
        }
        return false;
    }
    
    updateRulesDisplay() {
        const container = this.$('#alert-rules-list');
        if (container) {
            container.innerHTML = this.renderAlertRules();
        }
    }

    renderAlertRules() {
        // Si pas de règles chargées, utiliser les valeurs par défaut
        if (!this.rules || this.rules.length === 0) {
            this.rules = [
                { id: 1, condition: 'failure_count', value: 3, channels: ['telegram', 'discord'], active: true },
                { id: 2, condition: 'success_rate', value: 50, channels: ['telegram', 'email'], active: true },
                { id: 3, condition: 'cost_daily', value: 10, channels: ['email'], active: false },
                { id: 4, condition: 'site_failure', value: 'nike.com', channels: ['telegram', 'discord', 'sms'], active: true }
            ];
        }
        
        const conditionLabels = {
            'failure_count': (v) => `Échecs consécutifs ≥ ${v}`,
            'success_rate': (v) => `Taux de succès < ${v}%`,
            'cost_daily': (v) => `Coût journalier > ${v}€`,
            'site_failure': (v) => `Échec sur ${v}`
        };

        return this.rules.map(rule => {
            const label = conditionLabels[rule.condition] 
                ? conditionLabels[rule.condition](rule.value) 
                : rule.condition;
            return `
                <div style="display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px;" data-rule-id="${rule.id}">
                    <input type="checkbox" ${rule.active ? 'checked' : ''} onchange="window.notificationsSection.toggleRule(${rule.id})">
                    <span style="flex: 1;">${this.escapeHtml(label)}</span>
                    <span style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${rule.channels.map(c => c === 'telegram' ? '📱' : c === 'discord' ? '💬' : c === 'email' ? '📧' : '📲').join(' ')}
                    </span>
                    <button class="btn btn-sm btn-danger" onclick="window.notificationsSection.deleteRule(${rule.id})">🗑️</button>
                </div>
            `;
        }).join('');
    }

    // ========== TELEGRAM ==========
    async testTelegram() {
        const token = this.$('#telegram-token')?.value;
        const chatId = this.$('#telegram-chat-id')?.value;
        
        if (!token || token === '***hidden***') {
            // Utiliser le token déjà configuré
            await this.testNotification('telegram', { 
                token: this.config.telegram_bot_token,
                chat_id: chatId || this.config.telegram_chat_id
            });
        } else {
            await this.testNotification('telegram', { token, chat_id: chatId });
        }
    }

    async saveTelegram() {
        const tokenInput = this.$('#telegram-token');
        const chatIdInput = this.$('#telegram-chat-id');
        
        const config = {};
        if (tokenInput?.value && tokenInput.value !== '***hidden***') {
            config.telegram_bot_token = tokenInput.value;
        }
        if (chatIdInput?.value) {
            config.telegram_chat_id = chatIdInput.value;
        }
        
        if (Object.keys(config).length > 0) {
            await this.saveChannelConfig('telegram', config);
        } else {
            this.showWarning('Aucune modification détectée');
        }
    }

    // ========== DISCORD ==========
    async testDiscord() {
        const webhook = this.$('#discord-webhook')?.value;
        
        if (!webhook || webhook === '***hidden***') {
            await this.testNotification('discord', { webhook: this.config.discord_webhook });
        } else {
            await this.testNotification('discord', { webhook });
        }
    }

    async saveDiscord() {
        const webhookInput = this.$('#discord-webhook');
        const botTokenInput = this.$('#discord-bot-token');
        
        const config = {};
        if (webhookInput?.value && webhookInput.value !== '***hidden***') {
            config.discord_webhook = webhookInput.value;
        }
        if (botTokenInput?.value) {
            config.discord_bot_token = botTokenInput.value;
        }
        
        if (Object.keys(config).length > 0) {
            await this.saveChannelConfig('discord', config);
        } else {
            this.showWarning('Aucune modification détectée');
        }
    }

    // ========== SLACK ==========
    async testSlack() {
        const webhook = this.$('#slack-webhook')?.value;
        
        if (!webhook || webhook === '***hidden***') {
            await this.testNotification('slack', { webhook: this.config.slack_webhook });
        } else {
            await this.testNotification('slack', { webhook });
        }
    }

    async saveSlack() {
        const webhookInput = this.$('#slack-webhook');
        const channelInput = this.$('#slack-channel');
        
        const config = {};
        if (webhookInput?.value && webhookInput.value !== '***hidden***') {
            config.slack_webhook = webhookInput.value;
        }
        if (channelInput?.value) {
            config.slack_channel = channelInput.value;
        }
        
        if (Object.keys(config).length > 0) {
            await this.saveChannelConfig('slack', config);
        } else {
            this.showWarning('Aucune modification détectée');
        }
    }

    // ========== EMAIL ==========
    async testEmail() {
        const smtpHost = this.$('#smtp-host')?.value || this.config.email_smtp_host;
        const smtpPort = this.$('#smtp-port')?.value || this.config.email_smtp_port;
        const smtpUser = this.$('#smtp-user')?.value || this.config.email_smtp_user;
        const smtpPass = this.$('#smtp-pass')?.value;
        
        await this.testNotification('email', {
            smtp_host: smtpHost,
            smtp_port: parseInt(smtpPort) || 587,
            smtp_user: smtpUser,
            smtp_password: smtpPass || this.config.email_smtp_password
        });
    }

    async saveEmail() {
        const config = {
            email_smtp_host: this.$('#smtp-host')?.value || '',
            email_smtp_port: parseInt(this.$('#smtp-port')?.value) || 587,
            email_smtp_user: this.$('#smtp-user')?.value || ''
        };
        
        const passInput = this.$('#smtp-pass');
        if (passInput?.value) {
            config.email_smtp_password = passInput.value;
        }
        
        if (config.email_smtp_host) {
            await this.saveChannelConfig('email', config);
        } else {
            this.showWarning('Veuillez renseigner le serveur SMTP');
        }
    }

    // ========== SMS ==========
    async testSMS() {
        const sid = this.$('#twilio-sid')?.value || this.config.twilio_sid;
        const token = this.$('#twilio-token')?.value || this.config.twilio_token;
        const from = this.$('#twilio-from')?.value || this.config.twilio_from;
        
        await this.testNotification('sms', {
            twilio_sid: sid,
            twilio_token: token,
            twilio_from: from
        });
    }

    async saveSMS() {
        const config = {
            twilio_sid: this.$('#twilio-sid')?.value || '',
            twilio_from: this.$('#twilio-from')?.value || ''
        };
        
        const tokenInput = this.$('#twilio-token');
        if (tokenInput?.value) {
            config.twilio_token = tokenInput.value;
        }
        
        if (config.twilio_sid) {
            await this.saveChannelConfig('sms', config);
        } else {
            this.showWarning('Veuillez renseigner le SID Twilio');
        }
    }

    // ========== WEBHOOK CUSTOM ==========
    async testWebhook() {
        const url = this.$('#custom-webhook-url')?.value || this.config.webhook_url;
        let headers = {};
        
        try {
            const headersText = this.$('#custom-webhook-headers')?.value;
            if (headersText) {
                headers = JSON.parse(headersText);
            }
        } catch (e) {
            this.showToastError('Headers JSON invalides');
            return;
        }
        
        await this.testNotification('webhook', { url, headers });
    }

    async saveWebhook() {
        const url = this.$('#custom-webhook-url')?.value;
        let headers = {};
        
        try {
            const headersText = this.$('#custom-webhook-headers')?.value;
            if (headersText) {
                headers = JSON.parse(headersText);
            }
        } catch (e) {
            this.showToastError('Headers JSON invalides');
            return;
        }
        
        if (url) {
            await this.saveChannelConfig('webhook', {
                webhook_url: url,
                webhook_headers: headers
            });
        } else {
            this.showWarning('Veuillez renseigner l\'URL du webhook');
        }
    }

    // ========== ROUTING ==========
    async saveRouting() {
        const routing = {
            success: {
                telegram: this.$('[name="success-telegram"]')?.checked || false,
                discord: this.$('[name="success-discord"]')?.checked || false,
                email: this.$('[name="success-email"]')?.checked || false,
                sms: this.$('[name="success-sms"]')?.checked || false
            },
            failure: {
                telegram: this.$('[name="failure-telegram"]')?.checked || false,
                discord: this.$('[name="failure-discord"]')?.checked || false,
                email: this.$('[name="failure-email"]')?.checked || false,
                sms: this.$('[name="failure-sms"]')?.checked || false
            },
            critical: {
                telegram: this.$('[name="critical-telegram"]')?.checked || false,
                discord: this.$('[name="critical-discord"]')?.checked || false,
                email: this.$('[name="critical-email"]')?.checked || false,
                sms: this.$('[name="critical-sms"]')?.checked || false
            },
            daily: {
                telegram: this.$('[name="daily-telegram"]')?.checked || false,
                discord: this.$('[name="daily-discord"]')?.checked || false,
                email: this.$('[name="daily-email"]')?.checked || false,
                sms: this.$('[name="daily-sms"]')?.checked || false
            }
        };

        await this.saveChannelConfig('routing', { notification_routing: routing });
    }

    // ========== TEST ALL ==========
    async testAllChannels() {
        this.showInfo('Test de tous les canaux en cours...');
        
        const results = [];
        
        if (this.config.telegram_bot_token && this.config.telegram_chat_id) {
            const r = await this.testNotification('telegram', {
                token: this.config.telegram_bot_token,
                chat_id: this.config.telegram_chat_id
            });
            results.push({ channel: 'Telegram', success: r });
        }
        
        if (this.config.discord_webhook) {
            const r = await this.testNotification('discord', {
                webhook: this.config.discord_webhook
            });
            results.push({ channel: 'Discord', success: r });
        }
        
        if (this.config.email_smtp_host) {
            const r = await this.testNotification('email', {});
            results.push({ channel: 'Email', success: r });
        }
        
        if (this.config.webhook_url) {
            const r = await this.testNotification('webhook', {
                url: this.config.webhook_url
            });
            results.push({ channel: 'Webhook', success: r });
        }
        
        const successCount = results.filter(r => r.success).length;
        if (successCount === results.length) {
            this.showSuccess(`Tests terminés: ${successCount}/${results.length} réussis`);
        } else {
            this.showWarning(`Tests terminés: ${successCount}/${results.length} réussis`);
        }
    }

    addChannel() {
        const type = prompt('Type de canal (telegram, discord, slack, email, sms, webhook):');
        if (type) {
            this.showSuccess(`Canal ${type} ajouté - Configurez-le ci-dessous`);
        }
    }

    openTemplates() {
        this.$('#templates-modal')?.classList.remove('hidden');
    }

    closeTemplates() {
        this.$('#templates-modal')?.classList.add('hidden');
    }

    async saveTemplates() {
        const templates = {
            success: this.$('#template-success')?.value || '',
            failure: this.$('#template-failure')?.value || '',
            report: this.$('#template-report')?.value || ''
        };
        
        await this.saveChannelConfig('templates', { message_templates: templates });
        this.closeTemplates();
    }

    addAlertRule() {
        this.$('#add-rule-modal')?.classList.remove('hidden');
    }

    closeAddRule() {
        this.$('#add-rule-modal')?.classList.add('hidden');
    }

    // ========== GROUPING CONFIG ==========
    
    async loadGroupingConfig() {
        try {
            const data = await this.apiGet('/api/notifications/grouping');
            if (data.success && data.config) {
                this.groupingConfig = data.config;
                // Mettre à jour l'UI
                const groupSimilar = this.$('#group-similar');
                if (groupSimilar) groupSimilar.checked = this.groupingConfig.group_similar !== false;
                
                const groupDelay = this.$('#group-delay');
                if (groupDelay) groupDelay.value = this.groupingConfig.delay || 300;
                
                const groupMax = this.$('#group-max');
                if (groupMax) groupMax.value = this.groupingConfig.max_per_group || 10;
                return true;
            }
        } catch (error) {
            console.warn('[Notifications] Erreur chargement config groupage:', error);
        }
        return false;
    }
    
    async saveGroupingConfig() {
        const config = {
            group_similar: this.$('#group-similar')?.checked ?? true,
            delay: parseInt(this.$('#group-delay')?.value) || 300,
            max_per_group: parseInt(this.$('#group-max')?.value) || 10
        };
        
        try {
            const data = await this.apiPost('/api/notifications/grouping', { config });
            
            if (data.success) {
                this.groupingConfig = config;
                this.showSuccess('Configuration groupage sauvegardée');
                return true;
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Notifications] Erreur sauvegarde groupage:', error);
            this.showToastError('Erreur sauvegarde groupage');
            return false;
        }
    }

    async saveNewRule() {
        const condition = this.$('#rule-condition')?.value;
        const value = this.$('#rule-value')?.value;
        
        const channels = [];
        if (this.$('[name="new-rule-telegram"]')?.checked) channels.push('telegram');
        if (this.$('[name="new-rule-discord"]')?.checked) channels.push('discord');
        if (this.$('[name="new-rule-email"]')?.checked) channels.push('email');
        if (this.$('[name="new-rule-sms"]')?.checked) channels.push('sms');
        
        const newRule = {
            condition,
            value: condition === 'site_failure' ? value : parseFloat(value) || 0,
            channels,
            active: true
        };
        
        try {
            const data = await this.apiPost('/api/notifications/rules', newRule);
            
            if (data.success) {
                // Ajouter la règle avec l'ID retourné
                newRule.id = data.id || (this.rules.length > 0 ? Math.max(...this.rules.map(r => r.id)) + 1 : 1);
                this.rules.push(newRule);
                this.updateRulesDisplay();
                this.closeAddRule();
                this.showSuccess('Règle ajoutée');
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Notifications] Erreur ajout règle, fallback local:', error);
            // Fallback local
            newRule.id = this.rules.length > 0 ? Math.max(...this.rules.map(r => r.id)) + 1 : 1;
            this.rules.push(newRule);
            this.updateRulesDisplay();
            this.closeAddRule();
            this.showSuccess('Règle ajoutée (local)');
        }
    }

    async toggleRule(id) {
        const rule = this.rules.find(r => r.id === id);
        if (!rule) return;
        
        const newState = !rule.active;
        
        try {
            const data = await this.apiPut(`/api/notifications/rules/${id}`, { active: newState });
            
            if (data.success) {
                rule.active = newState;
                this.showSuccess(`Règle ${newState ? 'activée' : 'désactivée'}`);
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Notifications] Erreur toggle règle, fallback local:', error);
            // Fallback local
            rule.active = newState;
            this.showSuccess(`Règle ${newState ? 'activée' : 'désactivée'} (local)`);
        }
    }

    async deleteRule(id) {
        if (!confirm('Supprimer cette règle ?')) return;
        
        try {
            const data = await this.apiDelete(`/api/notifications/rules/${id}`);
            
            if (data.success) {
                this.rules = this.rules.filter(r => r.id !== id);
                this.updateRulesDisplay();
                this.showSuccess('Règle supprimée');
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Notifications] Erreur suppression règle, fallback local:', error);
            // Fallback local
            this.rules = this.rules.filter(r => r.id !== id);
            this.updateRulesDisplay();
            this.showSuccess('Règle supprimée (local)');
        }
    }
}

// Export
window.NotificationsSection = NotificationsSection;
