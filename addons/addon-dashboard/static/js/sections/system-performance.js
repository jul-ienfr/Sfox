/**
 * Section System Performance - Analyse et benchmark
 */

class SystemPerformanceSection extends SectionBase {
    constructor(container) {
        super(container, 'system-performance', {
            autoRefresh: false
        });
        this.metrics = {};
        this.benchmarkRunning = false;
    }

    async init() {
        await this.collectMetrics();
        this.setupPerformanceObserver();
    }

    async collectMetrics() {
        // Métriques de performance du navigateur
        if (window.performance) {
            const timing = performance.timing;
            const navigation = performance.getEntriesByType('navigation')[0];

            this.metrics = {
                apiLatency: await this.measureApiLatency(),
                rps: await this.measureRPS(),
                jsMemory: this.getJSMemory(),
                renderTime: navigation ? Math.round(navigation.domComplete - navigation.domLoading) : '--'
            };

            this.updateDisplay();
        }
    }

    async measureApiLatency() {
        try {
            const start = performance.now();
            await fetch('/api/health');
            const end = performance.now();
            return Math.round(end - start);
        } catch (e) {
            return '--';
        }
    }

    async measureRPS() {
        // Simuler une mesure de requêtes par seconde
        try {
            const count = 10;
            const start = performance.now();
            
            await Promise.all(
                Array(count).fill(0).map(() => fetch('/api/health'))
            );
            
            const duration = (performance.now() - start) / 1000;
            return Math.round(count / duration);
        } catch (e) {
            return '--';
        }
    }

    getJSMemory() {
        if (performance.memory) {
            return Math.round(performance.memory.usedJSHeapSize / 1024 / 1024);
        }
        return '--';
    }

    updateDisplay() {
        this.updateElement('perf-api-latency', `${this.metrics.apiLatency} ms`);
        this.updateElement('perf-rps', `${this.metrics.rps} rps`);
        this.updateElement('perf-js-memory', `${this.metrics.jsMemory} MB`);
        this.updateElement('perf-render', `${this.metrics.renderTime} ms`);
    }

    updateElement(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    setupPerformanceObserver() {
        if ('PerformanceObserver' in window) {
            try {
                const observer = new PerformanceObserver((list) => {
                    for (const entry of list.getEntries()) {
                        if (entry.entryType === 'longtask') {
                            console.log('Long task detected:', entry.duration, 'ms');
                        }
                    }
                });
                observer.observe({ entryTypes: ['longtask'] });
            } catch (e) {
                // Long task observer not supported
            }
        }
    }

    async runBenchmark() {
        if (this.benchmarkRunning) return;

        this.benchmarkRunning = true;
        const btn = document.querySelector('#system-performance .btn-primary');
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = '⏳ Benchmark en cours...';
        }

        this.showToast('Benchmark démarré...', 'info');

        try {
            const results = await this.executeBenchmark();
            this.displayBenchmarkResults(results);
            this.showToast('Benchmark terminé');
        } catch (e) {
            console.error('Erreur benchmark:', e);
            this.showToast('Erreur pendant le benchmark', 'error');
        } finally {
            this.benchmarkRunning = false;
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = '🏃 Benchmark';
            }
        }
    }

    async executeBenchmark() {
        const results = {
            apiLatency: [],
            renderTime: [],
            memoryUsage: []
        };

        // Test de latence API (10 requêtes)
        for (let i = 0; i < 10; i++) {
            const start = performance.now();
            await fetch('/api/health');
            results.apiLatency.push(performance.now() - start);
            await this.sleep(100);
        }

        // Test de rendu (mesurer le temps de mise à jour du DOM)
        for (let i = 0; i < 5; i++) {
            const start = performance.now();
            document.body.offsetHeight; // Force reflow
            results.renderTime.push(performance.now() - start);
            await this.sleep(50);
        }

        // Mémoire
        if (performance.memory) {
            results.memoryUsage.push(performance.memory.usedJSHeapSize / 1024 / 1024);
        }

        return {
            avgLatency: this.average(results.apiLatency),
            minLatency: Math.min(...results.apiLatency),
            maxLatency: Math.max(...results.apiLatency),
            avgRender: this.average(results.renderTime),
            memory: results.memoryUsage[0] || 0,
            score: this.calculateScore(results)
        };
    }

    average(arr) {
        return Math.round(arr.reduce((a, b) => a + b, 0) / arr.length);
    }

    calculateScore(results) {
        // Score sur 100 basé sur les performances
        let score = 100;

        const avgLatency = this.average(results.apiLatency);
        if (avgLatency > 100) score -= 10;
        if (avgLatency > 200) score -= 15;
        if (avgLatency > 500) score -= 25;

        const avgRender = this.average(results.renderTime);
        if (avgRender > 10) score -= 10;
        if (avgRender > 50) score -= 15;

        return Math.max(0, Math.round(score));
    }

    displayBenchmarkResults(results) {
        const container = document.getElementById('performance-container');
        if (!container) return;

        container.innerHTML = `
            <div class="perf-card">
                <span class="perf-icon">⏱️</span>
                <span class="perf-label">Latence API (moy)</span>
                <span class="perf-value">${results.avgLatency} ms</span>
            </div>
            <div class="perf-card">
                <span class="perf-icon">📊</span>
                <span class="perf-label">Latence (min/max)</span>
                <span class="perf-value">${results.minLatency}/${results.maxLatency} ms</span>
            </div>
            <div class="perf-card">
                <span class="perf-icon">🖼️</span>
                <span class="perf-label">Temps rendu (moy)</span>
                <span class="perf-value">${results.avgRender} ms</span>
            </div>
            <div class="perf-card highlight">
                <span class="perf-icon">🏆</span>
                <span class="perf-label">Score Performance</span>
                <span class="perf-value score-${results.score >= 80 ? 'good' : results.score >= 50 ? 'medium' : 'poor'}">${results.score}/100</span>
            </div>
        `;
    }

    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    showToast(message, type = 'success') {
        if (window.notifications) {
            window.notifications[type](message);
        }
    }
}

// Styles additionnels
const perfStyles = document.createElement('style');
perfStyles.textContent = `
.perf-card.highlight {
    background: linear-gradient(135deg, var(--primary), var(--primary-dark));
    color: white;
}

.perf-card.highlight .perf-label {
    color: rgba(255,255,255,0.8);
}

.perf-value.score-good {
    color: var(--success) !important;
}

.perf-value.score-medium {
    color: var(--warning) !important;
}

.perf-value.score-poor {
    color: var(--danger) !important;
}

.perf-card.highlight .perf-value.score-good,
.perf-card.highlight .perf-value.score-medium,
.perf-card.highlight .perf-value.score-poor {
    color: white !important;
    text-shadow: 0 1px 2px rgba(0,0,0,0.2);
}
`;
document.head.appendChild(perfStyles);

// Initialisation
window.systemPerformance = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('system-performance');
    if (container) {
        window.systemPerformance = new SystemPerformanceSection(container);
    }
});

// Export
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SystemPerformanceSection;
}
