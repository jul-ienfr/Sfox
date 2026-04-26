/**
 * Testing Section - Test Management Dashboard
 * Extends SectionBase for common functionality
 */

class TestingSection extends SectionBase {
    constructor(container) {
        super(container, 'testing', {
            autoRefresh: false
        });
        
        this.status = {};
        this.tests = [];
        this.reports = [];
        this.trends = {};
        this.coverage = {};
        this.isRunning = false;
        this.outputBuffer = [];
        this.selectedTests = new Set();
    }

    async onInit() {
        await this.loadData();
    }

    async loadData() {
        await Promise.all([
            this.loadStatus(),
            this.discoverTests(),
            this.loadReports(),
            this.loadTrends()
        ]);
    }

    async loadStatus() {
        try {
            const data = await this.apiGet('/api/testing/status');
            this.status = data.status || data || {};
        } catch (error) {
            console.error('Erreur chargement status:', error);
            this.status = { running: false, last_run: null };
        }
    }

    async discoverTests() {
        try {
            const data = await this.apiGet('/api/testing/discover');
            this.tests = data.tests || [];
        } catch (error) {
            console.error('Erreur découverte tests:', error);
            this.tests = [];
        }
    }

    async loadReports() {
        try {
            const data = await this.apiGet('/api/testing/reports');
            this.reports = data.reports || [];
        } catch (error) {
            console.error('Erreur chargement reports:', error);
            this.reports = [];
        }
    }

    async loadTrends() {
        try {
            const data = await this.apiGet('/api/testing/trends');
            this.trends = data.trends || {};
        } catch (error) {
            console.error('Erreur chargement trends:', error);
            this.trends = {};
        }
    }

