/**
 * Scheduler Section - Dashboard Integration
 * Planification et gestion des tâches automatisées
 */

export class SchedulerSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.tasks = [];
        this.history = [];
        this.refreshInterval = null;
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadTasks();
        await this.loadHistory();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="scheduler-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📅 Planificateur de Tâches</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-task-btn">
                                <i class="icon-plus"></i> Nouvelle Tâche
                            </button>
                            <button class="btn-secondary" id="toggle-scheduler">
                                <i class="icon-power"></i> <span id="scheduler-status">Désactivé</span>
                            </button>
                        </div>
                    </div>

                    <!-- Stats Overview -->
                    <div class="scheduler-stats">
                        <div class="stat-card">
                            <div class="stat-label">Tâches Actives</div>
                            <div class="stat-value" id="active-tasks">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Exécutées Aujourd'hui</div>
                            <div class="stat-value" id="executed-today">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Prochaine Exécution</div>
                            <div class="stat-value" id="next-execution">--:--</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Taux de Réussite</div>
                            <div class="stat-value" id="success-rate">--%</div>
                        </div>
                    </div>

                    <!-- Tasks List -->
                    <div class="tasks-panel">
                        <div class="subsection-header">
                            <h4>📋 Tâches Planifiées</h4>
                            <div class="filter-group">
                                <select id="tasks-filter">
                                    <option value="all">Toutes</option>
                                    <option value="active">Actives</option>
                                    <option value="paused">En pause</option>
                                    <option value="recurring">Récurrentes</option>
                                </select>
                            </div>
                        </div>
                        <div class="tasks-list" id="tasks-list">
                            <div class="loading">Chargement des tâches...</div>
                        </div>
                    </div>

                    <!-- Task Editor Modal -->
                    <div id="task-modal" class="modal hidden">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4 id="modal-title">Nouvelle Tâche</h4>
                                <button class="modal-close" id="close-modal">&times;</button>
                            </div>
                            <form id="task-form">
                                <div class="form-group">
                                    <label>Nom de la tâche</label>
                                    <input type="text" name="name" required placeholder="Ex: Checkout quotidien">
                                </div>

                                <div class="form-group">
                                    <label>Type d'action</label>
                                    <select name="action_type" required>
                                        <option value="checkout">Checkout</option>
                                        <option value="scrape">Scraping</option>
                                        <option value="arbitrage">Arbitrage</option>
                                        <option value="backup">Backup</option>
                                        <option value="custom">Script personnalisé</option>
                                    </select>
                                </div>

                                <div class="form-group">
                                    <label>Site Configuration</label>
                                    <select name="site_config" id="site-config-select">
                                        <option value="">Aucune (optionnel)</option>
                                    </select>
                                </div>

                                <div class="form-group">
                                    <label>Type de planification</label>
                                    <select name="schedule_type" id="schedule-type">
                                        <option value="once">Une seule fois</option>
                                        <option value="interval">Intervalle</option>
                                        <option value="cron">Cron expression</option>
                                        <option value="daily">Quotidien</option>
                                        <option value="weekly">Hebdomadaire</option>
                                    </select>
                                </div>

                                <div class="form-group schedule-once">
                                    <label>Date et heure</label>
                                    <input type="datetime-local" name="run_at">
                                </div>

                                <div class="form-group schedule-interval hidden">
                                    <label>Intervalle (minutes)</label>
                                    <input type="number" name="interval" value="60" min="1">
                                </div>

                                <div class="form-group schedule-cron hidden">
                                    <label>Expression Cron</label>
                                    <input type="text" name="cron" placeholder="0 */6 * * *">
                                    <small>Format: minute hour day month weekday</small>
                                </div>

                                <div class="form-group schedule-daily hidden">
                                    <label>Heure d'exécution</label>
                                    <input type="time" name="time_daily" value="09:00">
                                </div>

                                <div class="form-group schedule-weekly hidden">
                                    <label>Jours</label>
                                    <div class="weekdays-selector">
                                        <label><input type="checkbox" name="days" value="1"> Lun</label>
                                        <label><input type="checkbox" name="days" value="2"> Mar</label>
                                        <label><input type="checkbox" name="days" value="3"> Mer</label>
                                        <label><input type="checkbox" name="days" value="4"> Jeu</label>
                                        <label><input type="checkbox" name="days" value="5"> Ven</label>
                                        <label><input type="checkbox" name="days" value="6"> Sam</label>
                                        <label><input type="checkbox" name="days" value="0"> Dim</label>
                                    </div>
                                    <label>Heure</label>
                                    <input type="time" name="time_weekly" value="09:00">
                                </div>

                                <div class="form-group">
                                    <label>Paramètres supplémentaires (JSON)</label>
                                    <textarea name="params" rows="3" placeholder='{"product_url": "..."}'></textarea>
                                </div>

                                <div class="form-group">
                                    <label>
                                        <input type="checkbox" name="active" checked>
                                        Activer immédiatement
                                    </label>
                                </div>

                                <div class="form-group">
                                    <label>
                                        <input type="checkbox" name="notify_on_complete">
                                        Notification à la fin
                                    </label>
                                </div>

                                <div class="modal-actions">
                                    <button type="button" class="btn-secondary" id="cancel-task">Annuler</button>
                                    <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                                </div>
                            </form>
                        </div>
                    </div>

                    <!-- Execution History -->
                    <div class="history-panel">
                        <div class="subsection-header">
                            <h4>📜 Historique d'Exécution</h4>
                            <button class="btn-secondary" id="refresh-history">🔄</button>
                        </div>
                        <div class="history-list" id="history-list">
                            <div class="loading">Chargement de l'historique...</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/scheduler/config');
            const data = await response.json();
            this.config = data.config || {};
            this.updateSchedulerStatus();
        } catch (error) {
            console.error('Erreur chargement config scheduler:', error);
        }
    }

    updateSchedulerStatus() {
        const status = document.getElementById('scheduler-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadTasks() {
        try {
            const response = await fetch('/api/scheduler/tasks');
            const data = await response.json();
            this.tasks = data.tasks || [];
            this.renderTasks();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement tâches:', error);
        }
    }

    renderTasks() {
        const list = document.getElementById('tasks-list');
        const filter = document.getElementById('tasks-filter')?.value || 'all';

        let filteredTasks = this.tasks;
        if (filter === 'active') {
            filteredTasks = this.tasks.filter(t => t.active && !t.paused);
        } else if (filter === 'paused') {
            filteredTasks = this.tasks.filter(t => t.paused);
        } else if (filter === 'recurring') {
            filteredTasks = this.tasks.filter(t => t.schedule_type !== 'once');
        }

        if (filteredTasks.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune tâche planifiée</div>';
            return;
        }

        list.innerHTML = filteredTasks.map(task => `
            <div class="task-card ${task.active ? 'active' : 'inactive'} ${task.paused ? 'paused' : ''}" data-task-id="${task.id}">
                <div class="task-header">
                    <div class="task-info">
                        <div class="task-name">${task.name}</div>
                        <div class="task-type">${this.getActionTypeLabel(task.action_type)}</div>
                    </div>
                    <div class="task-status">
                        <span class="status-badge ${task.active ? 'active' : 'inactive'}">
                            ${task.paused ? '⏸️ En pause' : task.active ? '✅ Actif' : '⏹️ Inactif'}
                        </span>
                    </div>
                </div>
                <div class="task-schedule">
                    <div class="schedule-info">
                        <span class="schedule-icon">🕐</span>
                        <span class="schedule-text">${this.formatSchedule(task)}</span>
                    </div>
                    <div class="next-run">
                        Prochaine: ${task.next_run ? new Date(task.next_run).toLocaleString('fr-FR') : 'Non planifiée'}
                    </div>
                </div>
                <div class="task-stats">
                    <span class="run-count">Exécutions: ${task.run_count || 0}</span>
                    <span class="last-run">Dernière: ${task.last_run ? new Date(task.last_run).toLocaleString('fr-FR') : 'Jamais'}</span>
                </div>
                <div class="task-actions">
                    <button class="btn-secondary btn-sm" data-action="edit">✏️ Modifier</button>
                    <button class="btn-secondary btn-sm" data-action="${task.paused ? 'resume' : 'pause'}">
                        ${task.paused ? '▶️ Reprendre' : '⏸️ Pause'}
                    </button>
                    <button class="btn-success btn-sm" data-action="run-now">🚀 Exécuter</button>
                    <button class="btn-danger btn-sm" data-action="delete">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    getActionTypeLabel(type) {
        const labels = {
            'checkout': '🛒 Checkout',
            'scrape': '🕷️ Scraping',
            'arbitrage': '💰 Arbitrage',
            'backup': '💾 Backup',
            'custom': '📜 Script personnalisé'
        };
        return labels[type] || type;
    }

    formatSchedule(task) {
        switch (task.schedule_type) {
            case 'once':
                return `Une fois le ${new Date(task.run_at).toLocaleString('fr-FR')}`;
            case 'interval':
                return `Toutes les ${task.interval} minutes`;
            case 'cron':
                return `Cron: ${task.cron}`;
            case 'daily':
                return `Quotidien à ${task.time_daily}`;
            case 'weekly':
                return `Hebdomadaire: ${task.days?.map(d => ['Dim', 'Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam'][d]).join(', ')} à ${task.time_weekly}`;
            default:
                return 'Planification inconnue';
        }
    }

    updateStats() {
        const activeTasks = this.tasks.filter(t => t.active && !t.paused).length;
        document.getElementById('active-tasks').textContent = activeTasks;

        const executedToday = this.history.filter(h => {
            const today = new Date().toDateString();
            return new Date(h.executed_at).toDateString() === today;
        }).length;
        document.getElementById('executed-today').textContent = executedToday;

        // Next execution
        const nextRuns = this.tasks
            .filter(t => t.next_run && t.active)
            .map(t => new Date(t.next_run))
            .sort((a, b) => a - b);
        
        if (nextRuns.length > 0) {
            document.getElementById('next-execution').textContent = 
                nextRuns[0].toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
        }

        // Success rate
        const total = this.history.length;
        const success = this.history.filter(h => h.status === 'success').length;
        const rate = total > 0 ? Math.round((success / total) * 100) : 0;
        document.getElementById('success-rate').textContent = rate + '%';
    }

    async loadHistory() {
        try {
            const response = await fetch('/api/scheduler/history?limit=50');
            const data = await response.json();
            this.history = data.history || [];
            this.renderHistory();
        } catch (error) {
            console.error('Erreur chargement historique:', error);
        }
    }

    renderHistory() {
        const list = document.getElementById('history-list');

        if (this.history.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune exécution dans l\'historique</div>';
            return;
        }

        list.innerHTML = this.history.map(entry => `
            <div class="history-entry ${entry.status}">
                <div class="entry-icon">
                    ${entry.status === 'success' ? '✅' : entry.status === 'failed' ? '❌' : '⏳'}
                </div>
                <div class="entry-content">
                    <div class="entry-task">${entry.task_name}</div>
                    <div class="entry-time">${new Date(entry.executed_at).toLocaleString('fr-FR')}</div>
                    ${entry.error ? `<div class="entry-error">${entry.error}</div>` : ''}
                </div>
                <div class="entry-duration">
                    ${entry.duration ? (entry.duration / 1000).toFixed(1) + 's' : '--'}
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Add new task
        document.getElementById('add-task-btn')?.addEventListener('click', () => {
            this.showModal();
        });

        // Toggle scheduler
        document.getElementById('toggle-scheduler')?.addEventListener('click', () => {
            this.toggleScheduler();
        });

        // Close modal
        document.getElementById('close-modal')?.addEventListener('click', () => {
            this.hideModal();
        });

        document.getElementById('cancel-task')?.addEventListener('click', () => {
            this.hideModal();
        });

        // Schedule type change
        document.getElementById('schedule-type')?.addEventListener('change', (e) => {
            this.updateScheduleFields(e.target.value);
        });

        // Tasks filter
        document.getElementById('tasks-filter')?.addEventListener('change', () => {
            this.renderTasks();
        });

        // Refresh history
        document.getElementById('refresh-history')?.addEventListener('click', () => {
            this.loadHistory();
        });

        // Task form submission
        document.getElementById('task-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveTask();
        });

        // Task actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (action) {
                const card = action.closest('.task-card');
                const taskId = card?.dataset.taskId;
                
                switch (action.dataset.action) {
                    case 'edit':
                        this.editTask(taskId);
                        break;
                    case 'pause':
                        this.pauseTask(taskId);
                        break;
                    case 'resume':
                        this.resumeTask(taskId);
                        break;
                    case 'run-now':
                        this.runTaskNow(taskId);
                        break;
                    case 'delete':
                        this.deleteTask(taskId);
                        break;
                }
            }
        });

        // Load site configs for dropdown
        this.loadSiteConfigs();
    }

    async loadSiteConfigs() {
        try {
            const response = await fetch('/api/sites');
            const data = await response.json();
            const select = document.getElementById('site-config-select');
            
            (data.sites || []).forEach(site => {
                const option = document.createElement('option');
                option.value = site;
                option.textContent = site;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Erreur chargement sites:', error);
        }
    }

    updateScheduleFields(type) {
        const fields = ['once', 'interval', 'cron', 'daily', 'weekly'];
        fields.forEach(f => {
            const el = this.container.querySelector(`.schedule-${f}`);
            if (el) {
                el.classList.toggle('hidden', f !== type);
            }
        });
    }

    showModal(task = null) {
        const modal = document.getElementById('task-modal');
        const form = document.getElementById('task-form');
        const title = document.getElementById('modal-title');

        form.reset();
        
        if (task) {
            title.textContent = 'Modifier la Tâche';
            form.dataset.taskId = task.id;
            
            // Populate form with task data
            Object.keys(task).forEach(key => {
                const field = form.elements[key];
                if (field) {
                    if (field.type === 'checkbox') {
                        field.checked = task[key];
                    } else {
                        field.value = task[key];
                    }
                }
            });

            this.updateScheduleFields(task.schedule_type);
        } else {
            title.textContent = 'Nouvelle Tâche';
            delete form.dataset.taskId;
        }

        modal.classList.remove('hidden');
    }

    hideModal() {
        document.getElementById('task-modal').classList.add('hidden');
    }

    async saveTask() {
        const form = document.getElementById('task-form');
        const formData = new FormData(form);
        const taskId = form.dataset.taskId;

        const task = Object.fromEntries(formData);
        
        // Handle checkbox
        task.active = form.elements.active.checked;
        task.notify_on_complete = form.elements.notify_on_complete.checked;

        // Handle weekdays for weekly schedule
        if (task.schedule_type === 'weekly') {
            const dayCheckboxes = form.querySelectorAll('input[name="days"]:checked');
            task.days = Array.from(dayCheckboxes).map(cb => parseInt(cb.value));
        }

        // Parse params JSON
        if (task.params) {
            try {
                task.params = JSON.parse(task.params);
            } catch (e) {
                this.showToast('Paramètres JSON invalides', 'error');
                return;
            }
        }

        try {
            const url = taskId ? `/api/scheduler/tasks/${taskId}` : '/api/scheduler/tasks';
            const method = taskId ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(task)
            });

            if (response.ok) {
                this.hideModal();
                await this.loadTasks();
                this.showToast(taskId ? 'Tâche modifiée' : 'Tâche créée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde tâche:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async editTask(taskId) {
        const task = this.tasks.find(t => t.id === taskId);
        if (task) {
            this.showModal(task);
        }
    }

    async pauseTask(taskId) {
        await this.updateTaskStatus(taskId, { paused: true });
    }

    async resumeTask(taskId) {
        await this.updateTaskStatus(taskId, { paused: false });
    }

    async updateTaskStatus(taskId, update) {
        try {
            const response = await fetch(`/api/scheduler/tasks/${taskId}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(update)
            });

            if (response.ok) {
                await this.loadTasks();
                this.showToast('Tâche mise à jour', 'success');
            }
        } catch (error) {
            console.error('Erreur mise à jour tâche:', error);
        }
    }

    async runTaskNow(taskId) {
        if (!confirm('Exécuter cette tâche maintenant ?')) return;

        try {
            const response = await fetch(`/api/scheduler/tasks/${taskId}/run`, {
                method: 'POST'
            });

            if (response.ok) {
                this.showToast('Tâche lancée', 'success');
                setTimeout(() => this.loadHistory(), 2000);
            }
        } catch (error) {
            console.error('Erreur exécution tâche:', error);
            this.showToast('Erreur exécution', 'error');
        }
    }

    async deleteTask(taskId) {
        if (!confirm('Supprimer cette tâche ?')) return;

        try {
            const response = await fetch(`/api/scheduler/tasks/${taskId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                await this.loadTasks();
                this.showToast('Tâche supprimée', 'success');
            }
        } catch (error) {
            console.error('Erreur suppression tâche:', error);
        }
    }

    async toggleScheduler() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/scheduler/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateSchedulerStatus();
                this.showToast(`Scheduler ${isActive ? 'désactivé' : 'activé'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle scheduler:', error);
        }
    }

    startAutoRefresh() {
        this.refreshInterval = setInterval(() => {
            this.loadTasks();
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

window.SchedulerSection = SchedulerSection;
