/**
 * AI Assistant Section — Multi-provider LLM integration for Swiftfox
 * Extends SectionBase for common functionality.
 *
 * Cards: Status, Chat (streaming SSE), Config, Quick Actions, Analyses, Usage
 * Exposes window.aiAssistant for cross-section usage.
 */

class AIAssistantSection extends SectionBase {
    constructor(container) {
        super(container, 'ai-assistant', { autoRefresh: false });
        this.status = null;
        this.config = null;
        this.usage = null;
        this.providers = {};
        this.analyses = [];
        this.health = {};
        this.chatHistory = [];
        this.isStreaming = false;
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    async onInit() {
        await this.loadData();
    }

    async loadData() {
        await this.loadAll();

        this.render();

        try {
            await this.loadConfigForm();
        } catch (e) {
            console.error('[ai-assistant] loadConfigForm error:', e);
        }

        // If not available yet, wait for backend startup to complete then reload
        if (!this.status?.available) {
            // Show a visual loading indicator inside the status card
            this.status = {
                available: false,
                loadingMessage: "Démarrage du moteur IA..."
            };
            this.render();

            let attempts = 0;
            const waitForReady = async () => {
                attempts++;
                try {
                    const health = await this.apiGet('/api/health');
                    // Update visual indicator
                    this.status.loadingMessage = `Vérification du démarrage... (${attempts})`;
                    this.render();

                    if (health?.ready) {
                        this.status.loadingMessage = "Chargement de la configuration...";
                        this.render();

                        await this.loadAll();
                        try { await this.loadConfigForm(); } catch (e) {}

                        // Clear the loading message once fully loaded
                        if (this.status) delete this.status.loadingMessage;
                        this.render();
                        return;
                    }
                } catch (e) {
                    this.status.loadingMessage = `Connexion au serveur en attente... (${attempts})`;
                    this.render();
                }
                setTimeout(waitForReady, 1000);
            };
            setTimeout(waitForReady, 1000);
        }
    }

    async loadAll() {
        await Promise.all([
            this.loadStatus(),
            this.loadUsage(),
            this.loadProviders(),
            this.loadAnalyses(),
            this.loadHealth(),
        ]);
    }

    async loadStatus() {
        try {
            this.status = await this.apiGet('/api/ai-assistant/status');
        } catch (e) {
            this.status = { available: false };
        }
    }

    async loadConfig() {
        try {
            this.config = await this.apiGet('/api/ai-assistant/config');
        } catch (e) {
            this.config = {};
        }
    }

    async loadUsage() {
        try {
            this.usage = await this.apiGet('/api/ai-assistant/usage');
        } catch (e) {
            this.usage = {};
        }
    }

    async loadProviders() {
        try {
            const data = await this.apiGet('/api/ai-assistant/providers');
            this.providers = data.providers || {};
        } catch (e) {
            this.providers = {};
        }
    }

    async loadAnalyses() {
        try {
            const data = await this.apiGet('/api/ai-assistant/analyses');
            this.analyses = data.analyses || [];
        } catch (e) {
            this.analyses = [];
        }
    }

    async loadHealth() {
        try {
            const data = await this.apiGet('/api/ai-assistant/health');
            this.health = data.health || {};
        } catch (e) {
            this.health = {};
        }
    }

    // ========== Render ==========

    renderContent() {
        const s = this.status || {};
        const available = s.available;
        const activeProvider = s.active_provider || 'N/A';

        return `
        <div class="ai-assistant-section">
            <!-- Status Banner -->
            <div class="card" style="margin-bottom:1.5rem;">
                <div class="card-header">
                    <div class="card-title">AI Assistant</div>
                    <div class="card-actions">
                        <span class="ai-status-badge ${available ? 'active' : 'inactive'}">
                            ${available ? 'Actif' : 'Non configuré'}
                        </span>
                        ${!available ? `<button class="btn btn-sm btn-primary" onclick="window.aiAssistantSection.installDeps()">Installer les SDK</button>` : ''}
                        <button class="btn btn-sm btn-secondary" onclick="window.aiAssistantSection.refreshAll()">Rafraîchir</button>
                    </div>
                </div>
                <div class="card-body">
                    ${this.renderProvidersGrid()}
                </div>
            </div>

            <!-- Main: Chat + Quick Actions -->
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;margin-bottom:1.5rem;">
                ${this.renderChatCard()}
                ${this.renderQuickActionsCard()}
            </div>

            <!-- Config + Usage -->
            <div style="display:grid;grid-template-columns:2fr 1fr;gap:1.5rem;margin-bottom:1.5rem;">
                ${this.renderConfigCard()}
                ${this.renderUsageCard()}
            </div>

            <!-- Analyses History -->
            ${this.renderAnalysesCard()}
        </div>
        `;
    }

    renderProvidersGrid() {
        const providerNames = ['anthropic', 'openai', 'gemini', 'mistral', 'groq', 'openrouter', 'ollama', 'custom'];
        const providerLabels = {
            anthropic: 'Anthropic', openai: 'OpenAI', gemini: 'Gemini',
            mistral: 'Mistral', groq: 'Groq', openrouter: 'OpenRouter',
            ollama: 'Ollama', custom: 'Custom'
        };
        const activeProvider = this.status?.active_provider || '';

        return `<div class="providers-grid">
            ${providerNames.map(p => {
                const info = this.providers[p] || {};
                const health = this.health[p] || {};
                const isActive = p === activeProvider;
                let statusClass = 'red';
                if (info.ready) statusClass = health.status || 'green';
                else if (info.sdk_installed) statusClass = 'orange';

                return `<div class="provider-card ${isActive ? 'active' : ''}" data-provider="${this.escapeHtml(p)}">
                    <div class="provider-status-dot ${statusClass}"></div>
                    <div class="provider-name">${providerLabels[p] || p}</div>
                    <div class="provider-model">${this.escapeHtml(info.model || '-')}</div>
                </div>`;
            }).join('')}
        </div>`;
    }

    renderChatCard() {
        return `<div class="card">
            <div class="card-header">
                <div class="card-title">Chat</div>
                <div class="card-actions">
                    <button class="btn btn-sm btn-secondary" onclick="window.aiAssistantSection.clearChat()">Effacer</button>
                </div>
            </div>
            <div class="card-body">
                <div id="ai-chat-messages" class="ai-chat-messages">
                    <div class="chat-bubble-ai">
                        Bonjour! Je suis l'assistant IA Swiftfox. Posez-moi des questions sur vos checkouts, configs ou optimisations.
                    </div>
                </div>
                <div style="display:flex;gap:.5rem;margin-top:.75rem;">
                    <input type="text" id="ai-chat-input" class="form-control"
                           placeholder="Posez votre question..."
                           onkeypress="if(event.key==='Enter')window.aiAssistantSection.sendChat()">
                    <button class="btn btn-primary" onclick="window.aiAssistantSection.sendChat()">Envoyer</button>
                </div>
                <div style="margin-top:.5rem;display:flex;gap:.5rem;flex-wrap:wrap;">
                    <button class="btn btn-sm btn-secondary" onclick="window.aiAssistantSection.quickChat('Pourquoi mes checkouts échouent-ils ?')">Échecs</button>
                    <button class="btn btn-sm btn-secondary" onclick="window.aiAssistantSection.quickChat('Comment optimiser ma configuration ?')">Config</button>
                    <button class="btn btn-sm btn-secondary" onclick="window.aiAssistantSection.quickChat('Analyse mes dernières performances')">Perf</button>
                </div>
            </div>
        </div>`;
    }

    renderQuickActionsCard() {
        return `<div class="card">
            <div class="card-header">
                <div class="card-title">Actions rapides</div>
            </div>
            <div class="card-body">
                <div class="quick-actions-grid">
                    <button class="quick-action-btn" onclick="window.aiAssistantSection.analyzeLastSession()">
                        <span class="qa-icon">&#128269;</span>
                        <span>Analyser dernière session</span>
                    </button>
                    <button class="quick-action-btn" onclick="window.aiAssistantSection.diagnoseRecentErrors()">
                        <span class="qa-icon">&#9888;&#65039;</span>
                        <span>Diagnostiquer échecs récents</span>
                    </button>
                    <button class="quick-action-btn" onclick="window.aiAssistantSection.optimizeConfig()">
                        <span class="qa-icon">&#9881;&#65039;</span>
                        <span>Optimiser config active</span>
                    </button>
                </div>
                <div id="ai-quick-result" style="margin-top:1rem;"></div>
            </div>
        </div>`;
    }

    renderConfigCard() {
        return `<div class="card">
            <div class="card-header">
                <div class="card-title">Configuration</div>
            </div>
            <div class="card-body" id="ai-config-form">
                <div style="color:var(--text-secondary);text-align:center;padding:1rem;">
                    Chargement...
                </div>
            </div>
        </div>`;
    }

    renderUsageCard() {
        const u = this.usage || {};
        const cost = u.estimated_cost_usd || 0;
        const byProvider = u.by_provider || {};
        const providerRows = Object.entries(byProvider).map(([pName, pData]) => {
            const models = Object.entries(pData.models || {}).map(([mName, mData]) =>
                `<div style="display:flex;justify-content:space-between;padding:.2rem .5rem;font-size:.75rem;color:var(--text-secondary);">
                    <span style="font-family:monospace;">${this.escapeHtml(mName)}</span>
                    <span>${mData.calls} appels · ${this.formatTokens(mData.input_tokens || 0)} in · ${this.formatTokens(mData.output_tokens || 0)} out · $${(mData.estimated_cost_usd || 0).toFixed(4)}</span>
                </div>`
            ).join('');
            return `<div style="margin-top:.5rem;padding:.5rem;background:var(--bg-secondary);border-radius:6px;">
                <div style="display:flex;justify-content:space-between;font-weight:500;font-size:.85rem;">
                    <span>${this.escapeHtml(pName)}</span>
                    <span>${pData.calls || 0} appels · $${(pData.estimated_cost_usd || 0).toFixed(4)}</span>
                </div>
                ${models}
            </div>`;
        }).join('');

        return `<div class="card">
            <div class="card-header">
                <div class="card-title">Usage</div>
            </div>
            <div class="card-body">
                <div class="usage-stats">
                    <div class="usage-item">
                        <div class="usage-value">${u.total_calls || 0}</div>
                        <div class="usage-label">Appels</div>
                    </div>
                    <div class="usage-item">
                        <div class="usage-value">${this.formatTokens(u.total_input_tokens || 0)}</div>
                        <div class="usage-label">Tokens In</div>
                    </div>
                    <div class="usage-item">
                        <div class="usage-value">${this.formatTokens(u.total_output_tokens || 0)}</div>
                        <div class="usage-label">Tokens Out</div>
                    </div>
                    <div class="usage-item">
                        <div class="usage-value usage-cost">$${cost.toFixed(4)}</div>
                        <div class="usage-label">Coût estimé</div>
                    </div>
                </div>
                ${providerRows ? `<div style="margin-top:.75rem;border-top:1px solid var(--border-color);padding-top:.5rem;">
                    <div style="font-weight:600;font-size:.85rem;margin-bottom:.25rem;">Détail par provider</div>
                    ${providerRows}
                </div>` : ''}
            </div>
        </div>`;
    }

    renderAnalysesCard() {
        if (!this.analyses || this.analyses.length === 0) {
            return `<div class="card"><div class="card-header"><div class="card-title">Analyses</div></div>
                <div class="card-body"><div style="text-align:center;color:var(--text-secondary);">Aucune analyse sauvegardée</div></div></div>`;
        }
        return `<div class="card">
            <div class="card-header">
                <div class="card-title">Analyses (${this.analyses.length})</div>
            </div>
            <div class="card-body" style="max-height:250px;overflow-y:auto;">
                ${this.analyses.slice(0, 20).map(a => `
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:.5rem;background:var(--bg-secondary);border-radius:6px;margin-bottom:.25rem;font-size:.85rem;">
                        <div style="flex:1;">
                            <div style="font-weight:500;">${this.escapeHtml(a.site || 'N/A')}</div>
                            <div style="color:var(--text-secondary);font-size:.75rem;">${this.escapeHtml(a.timestamp || '')}</div>
                        </div>
                        <div style="flex:1;color:var(--text-secondary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${this.escapeHtml(a.summary || '')}">
                            ${this.escapeHtml(a.summary || 'N/A')}
                        </div>
                    </div>
                `).join('')}
            </div>
        </div>`;
    }

    formatTokens(n) {
        if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
        if (n >= 1000) return (n / 1000).toFixed(1) + 'K';
        return String(n);
    }

    // ========== Event Listeners ==========

    setupEventListeners() {
        window.aiAssistantSection = this;
        // Expose global API for other sections
        window.aiAssistant = {
            chat: (msg, opts) => this.publicChat(msg, opts),
            analyzeSession: (data) => this.publicAnalyzeSession(data),
            reviewConfig: (data) => this.publicReviewConfig(data),
            testConnection: (provider) => this.publicTestConnection(provider),
            isAvailable: () => this.status?.available || false,
        };
    }

    // ========== Chat ==========

    async sendChat() {
        const input = this.$('#ai-chat-input');
        const message = input?.value.trim();
        if (!message || this.isStreaming) return;

        input.value = '';
        this.addChatBubble(message, 'user');
        this.chatHistory.push({ role: 'user', content: message });

        // Try streaming first
        const streaming = this.status?.available;
        if (streaming) {
            await this.sendChatStreaming(message);
        } else {
            await this.sendChatNormal(message);
        }
    }

    async sendChatStreaming(message) {
        const msgContainer = this.$('#ai-chat-messages');
        if (!msgContainer) return;

        // Create response bubble with typing indicator
        const bubble = document.createElement('div');
        bubble.className = 'chat-bubble-ai';
        bubble.innerHTML = '<span class="ai-typing-indicator"><span></span><span></span><span></span></span>';
        msgContainer.appendChild(bubble);
        msgContainer.scrollTop = msgContainer.scrollHeight;

        this.isStreaming = true;
        let fullText = '';

        try {
            const historyParam = encodeURIComponent(JSON.stringify(this.chatHistory.slice(-10)));
            const msgParam = encodeURIComponent(message);
            const url = `/api/ai-assistant/chat/stream?message=${msgParam}&history=${historyParam}`;

            
            // CSRF Token support
            if (!window._csrfToken) {
                try {
                    const csrfResp = await fetch('/api/csrf-token?_t=' + Date.now(), { cache: 'no-store' });
                    const csrfData = await csrfResp.json();
                    window._csrfToken = csrfData.token;
                } catch(e) {}
            }
            
            const response = await fetch(url, {
                headers: window._csrfToken ? { 'X-CSRF-Token': window._csrfToken } : {}
            });

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');
                buffer = lines.pop() || '';

                for (const line of lines) {
                    if (!line.startsWith('data: ')) continue;
                    try {
                        const data = JSON.parse(line.slice(6));
                        if (data.error) {
                            fullText += `\n[Erreur: ${data.error}]`;
                            break;
                        }
                        if (data.delta) {
                            fullText += data.delta;
                            bubble.innerHTML = this.formatChatMessage(fullText);
                            msgContainer.scrollTop = msgContainer.scrollHeight;
                        }
                    } catch (e) { /* skip invalid lines */ }
                }
            }
        } catch (e) {
            // Fallback to non-streaming — bubble is passed so sendChatNormal updates it directly
            this.isStreaming = false;
            await this.sendChatNormal(message, bubble);
            return;
        } finally {
            this.isStreaming = false;
        }

        if (fullText) {
            bubble.innerHTML = this.formatChatMessage(fullText);
            this.chatHistory.push({ role: 'assistant', content: fullText });
        } else {
            bubble.innerHTML = '<em style="color:var(--text-secondary)">Pas de réponse</em>';
        }
        msgContainer.scrollTop = msgContainer.scrollHeight;
    }

