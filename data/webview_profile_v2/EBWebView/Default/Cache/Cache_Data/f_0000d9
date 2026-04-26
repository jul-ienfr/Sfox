/**
 * Section Gamification
 * Points, badges, leaderboard et défis
 * @extends SectionBase
 */

class GamificationSection extends SectionBase {
    constructor(container) {
        super(container, 'gamification', {
            autoRefresh: true,
            refreshInterval: 60000
        });
        this.userStats = {};
        this.badges = [];
        this.challenges = [];
        this.leaderboard = [];
        this.recentActivity = [];
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadUserStats(),
            this.loadBadges(),
            this.loadChallenges(),
            this.loadLeaderboard(),
            this.loadRecentActivity()
        ]);
    }

    renderContent() {
        return `
            <div class="gamification-section">
                
                <!-- User Profile Card -->
                <div class="gamification-profile">
                    <div class="profile-avatar">
                        <span id="profile-level">1</span>
                    </div>
                    <div class="profile-info">
                        <div class="profile-name" id="profile-name">Utilisateur</div>
                        <div class="profile-title" id="profile-title">Débutant</div>
                        <div class="profile-xp">
                            <div class="xp-bar">
                                <div class="xp-progress" id="xp-progress" style="width: 0%"></div>
                            </div>
                            <span id="xp-text">0 / 100 XP</span>
                        </div>
                    </div>
                    <div class="profile-stats">
                        <div class="profile-stat">
                            <span class="stat-value" id="stat-total-points">0</span>
                            <span class="stat-label">Points</span>
                        </div>
                        <div class="profile-stat">
                            <span class="stat-value" id="stat-badges-count">0</span>
                            <span class="stat-label">Badges</span>
                        </div>
                        <div class="profile-stat">
                            <span class="stat-value" id="stat-rank">#-</span>
                            <span class="stat-label">Rang</span>
                        </div>
                    </div>
                </div>

                <!-- Main Grid -->
                <div class="gamification-grid">
                    
                    <!-- Badges Section -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🏆 Badges</div>
                            <span class="badge badge-info" id="badges-progress">0/0</span>
                        </div>
                        <div class="card-body">
                            <div id="badges-grid" class="badges-grid">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Active Challenges -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🎯 Défis Actifs</div>
                            <button class="btn btn-sm btn-secondary" id="btn-refresh-challenges">🔄</button>
                        </div>
                        <div class="card-body">
                            <div id="challenges-list" style="max-height: 300px; overflow-y: auto;">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Leaderboard -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🥇 Classement</div>
                        </div>
                        <div class="card-body">
                            <div id="leaderboard-list" style="max-height: 300px; overflow-y: auto;">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Recent Activity -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📈 Activité Récente</div>
                        </div>
                        <div class="card-body">
                            <div id="activity-list" style="max-height: 300px; overflow-y: auto;">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Daily Streak -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔥 Streak Journalier</div>
                    </div>
                    <div class="card-body">
                        <div class="streak-display">
                            <div class="streak-days" id="streak-days">
                                <!-- Generated by JS -->
                            </div>
                            <div class="streak-info">
                                <span class="streak-count" id="streak-count">0</span>
                                <span class="streak-label">jours consécutifs</span>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Badge Detail Modal -->
                <div id="badge-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 400px;">
                        <div class="modal-header">
                            <h3 id="badge-modal-title">Badge</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body" style="text-align: center;">
                            <div id="badge-modal-icon" style="font-size: 4rem; margin-bottom: 1rem;"></div>
                            <p id="badge-modal-description"></p>
                            <div id="badge-modal-progress" style="margin-top: 1rem;"></div>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .gamification-section { display: flex; flex-direction: column; gap: 1.5rem; }
                .gamification-profile { display: flex; align-items: center; gap: 1.5rem; padding: 1.5rem; background: linear-gradient(135deg, var(--primary), var(--primary-dark, #4338ca)); border-radius: 12px; color: white; flex-wrap: wrap; }
                .profile-avatar { width: 80px; height: 80px; border-radius: 50%; background: rgba(255,255,255,0.2); display: flex; align-items: center; justify-content: center; font-size: 2rem; font-weight: bold; }
                .profile-info { flex: 1; min-width: 200px; }
                .profile-name { font-size: 1.5rem; font-weight: bold; }
                .profile-title { opacity: 0.8; margin-bottom: 0.5rem; }
                .xp-bar { height: 8px; background: rgba(255,255,255,0.2); border-radius: 4px; overflow: hidden; }
                .xp-progress { height: 100%; background: rgba(255,255,255,0.8); border-radius: 4px; transition: width 0.5s; }
                #xp-text { font-size: 0.85rem; opacity: 0.8; }
                .profile-stats { display: flex; gap: 2rem; }
                .profile-stat { text-align: center; }
                .profile-stat .stat-value { display: block; font-size: 1.5rem; font-weight: bold; }
                .profile-stat .stat-label { font-size: 0.85rem; opacity: 0.8; }
                .gamification-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
                .badges-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(60px, 1fr)); gap: 0.75rem; }
                .badge-item { width: 60px; height: 60px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 1.5rem; cursor: pointer; transition: transform 0.2s; background: var(--bg-secondary); }
                .badge-item:hover { transform: scale(1.1); }
                .badge-item.unlocked { background: linear-gradient(135deg, #fbbf24, #f59e0b); }
                .badge-item.locked { opacity: 0.4; filter: grayscale(1); }
                .challenge-item { display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                .challenge-item .challenge-icon { font-size: 1.5rem; }
                .challenge-item .challenge-info { flex: 1; }
                .challenge-item .challenge-progress { width: 100%; height: 6px; background: var(--bg-tertiary); border-radius: 3px; margin-top: 0.5rem; overflow: hidden; }
                .challenge-item .progress-bar { height: 100%; background: var(--primary); border-radius: 3px; }
                .challenge-item .challenge-reward { font-weight: bold; color: var(--primary); }
                .leaderboard-item { display: flex; align-items: center; gap: 1rem; padding: 0.5rem; border-bottom: 1px solid var(--border); }
                .leaderboard-item .rank { font-weight: bold; min-width: 2rem; }
                .leaderboard-item .rank.top-1 { color: #fbbf24; }
                .leaderboard-item .rank.top-2 { color: #9ca3af; }
                .leaderboard-item .rank.top-3 { color: #cd7f32; }
                .leaderboard-item .user-info { flex: 1; }
                .leaderboard-item .user-points { font-weight: bold; }
                .activity-item { display: flex; align-items: center; gap: 0.75rem; padding: 0.5rem; border-bottom: 1px solid var(--border); }
                .activity-item .activity-icon { font-size: 1.2rem; }
                .activity-item .activity-text { flex: 1; }
                .activity-item .activity-time { font-size: 0.8rem; color: var(--text-secondary); }
                .activity-item .activity-points { font-weight: bold; color: var(--success); }
                .streak-display { display: flex; align-items: center; gap: 2rem; flex-wrap: wrap; }
                .streak-days { display: flex; gap: 0.5rem; }
                .streak-day { width: 40px; height: 40px; border-radius: 50%; background: var(--bg-secondary); display: flex; align-items: center; justify-content: center; font-size: 0.8rem; }
                .streak-day.active { background: linear-gradient(135deg, #f97316, #dc2626); color: white; }
                .streak-day.today { border: 2px solid var(--primary); }
                .streak-info { text-align: center; }
                .streak-count { display: block; font-size: 2rem; font-weight: bold; color: var(--primary); }
                @media (max-width: 768px) {
                    .gamification-profile { flex-direction: column; text-align: center; }
                    .profile-stats { justify-content: center; }
                }
            </style>
        `;
    }

    // ========== API CALLS ==========

    async loadUserStats() {
        try {
            const data = await this.apiGet('/api/gamification/user');
            this.userStats = data || {};
            this.renderUserStats();
        } catch (error) {
            console.error('[Gamification] Erreur chargement stats utilisateur:', error);
        }
    }

    async loadBadges() {
        try {
            const data = await this.apiGet('/api/gamification/badges');
            this.badges = Array.isArray(data) ? data : [];
            this.renderBadges();
        } catch (error) {
            console.error('[Gamification] Erreur chargement badges:', error);
        }
    }

    async loadChallenges() {
        try {
            const data = await this.apiGet('/api/gamification/challenges');
            this.challenges = Array.isArray(data) ? data : [];
            this.renderChallenges();
        } catch (error) {
            console.error('[Gamification] Erreur chargement défis:', error);
        }
    }

    async loadLeaderboard() {
        try {
            const data = await this.apiGet('/api/gamification/leaderboard');
            this.leaderboard = Array.isArray(data) ? data : [];
            this.renderLeaderboard();
        } catch (error) {
            console.error('[Gamification] Erreur chargement classement:', error);
        }
    }

    async loadRecentActivity() {
        try {
            const data = await this.apiGet('/api/gamification/activity');
            this.recentActivity = Array.isArray(data) ? data : [];
            this.renderRecentActivity();
        } catch (error) {
            console.error('[Gamification] Erreur chargement activité:', error);
        }
    }

    async claimChallenge(challengeId) {
        try {
            const data = await this.apiPost(`/api/gamification/challenges/${challengeId}/claim`);
            if (data.success) {
                this.showSuccess(`+${data.points} points !`);
                this.animatePointsGain(data.points);
                await this.loadData();
            }
        } catch (error) {
            this.showToastError('Erreur lors de la réclamation');
        }
    }

    // ========== RENDERING ==========

    renderUserStats() {
        const stats = this.userStats;
        
        // Profile
        const levelEl = this.$('#profile-level');
        const nameEl = this.$('#profile-name');
        const titleEl = this.$('#profile-title');
        const progressEl = this.$('#xp-progress');
        const xpTextEl = this.$('#xp-text');
        
        if (levelEl) levelEl.textContent = stats.level || 1;
        if (nameEl) nameEl.textContent = stats.username || 'Utilisateur';
        if (titleEl) titleEl.textContent = this.getLevelTitle(stats.level);
        
        const xpCurrent = stats.xp || 0;
        const xpRequired = stats.xp_required || 100;
        const xpPercent = Math.min((xpCurrent / xpRequired) * 100, 100);
        
        if (progressEl) progressEl.style.width = `${xpPercent}%`;
        if (xpTextEl) xpTextEl.textContent = `${xpCurrent} / ${xpRequired} XP`;
        
        // Stats
        const totalPointsEl = this.$('#stat-total-points');
        const badgesCountEl = this.$('#stat-badges-count');
        const rankEl = this.$('#stat-rank');
        
        if (totalPointsEl) totalPointsEl.textContent = this.formatNumber(stats.total_points || 0);
        if (badgesCountEl) badgesCountEl.textContent = stats.badges_count || 0;
        if (rankEl) rankEl.textContent = stats.rank ? `#${stats.rank}` : '#-';
        
        // Streak
        this.renderStreak(stats.streak || 0, stats.streak_days || []);
    }

    renderStreak(count, days) {
        const streakDaysEl = this.$('#streak-days');
        const streakCountEl = this.$('#streak-count');
        
        if (streakCountEl) streakCountEl.textContent = count;
        
        if (streakDaysEl) {
            const today = new Date();
            const weekDays = ['D', 'L', 'M', 'M', 'J', 'V', 'S'];
            
            let html = '';
            for (let i = 6; i >= 0; i--) {
                const date = new Date(today);
                date.setDate(date.getDate() - i);
                const dayIndex = date.getDay();
                const dateStr = date.toISOString().split('T')[0];
                const isActive = days.includes(dateStr);
                const isToday = i === 0;
                
                html += `<div class="streak-day ${isActive ? 'active' : ''} ${isToday ? 'today' : ''}">${weekDays[dayIndex]}</div>`;
            }
            streakDaysEl.innerHTML = html;
        }
    }

    renderBadges() {
        const container = this.$('#badges-grid');
        const progressEl = this.$('#badges-progress');
        
        if (!container) return;
        
        const unlocked = this.badges.filter(b => b.unlocked).length;
        if (progressEl) progressEl.textContent = `${unlocked}/${this.badges.length}`;
        
        if (this.badges.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center" style="grid-column: 1/-1;">Aucun badge disponible</p>';
            return;
        }
        
        container.innerHTML = this.badges.map(badge => `
            <div class="badge-item ${badge.unlocked ? 'unlocked' : 'locked'}" 
                 data-badge-id="${badge.id}" 
                 title="${this.escapeHtml(badge.name)}">
                ${badge.icon || '🏅'}
            </div>
        `).join('');
    }

    renderChallenges() {
        const container = this.$('#challenges-list');
        if (!container) return;
        
        const active = this.challenges.filter(c => !c.completed);
        
        if (active.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucun défi actif</p>';
            return;
        }
        
        container.innerHTML = active.map(challenge => {
            const progress = challenge.progress || 0;
            const target = challenge.target || 1;
            const percent = Math.min((progress / target) * 100, 100);
            const isComplete = progress >= target;
            
            return `
                <div class="challenge-item ${isComplete ? 'complete' : ''}">
                    <div class="challenge-icon">${challenge.icon || '🎯'}</div>
                    <div class="challenge-info">
                        <div class="challenge-name">${this.escapeHtml(challenge.name)}</div>
                        <div class="challenge-desc" style="font-size: 0.85rem; color: var(--text-secondary);">
                            ${this.escapeHtml(challenge.description)}
                        </div>
                        <div class="challenge-progress">
                            <div class="progress-bar" style="width: ${percent}%"></div>
                        </div>
                        <div style="font-size: 0.8rem; margin-top: 0.25rem;">${progress} / ${target}</div>
                    </div>
                    <div class="challenge-reward">+${challenge.reward} pts</div>
                    ${isComplete ? `<button class="btn btn-sm btn-success" data-action="claim" data-id="${challenge.id}">Récupérer</button>` : ''}
                </div>
            `;
        }).join('');
    }

    renderLeaderboard() {
        const container = this.$('#leaderboard-list');
        if (!container) return;
        
        if (this.leaderboard.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Classement vide</p>';
            return;
        }
        
        container.innerHTML = this.leaderboard.slice(0, 10).map((user, i) => {
            const rank = i + 1;
            const rankClass = rank <= 3 ? `top-${rank}` : '';
            const medal = rank === 1 ? '🥇' : (rank === 2 ? '🥈' : (rank === 3 ? '🥉' : ''));
            
            return `
                <div class="leaderboard-item ${user.is_current ? 'current-user' : ''}">
                    <div class="rank ${rankClass}">${medal || rank}</div>
                    <div class="user-info">
                        <div class="user-name">${this.escapeHtml(user.username)}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">Niveau ${user.level}</div>
                    </div>
                    <div class="user-points">${this.formatNumber(user.points)}</div>
                </div>
            `;
        }).join('');
    }

    renderRecentActivity() {
        const container = this.$('#activity-list');
        if (!container) return;
        
        if (this.recentActivity.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucune activité récente</p>';
            return;
        }
        
        container.innerHTML = this.recentActivity.slice(0, 20).map(activity => `
            <div class="activity-item">
                <div class="activity-icon">${this.getActivityIcon(activity.type)}</div>
                <div class="activity-text">${this.escapeHtml(activity.description)}</div>
                <div class="activity-time">${this.timeAgo(activity.created_at)}</div>
                ${activity.points ? `<div class="activity-points">+${activity.points}</div>` : ''}
            </div>
        `).join('');
    }

    // ========== HELPERS ==========

    getLevelTitle(level) {
        const titles = {
            1: 'Débutant',
            5: 'Apprenti',
            10: 'Confirmé',
            20: 'Expert',
            30: 'Maître',
            50: 'Légende'
        };
        
        let title = 'Débutant';
        for (const [lvl, name] of Object.entries(titles)) {
            if (level >= parseInt(lvl)) title = name;
        }
        return title;
    }

    getActivityIcon(type) {
        const icons = {
            'checkout': '🛒',
            'badge': '🏆',
            'challenge': '🎯',
            'level_up': '⬆️',
            'streak': '🔥',
            'points': '⭐'
        };
        return icons[type] || '📌';
    }

    formatNumber(num) {
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toString();
    }

    animatePointsGain(points) {
        const el = document.createElement('div');
        el.textContent = `+${points}`;
        el.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            font-size: 3rem;
            font-weight: bold;
            color: var(--success);
            z-index: 9999;
            pointer-events: none;
            animation: pointsGain 1.5s ease-out forwards;
        `;
        document.body.appendChild(el);
        
        setTimeout(() => el.remove(), 1500);
    }

    showBadgeModal(badgeId) {
        const badge = this.badges.find(b => b.id === badgeId);
        if (!badge) return;
        
        const titleEl = this.$('#badge-modal-title');
        const iconEl = this.$('#badge-modal-icon');
        const descEl = this.$('#badge-modal-description');
        const progressEl = this.$('#badge-modal-progress');
        
        if (titleEl) titleEl.textContent = badge.name;
        if (iconEl) iconEl.textContent = badge.icon || '🏅';
        if (descEl) descEl.textContent = badge.description;
        
        if (progressEl) {
            if (badge.unlocked) {
                progressEl.innerHTML = `<span style="color: var(--success);">✅ Débloqué le ${this.formatDate(badge.unlocked_at)}</span>`;
            } else if (badge.progress !== undefined) {
                const percent = Math.min((badge.progress / badge.target) * 100, 100);
                progressEl.innerHTML = `
                    <div style="margin-bottom: 0.5rem;">Progression: ${badge.progress} / ${badge.target}</div>
                    <div style="height: 8px; background: var(--bg-tertiary); border-radius: 4px; overflow: hidden;">
                        <div style="height: 100%; width: ${percent}%; background: var(--primary); border-radius: 4px;"></div>
                    </div>
                `;
            } else {
                progressEl.innerHTML = '<span style="color: var(--text-secondary);">🔒 Verrouillé</span>';
            }
        }
        
        this.$('#badge-modal')?.classList.remove('hidden');
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        this.delegate('click', '#btn-refresh-challenges', () => this.loadChallenges());
        
        this.delegate('click', '.modal-close, .modal-backdrop', () => {
            this.$('#badge-modal')?.classList.add('hidden');
        });
        
        this.delegate('click', '.badge-item', (e, target) => {
            const id = target.dataset.badgeId;
            if (id) this.showBadgeModal(id);
        });
        
        this.delegate('click', '[data-action="claim"]', (e, target) => {
            const id = target.dataset.id;
            if (id) this.claimChallenge(id);
        });
    }
}

// Export
window.GamificationSection = GamificationSection;
window.gamificationSection = null;

// Add animation keyframes
if (!document.querySelector('#gamification-animations')) {
    const style = document.createElement('style');
    style.id = 'gamification-animations';
    style.textContent = `
        @keyframes pointsGain {
            0% { opacity: 0; transform: translate(-50%, -50%) scale(0.5); }
            20% { opacity: 1; transform: translate(-50%, -50%) scale(1.2); }
            80% { opacity: 1; transform: translate(-50%, -100%) scale(1); }
            100% { opacity: 0; transform: translate(-50%, -150%) scale(0.8); }
        }
    `;
    document.head.appendChild(style);
}
