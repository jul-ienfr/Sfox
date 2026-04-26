/**
 * AI/ML Section - Intelligence Artificielle et Machine Learning
 * Extends SectionBase for common functionality
 */

class AIMLSection extends SectionBase {
    constructor(container) {
        super(container, 'ai-ml', {
            autoRefresh: false
        });
        
        this.modelStatus = null;
        this.predictions = [];
        this.recommendations = [];
        this.anomalies = [];
        this.patterns = [];
        this.chatHistory = [];
        this.predictionHistory = this.loadPredictionHistory();
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    loadPredictionHistory() {
        try {
            return JSON.parse(localStorage.getItem('ai-prediction-history') || '[]');
        } catch {
            return [];
        }
    }

    savePredictionHistory() {
        try {
            localStorage.setItem('ai-prediction-history', JSON.stringify(this.predictionHistory.slice(-50)));
        } catch (e) {
            console.warn('Erreur sauvegarde historique prédictions:', e);
        }
    }

    async onInit() {
        await this.loadAll();
    }

    async loadData() {
        await this.loadAll();
    }

    async loadAll() {
        await Promise.all([
            this.loadModelStatus(),
            this.loadRecommendations(),
            this.loadAnomalies(),
            this.loadPatterns()
        ]);
    }

    renderContent() {
        return `
            <div class="ai-ml-section">
                <!-- Model Status -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">🤖 Statut du Modèle</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.refreshAll()">🔄 Rafraîchir</button>
                        </div>
                    </div>
                    <div class="card-body" id="model-status">
                        ${this.renderModelStatus()}
                    </div>
                </div>

                <!-- Main Grid -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    
                    <!-- Prédiction de succès -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🎯 ${this.t('ai.predict_success') || 'Prédiction de Succès'}</div>
                        </div>
                        <div class="card-body">
                            <div class="form-group">
                                <label>URL du site</label>
                                <input type="url" id="predict-url" class="form-control" placeholder="https://example.com/product">
                            </div>
                            <div class="form-group">
                                <label>Profil</label>
                                <select id="predict-profile" class="form-control">
                                    <option value="">Sélectionner un profil</option>
                                </select>
                            </div>
                            <button class="btn btn-primary" style="width: 100%;" onclick="window.aimlSection.predict()">
                                🔮 Prédire le succès
                            </button>
                            <div id="prediction-result" style="margin-top: 1rem;"></div>
                        </div>
                    </div>

                    <!-- Recommandations -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">💡 ${this.t('ai.recommendations') || 'Recommandations'}</div>
                        </div>
                        <div class="card-body" id="recommendations-container" style="max-height: 350px; overflow-y: auto;">
                            ${this.renderRecommendations()}
                        </div>
                    </div>
                </div>

                <!-- Anomalies & Patterns -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    
                    <!-- Détection d'anomalies -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🚨 ${this.t('ai.anomalies') || 'Détection d\'Anomalies'}</div>
                        </div>
                        <div class="card-body" id="anomalies-container" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderAnomalies()}
                        </div>
                    </div>

                    <!-- Patterns détectés -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📊 ${this.t('ai.patterns') || 'Patterns Détectés'}</div>
                        </div>
                        <div class="card-body" id="patterns-container" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderPatterns()}
                        </div>
                    </div>
                </div>

                <!-- Training & History -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    
                    <!-- Entraînement -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🏋️ ${this.t('ai.training') || 'Entraînement du Modèle'}</div>
                        </div>
                        <div class="card-body">
                            <div id="training-status" style="margin-bottom: 1rem;">
                                ${this.renderTrainingStatus()}
                            </div>
                            <button class="btn btn-primary" style="width: 100%;" onclick="window.aimlSection.trainModel()">
                                🚀 Lancer l'entraînement
                            </button>
                        </div>
                    </div>

                    <!-- Historique des prédictions -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📜 ${this.t('ai.history') || 'Historique des Prédictions'}</div>
                            <div class="card-actions">
                                <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.clearHistory()">🗑️</button>
                                <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.exportHistory()">📤</button>
                            </div>
                        </div>
                        <div class="card-body" id="prediction-history" style="max-height: 250px; overflow-y: auto;">
                            ${this.renderHistory()}
                        </div>
                    </div>
                </div>

                <!-- Batch Prediction -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">📋 ${this.t('ai.batch_predict') || 'Prédiction en Lot'}</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>URLs (une par ligne)</label>
                            <textarea id="batch-urls" class="form-control" rows="4" placeholder="https://site1.com/product1&#10;https://site2.com/product2"></textarea>
                        </div>
                        <button class="btn btn-primary" onclick="window.aimlSection.batchPredict()">
                            🔮 Prédire en lot
                        </button>
                        <div id="batch-results" style="margin-top: 1rem;"></div>
                    </div>
                </div>

                <!-- AI Chatbot -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">💬 ${this.t('ai.chatbot') || 'Assistant IA'}</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.clearChat()">🗑️ Effacer</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="chat-messages" style="max-height: 300px; overflow-y: auto; margin-bottom: 1rem; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div class="chat-message bot" style="margin-bottom: 0.75rem; padding: 0.75rem; background: var(--primary-color); color: white; border-radius: 12px 12px 12px 0; max-width: 80%;">
                                👋 Bonjour ! Je suis votre assistant IA. Posez-moi des questions sur vos checkouts, configurations ou optimisations.
                            </div>
                        </div>
                        <div style="display: flex; gap: 0.5rem;">
                            <input type="text" id="chat-input" class="form-control" placeholder="Posez votre question..." 
                                   onkeypress="if(event.key==='Enter') window.aimlSection.sendChat()">
                            <button class="btn btn-primary" onclick="window.aimlSection.sendChat()">📤</button>
                        </div>
                        <div style="margin-top: 0.75rem; display: flex; gap: 0.5rem; flex-wrap: wrap;">
                            <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.quickChat('Pourquoi mes checkouts échouent-ils ?')">❓ Échecs</button>
                            <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.quickChat('Comment optimiser ma configuration ?')">⚙️ Config</button>
                            <button class="btn btn-sm btn-secondary" onclick="window.aimlSection.quickChat('Analyse mes dernières performances')">📊 Perf</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        window.aimlSection = this;
        this.loadProfilesForSelect();
    }

    async loadProfilesForSelect() {
        try {
            const data = await this.apiGet('/api/profiles');
            const select = this.$('#predict-profile');
            if (select && data.profiles) {
                data.profiles.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = p.name;
                    opt.textContent = p.name;
                    select.appendChild(opt);
                });
            }
        } catch (error) {
            console.error('Erreur chargement profils:', error);
        }
    }

    async refreshAll() {
        await this.loadAll();
        this.render();
        this.showInfo('Données IA rafraîchies');
    }

    // === Model Status ===

    async loadModelStatus() {
        try {
            const data = await this.apiGet('/api/ai/model/status');
            this.modelStatus = data.status || data || {};
        } catch (error) {
            console.error('Erreur chargement status modèle:', error);
            this.modelStatus = { status: 'unknown', accuracy: null };
        }
    }

    renderModelStatus() {
        const status = this.modelStatus || {};
        const isReady = status.status === 'ready' || status.status === 'trained';
        const accuracy = status.accuracy || status.metrics?.accuracy;

        return `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 1rem;">
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Statut</div>
                    <div style="font-size: 1.2rem; font-weight: bold; color: ${isReady ? 'var(--success-color)' : 'var(--warning-color)'};">
                        ${isReady ? '✅ Prêt' : '⏳ Non entraîné'}
                    </div>
                </div>
                ${accuracy !== null && accuracy !== undefined ? `
                    <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">Précision</div>
                        <div style="font-size: 1.2rem; font-weight: bold; color: var(--success-color);">${(accuracy * 100).toFixed(1)}%</div>
                    </div>
                ` : ''}
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Samples</div>
                    <div style="font-size: 1.2rem; font-weight: bold;">${status.samples || status.training_samples || 0}</div>
                </div>
                <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">Dernière MAJ</div>
                    <div style="font-size: 0.9rem;">${status.last_trained ? this.timeAgo(status.last_trained) : 'Jamais'}</div>
                </div>
            </div>
        `;
    }

    renderTrainingStatus() {
        const status = this.modelStatus || {};
        if (status.training_in_progress) {
            return `
                <div style="text-align: center;">
                    <div style="font-size: 2rem;">⏳</div>
                    <div>Entraînement en cours... ${status.progress || 0}%</div>
                    <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; margin-top: 0.5rem; overflow: hidden;">
                        <div style="height: 100%; width: ${status.progress || 0}%; background: var(--primary-color);"></div>
                    </div>
                </div>
            `;
        }
        return `
            <div style="text-align: center; color: var(--text-secondary);">
                Modèle prêt pour l'entraînement
            </div>
        `;
    }

    // === Prediction ===

    async predict() {
        const url = this.$('#predict-url')?.value.trim();
        const profile = this.$('#predict-profile')?.value;

        if (!url) {
            this.showToastError('Veuillez entrer une URL');
            return;
        }

        const resultContainer = this.$('#prediction-result');
        if (resultContainer) {
            resultContainer.innerHTML = '<div class="loading">Analyse en cours...</div>';
        }

        try {
            const data = await this.apiPost('/api/ai/predict', { url, profile });

            const probability = data.probability || data.success_probability || 0;
            const confidence = data.confidence || 0;
            const factors = data.factors || [];

            const probColor = probability >= 0.7 ? 'success' : probability >= 0.4 ? 'warning' : 'danger';

            if (resultContainer) {
                resultContainer.innerHTML = `
                    <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                        <div style="font-size: 2.5rem; font-weight: bold; color: var(--${probColor}-color);">
                            ${(probability * 100).toFixed(0)}%
                        </div>
                        <div style="color: var(--text-secondary);">Probabilité de succès</div>
                        <div style="font-size: 0.85rem; margin-top: 0.5rem;">Confiance: ${(confidence * 100).toFixed(0)}%</div>
                    </div>
                    ${factors.length > 0 ? `
                        <div style="margin-top: 1rem;">
                            <div style="font-weight: 500; margin-bottom: 0.5rem;">Facteurs:</div>
                            ${factors.map(f => `
                                <div style="display: flex; justify-content: space-between; padding: 0.25rem 0; font-size: 0.85rem;">
                                    <span>${this.escapeHtml(f.name)}</span>
                                    <span style="color: ${f.impact > 0 ? 'var(--success-color)' : 'var(--danger-color)'};">
                                        ${f.impact > 0 ? '+' : ''}${(f.impact * 100).toFixed(0)}%
                                    </span>
                                </div>
                            `).join('')}
                        </div>
                    ` : ''}
                `;
            }

            // Save to history
            this.predictionHistory.unshift({
                url,
                profile,
                probability,
                confidence,
                timestamp: new Date().toISOString()
            });
            this.savePredictionHistory();
            
            const historyContainer = this.$('#prediction-history');
            if (historyContainer) {
                historyContainer.innerHTML = this.renderHistory();
            }
        } catch (error) {
            console.error('Erreur prédiction:', error);
            if (resultContainer) {
                resultContainer.innerHTML = `<div class="error" style="color: var(--danger-color);">Erreur: ${this.escapeHtml(error.message)}</div>`;
            }
        }
    }

    async batchPredict() {
        const textarea = this.$('#batch-urls');
        const urls = textarea?.value.trim().split('\n').filter(u => u.trim());

        if (!urls || urls.length === 0) {
            this.showToastError('Veuillez entrer au moins une URL');
            return;
        }

        const resultsContainer = this.$('#batch-results');
        if (resultsContainer) {
            resultsContainer.innerHTML = '<div class="loading">Analyse en cours...</div>';
        }

        try {
            const data = await this.apiPost('/api/ai/predict/batch', { urls });
            const results = data.results || [];

            if (resultsContainer) {
                resultsContainer.innerHTML = results.map(r => {
                    const prob = r.probability || 0;
                    const probColor = prob >= 0.7 ? 'success' : prob >= 0.4 ? 'warning' : 'danger';
                    return `
                        <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; margin-bottom: 0.25rem;">
                            <span style="flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${this.escapeHtml(r.url)}">${this.escapeHtml(r.url)}</span>
                            <span style="font-weight: bold; color: var(--${probColor}-color); margin-left: 1rem;">${(prob * 100).toFixed(0)}%</span>
                        </div>
                    `;
                }).join('');
            }
        } catch (error) {
            console.error('Erreur batch prediction:', error);
            if (resultsContainer) {
                resultsContainer.innerHTML = `<div class="error" style="color: var(--danger-color);">Erreur: ${this.escapeHtml(error.message)}</div>`;
            }
        }
    }

    // === Recommendations ===

    async loadRecommendations() {
        try {
            const data = await this.apiGet('/api/ai/recommendations');
            this.recommendations = data.recommendations || [];
        } catch (error) {
            console.error('Erreur chargement recommandations:', error);
            this.recommendations = [];
        }
    }

    renderRecommendations() {
        if (this.recommendations.length === 0) {
            return '<div class="empty-state">Aucune recommandation disponible</div>';
        }

        return this.recommendations.map(rec => `
            <div style="padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; border-left: 4px solid ${rec.priority === 'high' ? 'var(--danger-color)' : rec.priority === 'medium' ? 'var(--warning-color)' : 'var(--info-color)'};">
                <div style="font-weight: 500;">${this.escapeHtml(rec.title || rec.message)}</div>
                ${rec.description ? `<div style="font-size: 0.85rem; color: var(--text-secondary); margin-top: 0.25rem;">${this.escapeHtml(rec.description)}</div>` : ''}
                ${rec.action ? `
                    <button class="btn btn-sm btn-primary" style="margin-top: 0.5rem;" onclick="window.aimlSection.getConfigRecommendation('${this.escapeHtml(rec.id)}')">
                        ⚡ Appliquer
                    </button>
                ` : ''}
            </div>
        `).join('');
    }

    async getConfigRecommendation(recId) {
        try {
            const data = await this.apiPost(`/api/ai/recommendations/${recId}/apply`);
            this.showSuccess('Recommandation appliquée');
            await this.loadRecommendations();
            const container = this.$('#recommendations-container');
            if (container) container.innerHTML = this.renderRecommendations();
        } catch (error) {
            console.error('Erreur application recommandation:', error);
            this.showToastError('Erreur lors de l\'application');
        }
    }

    // === Anomalies ===

    async loadAnomalies() {
        try {
            const data = await this.apiGet('/api/ai/anomalies');
            this.anomalies = data.anomalies || [];
        } catch (error) {
            console.error('Erreur chargement anomalies:', error);
            this.anomalies = [];
        }
    }

    renderAnomalies() {
        if (this.anomalies.length === 0) {
            return '<div class="empty-state" style="text-align: center; color: var(--success-color);">✅ Aucune anomalie détectée</div>';
        }

        return this.anomalies.map(anomaly => `
            <div style="padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; border-left: 4px solid var(--danger-color);">
                <div style="display: flex; justify-content: space-between; align-items: start;">
                    <div>
                        <div style="font-weight: 500;">🚨 ${this.escapeHtml(anomaly.type || 'Anomalie')}</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">${this.escapeHtml(anomaly.description || anomaly.message)}</div>
                    </div>
                    <span style="font-size: 0.75rem; color: var(--text-secondary);">${anomaly.timestamp ? this.timeAgo(anomaly.timestamp) : ''}</span>
                </div>
            </div>
        `).join('');
    }

    // === Patterns ===

    async loadPatterns() {
        try {
            const data = await this.apiGet('/api/ai/patterns');
            this.patterns = data.patterns || [];
        } catch (error) {
            console.error('Erreur chargement patterns:', error);
            this.patterns = [];
        }
    }

    renderPatterns() {
        if (this.patterns.length === 0) {
            return '<div class="empty-state">Aucun pattern détecté</div>';
        }

        return this.patterns.map(pattern => `
            <div style="padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 500;">📊 ${this.escapeHtml(pattern.name || pattern.type)}</div>
                    <span style="font-size: 0.85rem; color: var(--primary-color);">${pattern.occurrences || 0} occurrences</span>
                </div>
                ${pattern.description ? `<div style="font-size: 0.85rem; color: var(--text-secondary); margin-top: 0.25rem;">${this.escapeHtml(pattern.description)}</div>` : ''}
            </div>
        `).join('');
    }

    // === Training ===

    async trainModel() {
        try {
            const statusContainer = this.$('#training-status');
            if (statusContainer) {
                statusContainer.innerHTML = '<div style="text-align: center;"><div style="font-size: 2rem;">⏳</div><div>Démarrage de l\'entraînement...</div></div>';
            }

            const data = await this.apiPost('/api/ai/model/train');
            
            this.showSuccess('Entraînement lancé');
            
            // Poll for status
            const pollInterval = setInterval(async () => {
                await this.loadModelStatus();
                if (statusContainer) {
                    statusContainer.innerHTML = this.renderTrainingStatus();
                }
                
                if (!this.modelStatus?.training_in_progress) {
                    clearInterval(pollInterval);
                    const modelStatusContainer = this.$('#model-status');
                    if (modelStatusContainer) {
                        modelStatusContainer.innerHTML = this.renderModelStatus();
                    }
                    this.showSuccess('Entraînement terminé');
                }
            }, 2000);
        } catch (error) {
            console.error('Erreur entraînement:', error);
            this.showToastError('Erreur lors de l\'entraînement');
        }
    }

    // === History ===

    renderHistory() {
        if (this.predictionHistory.length === 0) {
            return '<div class="empty-state">Aucune prédiction encore</div>';
        }

        return this.predictionHistory.slice(0, 10).map(p => {
            const probColor = p.probability >= 0.7 ? 'success' : p.probability >= 0.4 ? 'warning' : 'danger';
            return `
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; margin-bottom: 0.25rem; font-size: 0.85rem;">
                    <div style="flex: 1; overflow: hidden;">
                        <div style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${this.escapeHtml(p.url)}">${this.escapeHtml(p.url)}</div>
                        <div style="color: var(--text-secondary); font-size: 0.75rem;">${this.timeAgo(p.timestamp)}</div>
                    </div>
                    <span style="font-weight: bold; color: var(--${probColor}-color); margin-left: 0.5rem;">${(p.probability * 100).toFixed(0)}%</span>
                </div>
            `;
        }).join('');
    }

    clearHistory() {
        if (!confirm('Effacer l\'historique des prédictions ?')) return;
        this.predictionHistory = [];
        this.savePredictionHistory();
        const container = this.$('#prediction-history');
        if (container) container.innerHTML = this.renderHistory();
        this.showSuccess('Historique effacé');
    }

    exportHistory() {
        const blob = new Blob([JSON.stringify(this.predictionHistory, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `ai-predictions-${new Date().toISOString().split('T')[0]}.json`;
        a.click();
        URL.revokeObjectURL(url);
        this.showSuccess('Historique exporté');
    }

    // === Chatbot ===

    async sendChat() {
        const input = this.$('#chat-input');
        const message = input?.value.trim();
        if (!message) return;

        input.value = '';
        this.addChatMessage(message, 'user');

        try {
            const data = await this.apiPost('/api/ai/chat', { message });
            const response = data.response || data.message || 'Je n\'ai pas compris votre question.';
            this.addChatMessage(response, 'bot');
        } catch (error) {
            console.error('Erreur chat:', error);
            this.addChatMessage('Désolé, une erreur est survenue. Réessayez plus tard.', 'bot');
        }
    }

    quickChat(question) {
        const input = this.$('#chat-input');
        if (input) {
            input.value = question;
            this.sendChat();
        }
    }

    addChatMessage(message, sender) {
        const container = this.$('#chat-messages');
        if (!container) return;

        const msgDiv = document.createElement('div');
        msgDiv.className = `chat-message ${sender}`;
        msgDiv.style.cssText = `
            margin-bottom: 0.75rem;
            padding: 0.75rem;
            border-radius: ${sender === 'user' ? '12px 12px 0 12px' : '12px 12px 12px 0'};
            max-width: 80%;
            ${sender === 'user' ? 'margin-left: auto; background: var(--bg-secondary);' : 'background: var(--primary-color); color: white;'}
        `;
        msgDiv.innerHTML = this.formatChatMessage(message);

        container.appendChild(msgDiv);
        container.scrollTop = container.scrollHeight;

        this.chatHistory.push({ sender, message, timestamp: new Date().toISOString() });
    }

    formatChatMessage(message) {
        return this.escapeHtml(message)
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\n/g, '<br>');
    }

    clearChat() {
        const container = this.$('#chat-messages');
        if (container) {
            container.innerHTML = `
                <div class="chat-message bot" style="margin-bottom: 0.75rem; padding: 0.75rem; background: var(--primary-color); color: white; border-radius: 12px 12px 12px 0; max-width: 80%;">
                    👋 Bonjour ! Je suis votre assistant IA. Posez-moi des questions sur vos checkouts, configurations ou optimisations.
                </div>
            `;
        }
        this.chatHistory = [];
    }

    onDestroy() {
        window.aimlSection = null;
    }
}

window.AIMLSection = AIMLSection;