    renderContent() {
        const unitTests = this.tests.filter(t => t.type === 'unit');
        const integrationTests = this.tests.filter(t => t.type === 'integration');
        const e2eTests = this.tests.filter(t => t.type === 'e2e');

        return `
            <div class="testing-section">
                <!-- Status Bar -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-body" style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem;">
                        <div id="test-status-display">
                            ${this.renderStatusDisplay()}
                        </div>
                        <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
                            <button class="btn btn-primary" id="btn-run-all" onclick="window.testingSection.runTests()">
                                ▶️ Lancer tous les tests
                            </button>
                            <button class="btn btn-secondary" id="btn-run-selected" onclick="window.testingSection.runSelectedTests()" disabled>
                                ▶️ Lancer sélection
                            </button>
                            <button class="btn btn-danger" id="btn-stop" onclick="window.testingSection.stopTests()" disabled>
                                ⏹️ Arrêter
                            </button>
                            <button class="btn btn-secondary" onclick="window.testingSection.refresh()">
                                🔄 Rafraîchir
                            </button>
                        </div>
                    </div>
                </div>

                <!-- Tests Grid -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    <!-- Unit Tests -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🧪 Tests Unitaires (${unitTests.length})</div>
                            <div class="card-actions">
                                <button class="btn btn-sm btn-secondary" onclick="window.testingSection.selectAllTests('unit')">Tout sélectionner</button>
                            </div>
                        </div>
                        <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderTestCategory(unitTests, 'unit')}
                        </div>
                    </div>

                    <!-- Integration Tests -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🔗 Tests Intégration (${integrationTests.length})</div>
                            <div class="card-actions">
                                <button class="btn btn-sm btn-secondary" onclick="window.testingSection.selectAllTests('integration')">Tout sélectionner</button>
                            </div>
                        </div>
                        <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderTestCategory(integrationTests, 'integration')}
                        </div>
                    </div>

                    <!-- E2E Tests -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🌐 Tests E2E (${e2eTests.length})</div>
                            <div class="card-actions">
                                <button class="btn btn-sm btn-secondary" onclick="window.testingSection.selectAllTests('e2e')">Tout sélectionner</button>
                            </div>
                        </div>
                        <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderTestCategory(e2eTests, 'e2e')}
                        </div>
                    </div>
                </div>

                <!-- Output Console -->
                <div class="card" style="margin-bottom: 1.5rem;">
                    <div class="card-header">
                        <div class="card-title">📟 Sortie des Tests</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.testingSection.clearOutput()">🗑️ Effacer</button>
                            <button class="btn btn-sm btn-secondary" onclick="window.testingSection.copyOutput()">📋 Copier</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <pre id="test-output" style="background: #1e1e1e; color: #d4d4d4; padding: 1rem; border-radius: 8px; max-height: 300px; overflow: auto; font-family: 'Fira Code', monospace; font-size: 0.85rem;"></pre>
                    </div>
                </div>

                <!-- Coverage & Trends -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1.5rem; margin-bottom: 1.5rem;">
                    <!-- Coverage -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📊 Couverture de Code</div>
                            <div class="card-actions">
                                <button class="btn btn-sm btn-secondary" onclick="window.testingSection.loadCoverage()">🔄</button>
                            </div>
                        </div>
                        <div class="card-body" id="coverage-display">
                            ${this.renderCoverageDisplay()}
                        </div>
                    </div>

                    <!-- Trends -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📈 Tendances</div>
                        </div>
                        <div class="card-body" id="trends-display">
                            ${this.renderTrendsDisplay()}
                        </div>
                    </div>
                </div>

                <!-- Benchmark & Reports -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1.5rem;">
                    <!-- Benchmark -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">⚡ Benchmark Performance</div>
                        </div>
                        <div class="card-body">
                            <button class="btn btn-primary" style="width: 100%; margin-bottom: 1rem;" onclick="window.testingSection.runBenchmark()">
                                🚀 Lancer Benchmark
                            </button>
                            <div id="benchmark-results">
                                <div class="empty-state">Aucun benchmark récent</div>
                            </div>
                        </div>
                    </div>

                    <!-- Reports History -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📋 Historique des Rapports</div>
                        </div>
                        <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                            ${this.renderReportsList()}
                        </div>
                    </div>
                </div>
            </div>

            <!-- Report Modal -->
            <div id="report-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.testingSection.hideReportModal()"></div>
                <div class="modal-content" style="max-width: 800px;">
                    <div class="modal-header">
                        <h3>📋 Détails du Rapport</h3>
                        <button class="modal-close" onclick="window.testingSection.hideReportModal()">×</button>
                    </div>
                    <div class="modal-body" id="report-details"></div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.testingSection.hideReportModal()">Fermer</button>
                    </div>
                </div>
            </div>
        `;
    }

    renderStatusDisplay() {
        if (this.isRunning) {
            return `<span style="color: var(--warning-color);">⏳ Tests en cours...</span>`;
        }
        if (this.status.last_run) {
            const success = this.status.passed || 0;
            const failed = this.status.failed || 0;
            const total = success + failed;
            return `
                <span>Dernier run: ${this.formatDate(this.status.last_run)}</span>
                <span style="margin-left: 1rem; color: var(--success-color);">✅ ${success}</span>
                <span style="margin-left: 0.5rem; color: var(--danger-color);">❌ ${failed}</span>
                <span style="margin-left: 0.5rem;">(${total} total)</span>
            `;
        }
        return '<span style="color: var(--text-secondary);">Aucun test exécuté</span>';
    }

    renderTestCategory(tests, type) {
        if (tests.length === 0) {
            return '<div class="empty-state">Aucun test trouvé</div>';
        }

        return tests.map(test => `
            <div class="test-item" style="display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; border-radius: 4px; margin-bottom: 0.25rem; background: var(--bg-secondary);">
                <input type="checkbox" class="test-checkbox" data-type="${type}" data-id="${this.escapeHtml(test.id || test.name)}"
                       ${this.selectedTests.has(test.id || test.name) ? 'checked' : ''}
                       onchange="window.testingSection.updateSelectedCount()">
                <span class="test-status">${this.getStatusIcon(test.status)}</span>
                <span class="test-name" style="flex: 1;">${this.escapeHtml(test.name)}</span>
                <button class="btn btn-sm btn-secondary" onclick="window.testingSection.runSingleTest('${this.escapeHtml(test.id || test.name)}')">▶️</button>
            </div>
        `).join('');
    }

