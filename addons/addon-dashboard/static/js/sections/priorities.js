/**
 * Priorities Section - Dashboard Integration
 * Gestion des priorités de checkout
 * 
 * @extends SectionBase
 */

class PrioritiesSection extends SectionBase {
    constructor(container) {
        super(container, 'priorities', {
            autoRefresh: false
        });
        
        this.priorities = [];
        this.rules = [];
        
        window.prioritiesSection = this;
    }

    async loadData() {
        await Promise.all([
            this.loadPriorities(),
            this.loadRules()
        ]);
    }

    async loadPriorities() {
        try {
            const data = await this.apiGet('/api/priorities');
            this.priorities = data.priorities || this.getDefaultPriorities();
        } catch (error) {
            this.priorities = this.getDefaultPriorities();
        }
    }

    async loadRules() {
        try {
            const data = await this.apiGet('/api/priorities/rules');
            this.rules = data.rules || [];
        } catch (error) {
            this.rules = [];
        }
    }

    getDefaultPriorities() {
        return [
            { level: 1, name: 'Critique', color: '#ef4444', icon: '🔴', boost: 100 },
            { level: 2, name: 'Haute', color: '#f59e0b', icon: '🟠', boost: 50 },
            { level: 3, name: 'Normale', color: '#3b82f6', icon: '🔵', boost: 0 },
            { level: 4, name: 'Basse', color: '#6b7280', icon: '⚪', boost: -25 }
        ];
    }

    render() {
        const html = `
            <div class="priorities-section">
                <div class="section-header-bar">
                    <h3>🏆 Gestion des Priorités</h3>
                    <p class="text-muted">Définissez l'ordre d'exécution de vos checkouts</p>
                </div>

                <!-- Niveaux de priorité -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">📊 Niveaux de Priorité</div>
                    </div>
                    <div class="card-body">
                        <div class="priority-levels">
                            ${this.priorities.map(p => `
                                <div class="priority-level" style="--priority-color: ${p.color}">
                                    <span class="priority-icon">${p.icon}</span>
                                    <div class="priority-info">
                                        <span class="priority-name">${p.name}</span>
                                        <span class="priority-boost">${p.boost >= 0 ? '+' : ''}${p.boost}% vitesse</span>
                                    </div>
                                    <span class="priority-badge">P${p.level}</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>

                <!-- Règles automatiques -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">⚡ Règles Automatiques</div>
                        <button class="btn btn-sm btn-primary" onclick="prioritiesSection.addRule()">
                            ➕ Ajouter
                        </button>
                    </div>
                    <div class="card-body">
                        ${this.renderRules()}
                    </div>
                </div>

                <!-- Configuration -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚙️ Configuration</div>
                    </div>
                    <div class="card-body">
                        <div class="form-row">
                            <div class="form-group">
                                <label class="toggle-label">
                                    <input type="checkbox" id="priority-auto-boost" checked>
                                    <span>Boost automatique pour les drops</span>
                                </label>
                            </div>
                            <div class="form-group">
                                <label class="toggle-label">
                                    <input type="checkbox" id="priority-vip-first" checked>
                                    <span>Profils VIP en priorité</span>
                                </label>
                            </div>
                            <div class="form-group">
                                <label class="toggle-label">
                                    <input type="checkbox" id="priority-retry-boost">
                                    <span>Booster les retries</span>
                                </label>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        this.container.innerHTML = html;
    }

    renderRules() {
        if (this.rules.length === 0) {
            return `
                <div class="empty-state small">
                    <span class="empty-icon">📋</span>
                    <p>Aucune règle configurée</p>
                </div>
            `;
        }

        return `
            <div class="rules-list">
                ${this.rules.map((rule, idx) => `
                    <div class="rule-item">
                        <div class="rule-condition">
                            <span class="rule-if">SI</span>
                            <span class="rule-field">${rule.field}</span>
                            <span class="rule-operator">${rule.operator}</span>
                            <span class="rule-value">"${rule.value}"</span>
                        </div>
                        <div class="rule-action">
                            <span class="rule-then">→</span>
                            <span class="rule-priority">Priorité ${rule.priority}</span>
                        </div>
                        <button class="btn btn-sm btn-danger" onclick="prioritiesSection.deleteRule(${idx})">🗑️</button>
                    </div>
                `).join('')}
            </div>
        `;
    }

    addRule() {
        // Demander les paramètres de la règle avec des prompts simples
        const field = prompt('Champ à vérifier:', 'site');
        if (!field) return;
        
        const operator = prompt('Opérateur (==, !=, contains):', '==');
        if (!operator) return;
        
        const value = prompt('Valeur:', '');
        if (!value) return;
        
        const priority = parseInt(prompt('Priorité (1-100):', '50'));
        if (isNaN(priority)) return;
        
        this.rules.push({ field, operator, value, priority });
        this.render();
        this.showToast('Règle ajoutée', 'success');
    }

    deleteRule(idx) {
        this.rules.splice(idx, 1);
        this.render();
        this.showToast('Règle supprimée', 'success');
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('priorities', PrioritiesSection);
}