    async sendChatNormal(message, existingBubble) {
        const msgContainer = this.$('#ai-chat-messages');
        let bubble = existingBubble;
        if (!bubble && msgContainer) {
            bubble = document.createElement('div');
            bubble.className = 'chat-bubble-ai';
            bubble.innerHTML = '<span class="ai-typing-indicator"><span></span><span></span><span></span></span>';
            msgContainer.appendChild(bubble);
        }

        try {
            const data = await this.apiPost('/api/ai-assistant/chat', {
                message,
                history: this.chatHistory.slice(-10),
            });
            const response = data.response || data.error || 'Pas de réponse.';
            if (bubble) bubble.innerHTML = this.formatChatMessage(response);

            // Provider badge
            if (data.provider && bubble) {
                const badge = document.createElement('div');
                badge.className = 'ai-provider-tag';
                badge.textContent = data.provider;
                bubble.appendChild(badge);
            }

            this.chatHistory.push({ role: 'assistant', content: response });
        } catch (e) {
            if (bubble) bubble.innerHTML = '<em style="color:var(--color-error)">Erreur: ' + this.escapeHtml(e.message) + '</em>';
        }
        if (msgContainer) msgContainer.scrollTop = msgContainer.scrollHeight;
    }

    quickChat(question) {
        const input = this.$('#ai-chat-input');
        if (input) {
            input.value = question;
            this.sendChat();
        }
    }