    renderReportsList() {
        if (this.reports.length === 0) {
            return '<div class="empty-state">Aucun rapport disponible</div>';
        }

        return this.reports.slice(0, 10).map(report => `
            <div class="report-item" style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; border-radius: 8px; background: var(--bg-secondary); margin-bottom: 0.5rem;">
                <div>
                    <div style="font-weight: 500;">${this.formatDate(report.timestamp || report.date)}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${report.passed || 0} passés, ${report.failed || 0} échoués
                    </div>
                </div>
                <button class="btn btn-sm btn-secondary" onclick="window.testingSection.viewReportDetails('${this.escapeHtml(report.id)}')">👁️</button>
            </div>
        `).join('');
    }

    renderCoverageDisplay() {
        const cov = this.coverage;
        if (!cov || Object.keys(cov).length === 0) {
            return '<div class="empty-state">Aucune donnée de couverture</div>';
        }

        const overall = cov.overall || cov.total || 0;
        const coverageColor = overall >= 80 ? 'success' : overall >= 50 ? 'warning' : 'danger';

        return `
            <div style="text-align: center; margin-bottom: 1rem;">
                <div style="font-size: 2.5rem; font-weight: bold; color: var(--${coverageColor}-color);">${overall}%</div>
                <div style="color: var(--text-secondary);">Couverture globale</div>
            </div>
            <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                <div style="height: 100%; width: ${overall}%; background: var(--${coverageColor}-color);"></div>
            </div>
            ${cov.files ? `
                <div style="margin-top: 1rem; font-size: 0.85rem;">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                        <span>Statements</span><span>${cov.statements || 0}%</span>
                    </div>
                    <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                        <span>Branches</span><span>${cov.branches || 0}%</span>
                    </div>
                    <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                        <span>Functions</span><span>${cov.functions || 0}%</span>
                    </div>
                    <div style="display: flex; justify-content: space-between;">
                        <span>Lines</span><span>${cov.lines || 0}%</span>
                    </div>
                </div>
            ` : ''}
        `;
    }

