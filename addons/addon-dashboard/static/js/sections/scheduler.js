/**
 * Scheduler Section - Dashboard Integration
 * Planification et gestion des tâches automatisées
 * 
 * @extends SectionBase
 */

class SchedulerSection extends SectionBase {
    constructor(container) {
        super(container, 'scheduler', {
            autoRefresh: true,
            refreshInterval: 30000
        });
        
        this.config = {};
        this.tasks = [];
        this.history = [];
        this.queue = [];
        this.waits = [];
        this.liveActive = false;
        this.liveInterval = null;
        
        window.schedulerSection = this;
    }

    async loadData() {
        await Promise.all([
            this.loadConfig(),
            this.loadTasks(),
            this.loadHistory(),
            this.loadQueue(),
            this.loadWaitMonitor()
        ]);
    }

    renderContent() {
        return `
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

                    <!-- Visual Queue -->
                    <div class="queue-panel" style="margin-top: 1.5rem;">
                        <div class="subsection-header">
                            <h4>📋 File d'attente visuelle</h4>
                            <div class="header-actions">
                                <button class="btn-secondary btn-sm" id="batch-checkout-btn">
                                    🚀 Batch Checkout
                                </button>
                                <button class="btn-secondary btn-sm" id="refresh-queue-btn">🔄</button>
                            </div>
                        </div>
                        <div id="queue-stats" style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.5rem; margin-bottom: 1rem;">
                            <div style="text-align: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <div style="font-size: 1.5rem; font-weight: bold;" id="scheduler-queue-total">0</div>
                                <div style="font-size: 0.8rem; color: var(--text-secondary);">En queue</div>
                            </div>
                            <div style="text-align: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <div style="font-size: 1.5rem; font-weight: bold;" id="scheduler-queue-running">0</div>
                                <div style="font-size: 0.8rem; color: var(--text-secondary);">En cours</div>
                            </div>
                            <div style="text-align: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <div style="font-size: 1.5rem; font-weight: bold;" id="scheduler-queue-avg-wait">--</div>
                                <div style="font-size: 0.8rem; color: var(--text-secondary);">Attente moy.</div>
                            </div>
                            <div style="text-align: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                                <div style="font-size: 1.5rem; font-weight: bold;" id="scheduler-queue-throughput">--</div>
                                <div style="font-size: 0.8rem; color: var(--text-secondary);">Débit/h</div>
                            </div>
                        </div>
                        <div id="visual-queue" style="min-height: 100px; border: 1px dashed var(--border-color); border-radius: 8px; padding: 1rem;">
                            <div class="empty-state">Aucun élément en queue</div>
                        </div>
                    </div>

                    <!-- Live View Monitor -->
                    <div class="live-panel" style="margin-top: 1.5rem;">
                        <div class="subsection-header">
                            <h4>👁️ Monitoring Live</h4>
                            <div class="header-actions">
                                <button class="btn-secondary btn-sm" id="toggle-live-view">
                                    <span id="live-status">⚪</span> Connecter
                                </button>
                            </div>
                        </div>
                        <div id="live-view-container" style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                            <div style="background: #000; border-radius: 8px; min-height: 200px; display: flex; align-items: center; justify-content: center; color: #fff;">
                                <div id="live-preview" style="text-align: center;">
                                    <div style="font-size: 3rem; opacity: 0.3;">📷</div>
                                    <div style="margin-top: 0.5rem; color: var(--text-secondary);">Aucun aperçu disponible</div>
                                </div>
                            </div>
                            <div id="live-timeline" style="max-height: 200px; overflow-y: auto;">
                                <div style="padding: 0.5rem; color: var(--text-secondary);">Étapes du checkout en temps réel...</div>
                            </div>
                        </div>
                    </div>

                    <!-- Pre-purchase Wait Monitor -->
                    <div class="wait-monitor-panel" style="margin-top: 1.5rem;">
                        <div class="subsection-header">
                            <h4>⏳ Pre-Purchase Wait Monitor</h4>
                        </div>
                        <div id="wait-monitor" style="display: grid; gap: 0.5rem;">
                            <div class="empty-state">Aucune attente active</div>
                        </div>
                    </div>

                    <!-- Batch Checkout Modal -->
                    <div id="batch-modal" class="modal hidden">
                        <div class="modal-content" style="max-width: 600px;">
                            <div class="modal-header">
                                <h4>🚀 Batch Checkout</h4>
                                <button class="modal-close" onclick="document.getElementById('batch-modal').classList.add('hidden')">&times;</button>
                            </div>
                            <div class="modal-body">
                                <div class="form-group">
                                    <label>Nombre de checkouts en parallèle</label>
                                    <input type="number" id="batch-parallel" class="form-control" value="3" min="1" max="10">
                                </div>
                                <div class="form-group">
                                    <label>URLs (une par ligne)</label>
                                    <textarea id="batch-urls" class="form-control" rows="5" placeholder="https://example.com/product1&#10;https://example.com/product2"></textarea>
                                </div>
                                <div class="form-group">
                                    <label>Priorité</label>
                                    <select id="batch-priority" class="form-control">
                                        <option value="low">🔵 Basse</option>
                                        <option value="normal" selected>⚪ Normale</option>
                                        <option value="high">🟠 Haute</option>
                                        <option value="critical">🔴 Critique</option>
                                    </select>
                                </div>
                            </div>
                            <div class="modal-footer">
                                <button class="btn-secondary" onclick="document.getElementById('batch-modal').classList.add('hidden')">Annuler</button>
                                <button class="btn-primary" onclick="window.schedulerSection.runBatchCheckout()">🚀 Lancer</button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/scheduler/config');
            this.config = data.config || {};
            this.updateSchedulerStatus();
        } catch (error) {
            console.error('Erreur chargement config scheduler:', error);
        }
    }

    updateSchedulerStatus() {
        const status = this.$('#scheduler-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadTasks() {
        try {
            const data = await this.apiGet('/api/scheduler/tasks');
            this.tasks = data.tasks || [];
            this.renderTasks();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement tâches:', error);
        }
    }

    renderTasks() {
        const list = this.$('#tasks-list');
        const filter = this.$('#tasks-filter')?.value || 'all';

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
                        <div class="task-name">${this.escapeHtml(task.name)}</div>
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
                        Prochaine: ${task.next_run ? this.formatDate(task.next_run) : 'Non planifiée'}
                    </div>
                </div>
                <div class="task-stats">
                    <span class="run-count">Exécutions: ${task.run_count || 0}</span>
                    <span class="last-run">Dernière: ${task.last_run ? this.formatDate(task.last_run) : 'Jamais'}</span>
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
                return `Une fois le ${task.run_at ? this.formatDate(task.run_at) : 'N/A'}`;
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
        const activeTasksEl = this.$('#active-tasks');
        if (activeTasksEl) activeTasksEl.textContent = activeTasks;

        const executedToday = this.history.filter(h => {
            const today = new Date().toDateString();
            return new Date(h.executed_at).toDateString() === today;
        }).length;
        const executedTodayEl = this.$('#executed-today');
        if (executedTodayEl) executedTodayEl.textContent = executedToday;

        // Next execution
        const nextRuns = this.tasks
            .filter(t => t.next_run && t.active)
            .map(t => new Date(t.next_run))
            .sort((a, b) => a - b);
        
        const nextExecutionEl = this.$('#next-execution');
        if (nextRuns.length > 0 && nextExecutionEl) {
            nextExecutionEl.textContent = nextRuns[0].toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
        }

        // Success rate
        const total = this.history.length;
        const success = this.history.filter(h => h.status === 'success').length;
        const rate = total > 0 ? Math.round((success / total) * 100) : 0;
        const successRateEl = this.$('#success-rate');
        if (successRateEl) successRateEl.textContent = rate + '%';
    }

    async loadHistory() {
        try {
            const data = await this.apiGet('/api/scheduler/history?limit=50');
            this.history = data.history || [];
            this.renderHistory();
        } catch (error) {
            console.error('Erreur chargement historique:', error);
        }
    }

    renderHistory() {
        const list = this.$('#history-list');
        if (!list) return;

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
                    <div class="entry-task">${this.escapeHtml(entry.task_name)}</div>
                    <div class="entry-time">${this.formatDate(entry.executed_at)}</div>
                    ${entry.error ? `<div class="entry-error">${this.escapeHtml(entry.error)}</div>` : ''}
                </div>
                <div class="entry-duration">
                    ${entry.duration ? (entry.duration / 1000).toFixed(1) + 's' : '--'}
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Add new task
        this.$('#add-task-btn')?.addEventListener('click', () => {
            this.showModal();
        });

        // Toggle scheduler
        this.$('#toggle-scheduler')?.addEventListener('click', () => {
            this.toggleScheduler();
        });

        // Close modal
        this.$('#close-modal')?.addEventListener('click', () => {
            this.hideModal();
        });

        this.$('#cancel-task')?.addEventListener('click', () => {
            this.hideModal();
        });

        // Schedule type change
        this.$('#schedule-type')?.addEventListener('change', (e) => {
            this.updateScheduleFields(e.target.value);
        });

        // Tasks filter
        this.$('#tasks-filter')?.addEventListener('change', () => {
            this.renderTasks();
        });

        // Refresh history
        this.$('#refresh-history')?.addEventListener('click', () => {
            this.loadHistory();
        });

        // Task form submission
        this.$('#task-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveTask();
        });

        // Task actions using delegate
        this.delegate('click', '[data-action]', (e, target) => {
            const card = target.closest('.task-card');
            const taskId = card?.dataset.taskId;
            
            switch (target.dataset.action) {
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
        });

        // Batch checkout button
        this.$('#batch-checkout-btn')?.addEventListener('click', () => {
            this.openBatchModal();
        });
        
        // Refresh queue button
        this.$('#refresh-queue-btn')?.addEventListener('click', () => {
            this.loadQueue();
        });
        
        // Toggle live view
        this.$('#toggle-live-view')?.addEventListener('click', () => {
            this.toggleLiveView();
        });

        // Load site configs for dropdown
        this.loadSiteConfigs();
    }

    async loadSiteConfigs() {
        try {
            const data = await this.apiGet('/api/sites');
            const select = this.$('#site-config-select');
            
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
        const modal = this.$('#task-modal');
        const form = this.$('#task-form');
        const title = this.$('#modal-title');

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
        this.$('#task-modal').classList.add('hidden');
    }

    async saveTask() {
        const form = this.$('#task-form');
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
                this.showToastError('Paramètres JSON invalides');
                return;
            }
        }

        try {
            const url = taskId ? `/api/scheduler/tasks/${taskId}` : '/api/scheduler/tasks';
            const method = taskId ? 'PUT' : 'POST';

            if (method === 'PUT') {
                await this.apiPut(url, task);
            } else {
                await this.apiPost(url, task);
            }

            this.hideModal();
            await this.loadTasks();
            this.showSuccess(taskId ? 'Tâche modifiée' : 'Tâche créée');
        } catch (error) {
            console.error('Erreur sauvegarde tâche:', error);
            this.showToastError('Erreur sauvegarde');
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
            await this.apiPost(`/api/scheduler/tasks/${taskId}`, update);
            await this.loadTasks();
            this.showSuccess('Tâche mise à jour');
        } catch (error) {
            console.error('Erreur mise à jour tâche:', error);
        }
    }

    async runTaskNow(taskId) {
        if (!confirm('Exécuter cette tâche maintenant ?')) return;

        try {
            await this.apiPost(`/api/scheduler/tasks/${taskId}/run`);
            this.showSuccess('Tâche lancée');
            setTimeout(() => this.loadHistory(), 2000);
        } catch (error) {
            console.error('Erreur exécution tâche:', error);
            this.showToastError('Erreur exécution');
        }
    }

    async deleteTask(taskId) {
        if (!confirm('Supprimer cette tâche ?')) return;

        try {
            await this.apiDelete(`/api/scheduler/tasks/${taskId}`);
            await this.loadTasks();
            this.showSuccess('Tâche supprimée');
        } catch (error) {
            console.error('Erreur suppression tâche:', error);
        }
    }

    async toggleScheduler() {
        const isActive = this.config.active;

        try {
            await this.apiPost('/api/scheduler/toggle', { active: !isActive });
            this.config.active = !isActive;
            this.updateSchedulerStatus();
            this.showSuccess(`Scheduler ${isActive ? 'désactivé' : 'activé'}`);
        } catch (error) {
            console.error('Erreur toggle scheduler:', error);
        }
    }

    // ========== VISUAL QUEUE ==========
    
    async loadQueue() {
        try {
            const data = await this.apiGet('/api/queue');
            this.queue = data.queue || [];
            this.renderQueue();
            this.updateQueueStats();
        } catch (error) {
            // Simuler une queue pour démo
            this.queue = [];
            this.renderQueue();
        }
    }
    
    renderQueue() {
        const container = this.$('#visual-queue');
        if (!container) return;
        
        if (this.queue.length === 0) {
            container.innerHTML = '<div class="empty-state">Aucun élément en queue</div>';
            return;
        }
        
        const priorityIcons = {
            'critical': '🔴',
            'high': '🟠',
            'normal': '⚪',
            'low': '🔵'
        };
        
        container.innerHTML = this.queue.map((item, idx) => `
            <div class="queue-item" draggable="true" data-queue-id="${item.id}" data-index="${idx}"
                 style="display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; cursor: move;">
                <span style="cursor: grab;">⋮⋮</span>
                <span style="font-size: 1.2rem;">${priorityIcons[item.priority] || '⚪'}</span>
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(item.name || item.url || 'Checkout #' + item.id)}</div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary);">
                        Ajouté: ${item.added_at ? this.formatDate(item.added_at) : 'N/A'}
                    </div>
                </div>
                <div style="display: flex; gap: 0.25rem;">
                    <button class="btn-sm btn-secondary" onclick="window.schedulerSection.changeQueuePriority('${item.id}', 'up')">⬆️</button>
                    <button class="btn-sm btn-secondary" onclick="window.schedulerSection.changeQueuePriority('${item.id}', 'down')">⬇️</button>
                    <button class="btn-sm btn-danger" onclick="window.schedulerSection.removeFromQueue('${item.id}')">🗑️</button>
                </div>
            </div>
        `).join('');
        
        // Setup drag & drop
        this.setupQueueDragDrop();
    }
    
    setupQueueDragDrop() {
        const container = this.$('#visual-queue');
        if (!container) return;
        
        let draggedItem = null;
        
        container.querySelectorAll('.queue-item').forEach(item => {
            item.addEventListener('dragstart', (e) => {
                draggedItem = item;
                item.style.opacity = '0.5';
            });
            
            item.addEventListener('dragend', (e) => {
                item.style.opacity = '1';
                draggedItem = null;
            });
            
            item.addEventListener('dragover', (e) => {
                e.preventDefault();
            });
            
            item.addEventListener('drop', (e) => {
                e.preventDefault();
                if (draggedItem && draggedItem !== item) {
                    const items = [...container.querySelectorAll('.queue-item')];
                    const draggedIdx = items.indexOf(draggedItem);
                    const targetIdx = items.indexOf(item);
                    
                    if (draggedIdx < targetIdx) {
                        item.parentNode.insertBefore(draggedItem, item.nextSibling);
                    } else {
                        item.parentNode.insertBefore(draggedItem, item);
                    }
                    
                    this.saveQueueOrder();
                }
            });
        });
    }
    
    async saveQueueOrder() {
        const container = this.$('#visual-queue');
        const newOrder = [...container.querySelectorAll('.queue-item')].map((el, idx) => ({
            id: el.dataset.queueId,
            position: idx
        }));
        
        try {
            await this.apiPost('/api/queue/reorder', { order: newOrder });
            this.showSuccess('Ordre de la queue mis à jour');
        } catch (error) {
            console.error('Erreur réorganisation queue:', error);
        }
    }
    
    async changeQueuePriority(itemId, direction) {
        // Trouver et déplacer l'élément
        const idx = this.queue.findIndex(q => q.id === itemId);
        if (idx === -1) return;
        
        const newIdx = direction === 'up' ? Math.max(0, idx - 1) : Math.min(this.queue.length - 1, idx + 1);
        if (newIdx === idx) return;
        
        const item = this.queue.splice(idx, 1)[0];
        this.queue.splice(newIdx, 0, item);
        
        this.renderQueue();
        await this.saveQueueOrder();
    }
    
    async removeFromQueue(itemId) {
        try {
            await this.apiDelete(`/api/queue/${itemId}`);
            this.queue = this.queue.filter(q => q.id !== itemId);
            this.renderQueue();
            this.showSuccess('Élément retiré de la queue');
        } catch (error) {
            console.error('Erreur suppression queue:', error);
        }
    }
    
    updateQueueStats() {
        const total = this.queue.length;
        const running = this.queue.filter(q => q.status === 'running').length;
        
        const totalEl = this.$('#scheduler-queue-total');
        const runningEl = this.$('#scheduler-queue-running');
        const avgWaitEl = this.$('#scheduler-queue-avg-wait');
        const throughputEl = this.$('#scheduler-queue-throughput');
        
        if (totalEl) totalEl.textContent = total;
        if (runningEl) runningEl.textContent = running;
        
        // Calculer temps d'attente moyen (simulation)
        const avgWait = total > 0 ? Math.round(total * 2.5) : 0;
        if (avgWaitEl) avgWaitEl.textContent = avgWait > 0 ? `${avgWait}min` : '--';
        
        // Calculer débit (basé sur historique)
        const recentHistory = this.history.filter(h => {
            const hourAgo = new Date(Date.now() - 3600000);
            return new Date(h.executed_at) > hourAgo;
        });
        if (throughputEl) throughputEl.textContent = recentHistory.length || '--';
    }

    // ========== BATCH CHECKOUT ==========
    
    openBatchModal() {
        this.$('#batch-modal')?.classList.remove('hidden');
    }
    
    async runBatchCheckout() {
        const parallel = parseInt(this.$('#batch-parallel')?.value || '3');
        const urlsText = this.$('#batch-urls')?.value || '';
        const priority = this.$('#batch-priority')?.value || 'normal';
        
        const urls = urlsText.split('\n').map(u => u.trim()).filter(u => u);
        
        if (urls.length === 0) {
            this.showToastError('Aucune URL spécifiée');
            return;
        }
        
        try {
            const data = await this.apiPost('/api/queue/batch', { urls, parallel, priority });
            
            if (data.success) {
                this.$('#batch-modal')?.classList.add('hidden');
                this.showSuccess(`${urls.length} checkouts ajoutés à la queue`);
                await this.loadQueue();
            }
        } catch (error) {
            console.error('Erreur batch checkout:', error);
            this.showToastError('Erreur création batch');
        }
    }

    // ========== LIVE VIEW ==========
    
    toggleLiveView() {
        this.liveActive = !this.liveActive;
        const status = this.$('#live-status');
        const btn = this.$('#toggle-live-view');
        
        if (this.liveActive) {
            if (status) status.textContent = '🟢';
            if (btn) btn.innerHTML = '<span id="live-status">🟢</span> Connecté';
            this.startLiveView();
        } else {
            if (status) status.textContent = '⚪';
            if (btn) btn.innerHTML = '<span id="live-status">⚪</span> Connecter';
            this.stopLiveView();
        }
    }
    
    startLiveView() {
        // Simuler des mises à jour live
        this.liveInterval = setInterval(() => {
            this.updateLiveView();
        }, 2000);
    }
    
    stopLiveView() {
        if (this.liveInterval) {
            clearInterval(this.liveInterval);
            this.liveInterval = null;
        }
    }
    
    updateLiveView() {
        const timeline = this.$('#live-timeline');
        if (!timeline) return;
        
        const steps = [
            { icon: '🌐', text: 'Chargement page produit', status: 'done' },
            { icon: '🛒', text: 'Ajout au panier', status: 'done' },
            { icon: '📝', text: 'Remplissage formulaire', status: 'current' },
            { icon: '💳', text: 'Paiement', status: 'pending' },
            { icon: '✅', text: 'Confirmation', status: 'pending' }
        ];
        
        timeline.innerHTML = steps.map(step => `
            <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; 
                        ${step.status === 'current' ? 'background: var(--primary-color); color: white; border-radius: 4px;' : ''}
                        ${step.status === 'pending' ? 'opacity: 0.5;' : ''}">
                <span>${step.icon}</span>
                <span>${step.text}</span>
                ${step.status === 'done' ? '<span style="margin-left: auto;">✓</span>' : ''}
                ${step.status === 'current' ? '<span style="margin-left: auto;" class="pulse">●</span>' : ''}
            </div>
        `).join('');
    }

    // ========== WAIT MONITOR ==========
    
    async loadWaitMonitor() {
        try {
            const data = await this.apiGet('/api/scheduler/waits');
            this.waits = data.waits || [];
            this.renderWaitMonitor();
        } catch (error) {
            this.waits = [];
            this.renderWaitMonitor();
        }
    }
    
    renderWaitMonitor() {
        const container = this.$('#wait-monitor');
        if (!container) return;
        
        if (!this.waits || this.waits.length === 0) {
            container.innerHTML = '<div class="empty-state">Aucune attente active</div>';
            return;
        }
        
        container.innerHTML = this.waits.map(wait => {
            const now = Date.now();
            const targetTime = new Date(wait.target_time).getTime();
            const remaining = Math.max(0, targetTime - now);
            const progress = wait.started_at 
                ? ((now - new Date(wait.started_at).getTime()) / (targetTime - new Date(wait.started_at).getTime())) * 100
                : 0;
            
            return `
                <div style="padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px;">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 0.5rem;">
                        <span style="font-weight: 500;">${this.escapeHtml(wait.name || 'Attente')}</span>
                        <span style="color: var(--text-secondary);">${this.formatRemaining(remaining)}</span>
                    </div>
                    <div style="height: 6px; background: var(--border-color); border-radius: 3px; overflow: hidden;">
                        <div style="height: 100%; width: ${Math.min(progress, 100)}%; background: var(--primary-color); transition: width 1s;"></div>
                    </div>
                    <div style="font-size: 0.8rem; color: var(--text-secondary); margin-top: 0.25rem;">
                        Cible: ${this.formatDate(wait.target_time)}
                    </div>
                </div>
            `;
        }).join('');
    }
    
    formatRemaining(ms) {
        if (ms <= 0) return 'Maintenant';
        
        const seconds = Math.floor(ms / 1000);
        const minutes = Math.floor(seconds / 60);
        const hours = Math.floor(minutes / 60);
        
        if (hours > 0) return `${hours}h ${minutes % 60}m`;
        if (minutes > 0) return `${minutes}m ${seconds % 60}s`;
        return `${seconds}s`;
    }
    
    updateWaitMonitor() {
        // Mettre à jour les compteurs d'attente
        this.renderWaitMonitor();
    }

    onDestroy() {
        if (this.liveInterval) {
            clearInterval(this.liveInterval);
        }
    }
}

window.SchedulerSection = SchedulerSection;