    addChatBubble(text, sender) {
        const container = this.$('#ai-chat-messages');
        if (!container) return;
        const bubble = document.createElement('div');
        bubble.className = sender === 'user' ? 'chat-bubble-user' : 'chat-bubble-ai';
        bubble.innerHTML = this.formatChatMessage(text);
        container.appendChild(bubble);
        container.scrollTop = container.scrollHeight;
    }

    formatChatMessage(text) {
        return this.escapeHtml(text)
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/`([^`]+)`/g, '<code>$1</code>')
            .replace(/\n/g, '<br>');
    }

    clearChat() {
        const container = this.$('#ai-chat-messages');
        if (container) {
            container.innerHTML = `<div class="chat-bubble-ai">
                Bonjour! Je suis l'assistant IA Swiftfox. Posez-moi des questions sur vos checkouts, configs ou optimisations.
            </div>`;
        }
        this.chatHistory = [];
    }

    // ========== Quick Actions ==========

    async analyzeLastSession() {
        const resultEl = this.$('#ai-quick-result');
        if (resultEl) resultEl.innerHTML = '<div class="loading">Analyse en cours...</div>';

        try {
            const data = await this.apiPost('/api/ai-assistant/analyze-session', {});
            if (data.error) {
                if (resultEl) resultEl.innerHTML = `<div style="color:var(--color-error);">${this.escapeHtml(data.error)}</div>`;
                return;
            }
            if (resultEl) resultEl.innerHTML = this.renderAnalysisResult(data);
            this.showSuccess('Session analysée');
            this.loadAnalyses().then(() => {
                const card = this.container.querySelector('.ai-assistant-section');
                if (card) {
                    const last = card.lastElementChild;
                    if (last) last.outerHTML = this.renderAnalysesCard();
                }
            });
        } catch (e) {
            if (resultEl) resultEl.innerHTML = `<div style="color:var(--color-error);">Erreur: ${this.escapeHtml(e.message)}</div>`;
        }
    }

    async diagnoseRecentErrors() {
        this.quickChat('Analyse les 5 derniers échecs de checkout et propose des solutions.');
    }

    async optimizeConfig() {
        const resultEl = this.$('#ai-quick-result');
        if (resultEl) resultEl.innerHTML = '<div class="loading">Review en cours...</div>';

        try {
            // Get list of configs and review the first active one
            const configs = await this.apiGet('/api/configs');
            const configList = configs.configs || [];
            if (configList.length === 0) {
                if (resultEl) resultEl.innerHTML = '<div style="color:var(--text-secondary);">Aucune config trouvée</div>';
                return;
            }
            const firstName = configList[0].name || configList[0];
            const data = await this.apiPost('/api/ai-assistant/review-config', { config_name: firstName });
            if (data.error) {
                if (resultEl) resultEl.innerHTML = `<div style="color:var(--color-error);">${this.escapeHtml(data.error)}</div>`;
                return;
            }
            if (resultEl) resultEl.innerHTML = this.renderReviewResult(data);
        } catch (e) {
            if (resultEl) resultEl.innerHTML = `<div style="color:var(--color-error);">Erreur: ${this.escapeHtml(e.message)}</div>`;
        }
    }

    renderAnalysisResult(data) {
        const summary = data.summary || data.raw_text || 'N/A';
        const issues = data.issues || [];
        const recommendations = data.recommendations || [];
        return `
        <div class="analysis-result">
            <div style="font-weight:600;margin-bottom:.5rem;">Résumé</div>
            <div style="margin-bottom:.75rem;">${this.escapeHtml(summary)}</div>
            ${issues.length > 0 ? `
                <div style="font-weight:600;margin-bottom:.25rem;">Problèmes (${issues.length})</div>
                ${issues.map(i => `<div style="padding:.25rem .5rem;margin-bottom:.25rem;background:var(--bg-secondary);border-radius:4px;border-left:3px solid ${i.severity === 'high' ? 'var(--color-error)' : 'var(--color-warning)'};">
                    <span style="font-weight:500;">${this.escapeHtml(i.type || '')}</span>: ${this.escapeHtml(i.detail || '')}
                </div>`).join('')}
            ` : ''}
            ${recommendations.length > 0 ? `
                <div style="font-weight:600;margin-top:.5rem;margin-bottom:.25rem;">Recommandations</div>
                <ul style="margin:0;padding-left:1.25rem;">${recommendations.map(r => `<li>${this.escapeHtml(r)}</li>`).join('')}</ul>
            ` : ''}
        </div>`;
    }

    renderReviewResult(data) {
        const score = data.score ?? 'N/A';
        const issues = data.issues || [];
        const improvements = data.improvements || [];
        const scoreColor = score >= 70 ? 'var(--success-color, #22c55e)' : score >= 40 ? 'var(--color-warning, #f59e0b)' : 'var(--color-error, #ef4444)';
        return `
        <div class="analysis-result">
            <div style="text-align:center;margin-bottom:.75rem;">
                <div style="font-size:2rem;font-weight:bold;color:${scoreColor};">${score}/100</div>
                <div style="color:var(--text-secondary);">Score de qualité</div>
            </div>
            ${issues.length > 0 ? `
                <div style="font-weight:600;margin-bottom:.25rem;">Problèmes (${issues.length})</div>
                ${issues.slice(0, 5).map(i => `<div style="padding:.25rem .5rem;margin-bottom:.25rem;background:var(--bg-secondary);border-radius:4px;">
                    ${this.escapeHtml(i.detail || i.type || JSON.stringify(i))}
                </div>`).join('')}
            ` : ''}
            ${improvements.length > 0 ? `
                <div style="font-weight:600;margin-top:.5rem;margin-bottom:.25rem;">Améliorations</div>
                <ul style="margin:0;padding-left:1.25rem;">${improvements.slice(0, 5).map(r => `<li>${this.escapeHtml(r)}</li>`).join('')}</ul>
            ` : ''}
        </div>`;
    }

    // ========== Config Form ==========

    async loadConfigForm() {
        await this.loadConfig();
        let formEl = this.$('#ai-config-form');
        // If DOM not ready yet, wait a tick and retry once
        if (!formEl) {
            await new Promise(r => setTimeout(r, 100));
            formEl = this.$('#ai-config-form');
        }
        if (!formEl) {
            console.warn('[ai-assistant] #ai-config-form not found in DOM');
            return;
        }
        if (!this.config) return;

        const cfg = this.config;
        const providers = cfg.providers || {};
        const taskProviders = cfg.task_providers || {};
        const providerNames = Object.keys(providers);

        formEl.innerHTML = `
        <div style="display:flex;flex-direction:column;gap:1rem;">
            <!-- Default Provider -->
            <div class="form-group">
                <label>Provider par défaut</label>
                <select id="ai-cfg-default-provider" class="form-control">
                    ${providerNames.map(p => `<option value="${p}" ${p === cfg.default_provider ? 'selected' : ''}>${p}</option>`).join('')}
                </select>
            </div>

            <!-- Task Routing -->
            <div style="font-weight:600;">Routing par tâche</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:.5rem;">
                ${['analyze_session', 'suggest_fix', 'review_config', 'chat'].map(task => `
                    <div class="form-group" style="margin-bottom:0;">
                        <label style="font-size:.85rem;">${task}</label>
                        <select id="ai-cfg-task-${task}" class="form-control" style="font-size:.85rem;">
                            <option value="">Par défaut</option>
                            ${providerNames.map(p => `<option value="${p}" ${taskProviders[task] === p ? 'selected' : ''}>${p}</option>`).join('')}
                        </select>
                    </div>
                `).join('')}
            </div>

            <!-- Provider Configs -->
            <div style="font-weight:600;">Providers</div>
            ${providerNames.map(pName => {
                const pc = providers[pName] || {};
                return `<div class="provider-accordion">
                    <div class="provider-header" onclick="this.parentElement.classList.toggle('open')">
                        <span>${pName}</span>
                        <span class="provider-status-dot ${this.providers[pName]?.ready ? 'green' : 'red'}" style="width:8px;height:8px;"></span>
                    </div>
                    <div class="provider-body">
                        ${(pName === 'ollama' || pName === 'custom') ? `
                        <div class="form-group">
                            <label>Base URL</label>
                            <input type="text" class="form-control" id="ai-cfg-${pName}-url" autocomplete="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true"
                                   value="${this.escapeHtml(pc.base_url || '')}" placeholder="http://localhost:11434">
                        </div>` : ''}
                        ${pName === 'custom' ? `
                        <div class="form-group">
                            <label>Auth Type</label>
                            <select class="form-control" id="ai-cfg-custom-auth-type"
                                    onchange="document.getElementById('ai-cfg-custom-key-group').style.display=this.value==='none'?'none':'block'">
                                <option value="openai" ${pc.auth_type === 'openai' ? 'selected' : ''}>OpenAI (Bearer)</option>
                                <option value="anthropic" ${pc.auth_type === 'anthropic' ? 'selected' : ''}>Anthropic (x-api-key)</option>
                                <option value="none" ${pc.auth_type === 'none' ? 'selected' : ''}>Aucune</option>
                            </select>
                        </div>
                        <div class="form-group" id="ai-cfg-custom-key-group" style="display:${pc.auth_type === 'none' ? 'none' : 'block'}">
                            <label>API Key <span style="opacity:0.5;font-size:0.85em">(optionnelle)</span></label>
                            <input type="text" class="form-control" id="ai-cfg-custom-key" autocomplete="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true"
                                   value="${this.escapeHtml(pc.api_key || '')}" placeholder="sk-...">
                        </div>` : ''}
                        ${pName !== 'ollama' && pName !== 'custom' ? `
                        <div class="form-group">
                            <label>API Key</label>
                            <input type="text" class="form-control" id="ai-cfg-${pName}-key" autocomplete="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true"
                                   value="${this.escapeHtml(pc.api_key || '')}" placeholder="sk-...">
                        </div>` : ''}
                        ${pName === 'anthropic' ? `
                        <div class="form-group">
                            <label>Setup Token (expérimental)</label>
                            <input type="text" class="form-control" id="ai-cfg-anthropic-setup-token" autocomplete="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true"
                                   value="${this.escapeHtml(pc.setup_token || '')}" placeholder="sk-ant-oat01-...">
                        </div>` : ''}
                        <div class="form-group">
                            <label>Modèle</label>
                            <input type="text" class="form-control" id="ai-cfg-${pName}-model" autocomplete="off" spellcheck="false" data-lpignore="true" data-1p-ignore="true"
                                   value="${this.escapeHtml(pc.model || '')}" placeholder="model-name">
                        </div>
                        <button class="btn btn-sm btn-secondary" onclick="window.aiAssistantSection.testConnection('${pName}')" style="margin-top:.25rem;">
                            Tester connexion
                        </button>
                        <span id="ai-test-result-${pName}" style="margin-left:.5rem;font-size:.85rem;"></span>
                    </div>
                </div>`;
            }).join('')}

            <!-- Save + Export/Import -->
            <div style="display:flex;gap:.5rem;margin-top:.5rem;flex-wrap:wrap;">
                <button class="btn btn-primary" onclick="window.aiAssistantSection.saveConfig()">
                    Sauvegarder la configuration
                </button>
                <button class="btn btn-secondary" onclick="window.aiAssistantSection.exportConfig()">
                    Exporter
                </button>
                <button class="btn btn-secondary" onclick="window.aiAssistantSection.importConfigDialog()">
                    Importer
                </button>
            </div>
        </div>`;
    }

    async saveConfig() {
        const updates = { providers: {}, task_providers: {} };

        // Default provider
        const defProv = this.$('#ai-cfg-default-provider');
        if (defProv) updates.default_provider = defProv.value;

        // Task providers
        ['analyze_session', 'suggest_fix', 'review_config', 'chat'].forEach(task => {
            const sel = this.$(`#ai-cfg-task-${task}`);
            if (sel) updates.task_providers[task] = sel.value || null;
        });

        // Provider configs
        const providerNames = Object.keys(this.config?.providers || {});
        for (const pName of providerNames) {
            updates.providers[pName] = {};
            const keyEl = this.$(`#ai-cfg-${pName}-key`);
            if (keyEl && keyEl.value && !keyEl.value.includes('***')) {
                updates.providers[pName].api_key = keyEl.value;
            }
            const modelEl = this.$(`#ai-cfg-${pName}-model`);
            if (modelEl) updates.providers[pName].model = modelEl.value;
            const urlEl = this.$(`#ai-cfg-${pName}-url`);
            if (urlEl) updates.providers[pName].base_url = urlEl.value;
        }

        // Anthropic setup token
        const stEl = this.$('#ai-cfg-anthropic-setup-token');
        if (stEl && stEl.value && !stEl.value.includes('***')) {
            updates.providers.anthropic = updates.providers.anthropic || {};
            updates.providers.anthropic.setup_token = stEl.value;
        }

        // Custom auth type
        const authEl = this.$('#ai-cfg-custom-auth-type');
        if (authEl) {
            updates.providers.custom = updates.providers.custom || {};
            updates.providers.custom.auth_type = authEl.value;
        }

        try {
            await this.apiPost('/api/ai-assistant/config', updates);
            this.showSuccess('Configuration sauvegardée');
            await this.loadAll();
            this.render();
            this.setupEventListeners();
            await this.loadConfigForm();
        } catch (e) {
            this.showToastError('Erreur: ' + e.message);
        }
    }

    async testConnection(provider) {
        const resultEl = this.$(`#ai-test-result-${provider}`);
        if (resultEl) resultEl.innerHTML = '<span style="color:var(--text-secondary)">Test...</span>';

        try {
            // Collecter les valeurs courantes du formulaire pour ce provider
            // (permet de tester sans sauvegarder d'abord)
            const configOverride = {};
            const urlEl = this.$(`#ai-cfg-${provider}-url`);
            if (urlEl && urlEl.value) configOverride.base_url = urlEl.value;
            const keyEl = this.$(`#ai-cfg-${provider}-key`);
            if (keyEl && keyEl.value && !keyEl.value.includes('***')) configOverride.api_key = keyEl.value;
            const modelEl = this.$(`#ai-cfg-${provider}-model`);
            if (modelEl && modelEl.value) configOverride.model = modelEl.value;
            if (provider === 'custom') {
                const authEl = this.$('#ai-cfg-custom-auth-type');
                if (authEl) configOverride.auth_type = authEl.value;
            }

            const data = await this.apiPost('/api/ai-assistant/test-connection', {
                provider,
                config_override: Object.keys(configOverride).length ? configOverride : undefined
            });
            if (data.ok) {
                if (resultEl) resultEl.innerHTML = `<span style="color:var(--success-color);">✅ ${data.latency_ms}ms (${data.api_format || 'ok'})</span>`;
                this._removeErrorDetail(provider);
            } else {
                const errMsg = data.error || 'Échec';
                if (resultEl) resultEl.innerHTML = `<span style="color:var(--color-error);">❌ Erreur (voir détails ci-dessous)</span>`;
                this._showErrorDetail(provider, errMsg);
            }
        } catch (e) {
            if (resultEl) resultEl.innerHTML = `<span style="color:var(--color-error);">❌ ${this.escapeHtml(e.message)}</span>`;
            this._showErrorDetail(provider, `Exception JS: ${e.stack || e.message}`);
        }
    }

    _showErrorDetail(provider, msg) {
        this._removeErrorDetail(provider);
        const id = `ai-err-detail-${provider}`;
        const div = document.createElement('div');
        div.id = id;
        div.style.cssText = 'margin-top:8px;padding:10px;background:#1a0000;border:1px solid #ff4444;border-radius:6px;font-family:monospace;font-size:11px;color:#ff9999;white-space:pre-wrap;word-break:break-all;max-height:300px;overflow-y:auto;line-height:1.5;';
        div.textContent = msg;
        // Insérer après le bouton "Tester connexion"
        const testBtn = this.$(`#ai-cfg-${provider}-test`) || this.$(`[onclick*="testConnection('${provider}')"]`);
        const parent = testBtn ? testBtn.closest('.form-group') || testBtn.parentElement : null;
        if (parent) {
            parent.appendChild(div);
        } else {
            // Fallback : chercher le résultat et l'insérer après
            const resultEl = this.$(`#ai-test-result-${provider}`);
            if (resultEl && resultEl.parentElement) resultEl.parentElement.appendChild(div);
        }
    }

    _removeErrorDetail(provider) {
        const existing = document.getElementById(`ai-err-detail-${provider}`);
        if (existing) existing.remove();
    }

    // ========== Export / Import ==========

    async exportConfig() {
        try {
            const data = await this.apiGet('/api/ai-assistant/export');
            if (data.error) { this.showToastError(data.error); return; }
            const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `ai-assistant-config-${new Date().toISOString().slice(0, 10)}.json`;
            a.click();
            URL.revokeObjectURL(url);
            this.showSuccess('Configuration exportee');
        } catch (e) {
            this.showToastError('Erreur export: ' + e.message);
        }
    }

    importConfigDialog() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.json';
        input.onchange = async (ev) => {
            const file = ev.target.files[0];
            if (!file) return;
            try {
                const text = await file.text();
                const data = JSON.parse(text);
                const result = await this.apiPost('/api/ai-assistant/import', data);
                if (result.success) {
                    this.showSuccess('Configuration importee');
                    await this.loadAll();
                    this.render();
                    this.setupEventListeners();
                } else {
                    this.showToastError(result.error || 'Erreur import');
                }
            } catch (e) {
                this.showToastError('Fichier JSON invalide: ' + e.message);
            }
        };
        input.click();
    }

    // ========== Refresh ==========

    async refreshAll() {
        await this.loadAll();
        this.render();
        this.setupEventListeners();
        await this.loadConfigForm();
        this.showInfo('Données rafraîchies');
    }

    // ========== Public API for other sections ==========

    async publicChat(message, opts = {}) {
        try {
            return await this.apiPost('/api/ai-assistant/chat', {
                message,
                history: opts.history || [],
                context: opts.context || null,
            });
        } catch (e) {
            return { error: e.message };
        }
    }

    async publicAnalyzeSession(sessionData) {
        try {
            return await this.apiPost('/api/ai-assistant/analyze-session', {
                session_data: sessionData,
            });
        } catch (e) {
            return { error: e.message };
        }
    }

    async publicReviewConfig(configData) {
        try {
            return await this.apiPost('/api/ai-assistant/review-config', {
                config: configData,
            });
        } catch (e) {
            return { error: e.message };
        }
    }

    async publicTestConnection(provider) {
        try {
            return await this.apiPost('/api/ai-assistant/test-connection', { provider });
        } catch (e) {
            return { ok: false, error: e.message };
        }
    }

    async installDeps() {
        const btn = this.container.querySelector('.btn-primary');
        if (btn) {
            btn.disabled = true;
            btn.textContent = 'Installation en cours...';
        }
        try {
            const res = await this.apiPost('/api/ai-assistant/install-deps', {});
            if (res.success) {
                this.showToast('SDK installés avec succès. Rechargement...', 'success');
                await this.loadAll();
                this.render();
            } else {
                this.showToast(res.error || 'Échec de l\'installation', 'error');
            }
        } catch (e) {
            this.showToast('Erreur: ' + e.message, 'error');
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.textContent = 'Installer les SDK';
            }
        }
    }

    onDestroy() {
        window.aiAssistantSection = null;
        // Keep window.aiAssistant for other sections
    }
}

// Register section
window.AIAssistantSection = AIAssistantSection;
SectionBase.register('ai-assistant', AIAssistantSection);