    renderTrendsDisplay() {
        if (!this.trends || Object.keys(this.trends).length === 0) {
            return '<div class="empty-state">Aucune tendance disponible</div>';
        }

        return `
            <div style="display: grid; gap: 0.5rem;">
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Taux de succès (7j)</span>
                    <span style="font-weight: bold; color: var(--success-color);">${this.trends.success_rate_7d || 0}%</span>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Tests/jour (moy.)</span>
                    <span style="font-weight: bold;">${this.trends.avg_tests_per_day || 0}</span>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                    <span>Durée moyenne</span>
                    <span style="font-weight: bold;">${this.formatDuration(this.trends.avg_duration || 0)}</span>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        window.testingSection = this;
    }

    // === Actions ===

    async runTests(testTypes = null) {
        this.setRunningState(true);
        this.clearOutput();
        this.appendOutput('🚀 Démarrage des tests...\n');

        try {
            const data = await this.apiPost('/api/testing/run', { types: testTypes });
            
            if (data.output) {
                this.appendOutput(data.output);
            }
            
            this.displayTestResult(data);
            this.showSuccess('Tests terminés');
            await this.loadData();
        } catch (error) {
            console.error('Erreur exécution tests:', error);
            this.appendOutput(`\n❌ Erreur: ${error.message}\n`);
            this.showToastError('Erreur lors des tests');
        } finally {
            this.setRunningState(false);
        }
    }

    async runSingleTest(testId) {
        this.appendOutput(`\n▶️ Exécution de ${testId}...\n`);

        try {
            const data = await this.apiPost('/api/testing/run', { tests: [testId] });
            
            if (data.output) {
                this.appendOutput(data.output);
            }
            
            this.displayTestResult(data);
        } catch (error) {
            console.error('Erreur test:', error);
            this.appendOutput(`❌ Erreur: ${error.message}\n`);
        }
    }

    async runSelectedTests() {
        if (this.selectedTests.size === 0) {
            this.showWarning('Aucun test sélectionné');
            return;
        }

        this.setRunningState(true);
        this.clearOutput();
        this.appendOutput(`🚀 Exécution de ${this.selectedTests.size} tests sélectionnés...\n`);

        try {
            const data = await this.apiPost('/api/testing/run', {
                tests: Array.from(this.selectedTests)
            });

            if (data.output) {
                this.appendOutput(data.output);
            }

            this.displayTestResult(data);
            this.showSuccess('Tests sélectionnés terminés');
        } catch (error) {
            console.error('Erreur tests sélectionnés:', error);
            this.appendOutput(`❌ Erreur: ${error.message}\n`);
            this.showToastError('Erreur lors des tests');
        } finally {
            this.setRunningState(false);
        }
    }

    async stopTests() {
        try {
            await this.apiPost('/api/testing/stop');
            this.appendOutput('\n⏹️ Tests arrêtés\n');
            this.showInfo('Tests arrêtés');
            this.setRunningState(false);
        } catch (error) {
            console.error('Erreur arrêt tests:', error);
            this.showToastError('Erreur lors de l\'arrêt');
        }
    }

    async loadCoverage() {
        try {
            const data = await this.apiGet('/api/testing/coverage');
            this.coverage = data.coverage || data || {};
            const coverageDisplay = this.$('#coverage-display');
            if (coverageDisplay) {
                coverageDisplay.innerHTML = this.renderCoverageDisplay();
            }
        } catch (error) {
            console.error('Erreur chargement coverage:', error);
        }
    }

    async generateHtmlReport() {
        try {
            const data = await this.apiPost('/api/testing/report/html');
            if (data.url) {
                window.open(data.url, '_blank');
            }
            this.showSuccess('Rapport HTML généré');
        } catch (error) {
            console.error('Erreur génération rapport:', error);
            this.showToastError('Erreur génération rapport');
        }
    }

    async runBenchmark() {
        const benchmarkResults = this.$('#benchmark-results');
        if (benchmarkResults) {
            benchmarkResults.innerHTML = '<div class="loading">Benchmark en cours...</div>';
        }

        try {
            const data = await this.apiPost('/api/testing/benchmark');
            this.renderBenchmarkResults(data.results || data);
            this.showSuccess('Benchmark terminé');
        } catch (error) {
            console.error('Erreur benchmark:', error);
            if (benchmarkResults) {
                benchmarkResults.innerHTML = '<div class="error">Erreur lors du benchmark</div>';
            }
            this.showToastError('Erreur benchmark');
        }
    }

    // === Rendering Helpers ===

    displayTestResult(data) {
        const passed = data.passed || 0;
        const failed = data.failed || 0;
        const duration = data.duration || 0;

        this.appendOutput(`\n${'='.repeat(50)}\n`);
        this.appendOutput(`✅ Passés: ${passed}\n`);
        this.appendOutput(`❌ Échoués: ${failed}\n`);
        this.appendOutput(`⏱️ Durée: ${this.formatDuration(duration)}\n`);
        this.appendOutput(`${'='.repeat(50)}\n`);

        this.status.passed = passed;
        this.status.failed = failed;
        this.status.last_run = new Date().toISOString();
        this.updateStatusDisplay();
    }

    updateStatusDisplay() {
        const statusDisplay = this.$('#test-status-display');
        if (statusDisplay) {
            statusDisplay.innerHTML = this.renderStatusDisplay();
        }
    }

    renderBenchmarkResults(results) {
        const container = this.$('#benchmark-results');
        if (!container) return;

        if (!results || (Array.isArray(results) && results.length === 0)) {
            container.innerHTML = '<div class="empty-state">Aucun résultat</div>';
            return;
        }

        const items = Array.isArray(results) ? results : [results];

        container.innerHTML = items.map(r => `
            <div style="padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px; margin-bottom: 0.5rem;">
                <div style="font-weight: 500;">${this.escapeHtml(r.name || 'Test')}</div>
                <div style="font-size: 0.85rem; color: var(--text-secondary);">
                    ${r.ops_per_sec ? `${r.ops_per_sec} ops/s` : ''}
                    ${r.avg_time ? `| Moy: ${r.avg_time}ms` : ''}
                </div>
            </div>
        `).join('');
    }

    async viewReportDetails(reportId) {
        const report = this.reports.find(r => r.id === reportId);
        if (!report) return;

        const detailsContainer = this.$('#report-details');
        if (detailsContainer) {
            detailsContainer.innerHTML = `
                <div style="margin-bottom: 1rem;">
                    <strong>Date:</strong> ${this.formatDate(report.timestamp || report.date)}
                </div>
                <div style="margin-bottom: 1rem;">
                    <strong>Résultats:</strong> ${report.passed || 0} passés, ${report.failed || 0} échoués
                </div>
                ${report.details ? `
                    <div style="margin-bottom: 1rem;">
                        <strong>Détails:</strong>
                        <pre style="background: var(--bg-secondary); padding: 1rem; border-radius: 8px; overflow: auto; max-height: 300px;">${this.escapeHtml(typeof report.details === 'string' ? report.details : JSON.stringify(report.details, null, 2))}</pre>
                    </div>
                ` : ''}
            `;
        }

        this.$('#report-modal')?.classList.remove('hidden');
    }

    hideReportModal() {
        this.$('#report-modal')?.classList.add('hidden');
    }

    // === Output Management ===

    clearOutput() {
        this.outputBuffer = [];
        const output = this.$('#test-output');
        if (output) output.textContent = '';
    }

    appendOutput(text) {
        this.outputBuffer.push(text);
        const output = this.$('#test-output');
        if (output) {
            output.textContent += text;
            output.scrollTop = output.scrollHeight;
        }
    }

    copyOutput() {
        const output = this.$('#test-output');
        if (output) {
            navigator.clipboard.writeText(output.textContent);
            this.showSuccess('Sortie copiée');
        }
    }

    // === State Management ===

    setRunningState(running) {
        this.isRunning = running;
        
        const btnRunAll = this.$('#btn-run-all');
        const btnRunSelected = this.$('#btn-run-selected');
        const btnStop = this.$('#btn-stop');

        if (btnRunAll) btnRunAll.disabled = running;
        if (btnRunSelected) btnRunSelected.disabled = running || this.selectedTests.size === 0;
        if (btnStop) btnStop.disabled = !running;

        this.updateStatusDisplay();
    }

    selectAllTests(type) {
        const checkboxes = this.$$(`input.test-checkbox[data-type="${type}"]`);
        const allChecked = Array.from(checkboxes).every(cb => cb.checked);

        checkboxes.forEach(cb => {
            cb.checked = !allChecked;
            const testId = cb.dataset.id;
            if (cb.checked) {
                this.selectedTests.add(testId);
            } else {
                this.selectedTests.delete(testId);
            }
        });

        this.updateSelectedCount();
    }

    updateSelectedCount() {
        const checkboxes = this.$$('input.test-checkbox');
        this.selectedTests.clear();
        
        checkboxes.forEach(cb => {
            if (cb.checked) {
                this.selectedTests.add(cb.dataset.id);
            }
        });

        const btnRunSelected = this.$('#btn-run-selected');
        if (btnRunSelected) {
            btnRunSelected.disabled = this.selectedTests.size === 0 || this.isRunning;
            btnRunSelected.textContent = this.selectedTests.size > 0 
                ? `▶️ Lancer sélection (${this.selectedTests.size})`
                : '▶️ Lancer sélection';
        }
    }

    // === Helpers ===

    getStatusIcon(status) {
        const icons = {
            'passed': '✅',
            'failed': '❌',
            'skipped': '⏭️',
            'running': '⏳',
            'pending': '⏸️'
        };
        return icons[status] || '⚪';
    }

    formatDuration(ms) {
        if (ms < 1000) return `${ms}ms`;
        if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
        return `${Math.floor(ms / 60000)}m ${Math.round((ms % 60000) / 1000)}s`;
    }

    async refresh() {
        await this.loadData();
        this.render();
    }

    onDestroy() {
        window.testingSection = null;
    }
}

window.TestingSection = TestingSection;
