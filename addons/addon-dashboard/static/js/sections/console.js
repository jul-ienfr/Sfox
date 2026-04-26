/**
 * Console Section - Console JavaScript interactive
 * Permet d'exécuter du code JS dans le contexte du browser
 * @extends SectionBase
 */

class ConsoleSection extends SectionBase {
    constructor(container) {
        super(container, 'console', {
            autoRefresh: false
        });
        this.history = [];
        this.historyIndex = -1;
        this.maxHistory = 100;
    }

    async loadData() {
        // Charger l'historique depuis localStorage
        try {
            const saved = localStorage.getItem('console-history');
            if (saved) {
                this.history = JSON.parse(saved);
            }
        } catch (e) {
            this.history = [];
        }
    }

    renderContent() {
        return `
            <div class="console-container" style="display: flex; flex-direction: column; height: calc(100vh - 300px); min-height: 400px;">
                <!-- Console Output -->
                <div class="card" style="flex: 1; display: flex; flex-direction: column; margin-bottom: 1rem;">
                    <div class="card-header" style="display: flex; justify-content: space-between; align-items: center;">
                        <div class="card-title">💻 Console Interactive</div>
                        <div style="display: flex; gap: 0.5rem;">
                            <button class="btn btn-small btn-secondary" onclick="window.consoleSection.clearOutput()">
                                🗑️ Effacer
                            </button>
                            <button class="btn btn-small btn-secondary" onclick="window.consoleSection.exportLogs()">
                                📥 Exporter
                            </button>
                        </div>
                    </div>
                    <div class="card-body console-output" id="console-output" style="flex: 1; overflow-y: auto; background: var(--bg-tertiary); font-family: 'Monaco', 'Menlo', 'Consolas', monospace; font-size: 0.85rem; padding: 1rem; border-radius: 8px; min-height: 200px;">
                        <div class="console-welcome">
                            <span style="color: var(--success);">🦊 SwiftFox Console v1.0</span><br>
                            <span style="color: var(--text-secondary);">Tapez du JavaScript et appuyez sur Entrée pour exécuter.</span><br>
                            <span style="color: var(--text-tertiary);">Utilisez ↑↓ pour naviguer dans l'historique.</span><br>
                            <span style="color: var(--text-tertiary);">Variables disponibles: <code>browser</code>, <code>page</code>, <code>profile</code></span>
                        </div>
                    </div>
                </div>

                <!-- Console Input -->
                <div class="card">
                    <div class="card-body" style="padding: 0.75rem;">
                        <div style="display: flex; gap: 0.5rem; align-items: flex-start;">
                            <span style="color: var(--primary); font-family: monospace; padding: 0.5rem;">❯</span>
                            <textarea 
                                id="console-input" 
                                class="form-control console-input-field"
                                placeholder="console.log('Hello SwiftFox!');"
                                rows="3"
                                style="font-family: 'Monaco', 'Menlo', 'Consolas', monospace; font-size: 0.9rem; resize: vertical;"
                            ></textarea>
                            <button class="btn btn-primary" onclick="window.consoleSection.executeCommand()" style="height: 42px;">
                                ▶️ Run
                            </button>
                        </div>
                        <div style="display: flex; justify-content: space-between; margin-top: 0.5rem; font-size: 0.75rem; color: var(--text-tertiary);">
                            <span>Ctrl+Enter pour exécuter • Shift+Enter pour nouvelle ligne</span>
                            <span id="console-history-count">${this.history.length} commandes dans l'historique</span>
                        </div>
                    </div>
                </div>

                <!-- Quick Commands -->
                <div class="card" style="margin-top: 1rem;">
                    <div class="card-header">
                        <div class="card-title">⚡ Commandes Rapides</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; flex-wrap: wrap; gap: 0.5rem;">
                            ${this.renderQuickCommands()}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderQuickCommands() {
        const commands = [
            { label: '📸 Screenshot', cmd: 'await page.screenshot({ path: "debug.png" })' },
            { label: '📄 Page Info', cmd: 'console.log({ url: page.url(), title: await page.title() })' },
            { label: '🍪 Cookies', cmd: 'console.log(await page.cookies())' },
            { label: '🔍 DOM Stats', cmd: 'console.log({ elements: document.querySelectorAll("*").length })' },
            { label: '⏱️ Performance', cmd: 'console.log(performance.timing)' },
            { label: '📦 LocalStorage', cmd: 'console.log(Object.fromEntries(Object.entries(localStorage)))' },
            { label: '🖥️ Navigator', cmd: 'console.log({ ua: navigator.userAgent, platform: navigator.platform })' },
            { label: '🧹 Clear Storage', cmd: 'localStorage.clear(); sessionStorage.clear()' }
        ];

        return commands.map(c => `
            <button class="btn btn-small btn-secondary" onclick="window.consoleSection.runQuickCommand(\`${c.cmd}\`)">
                ${c.label}
            </button>
        `).join('');
    }

    afterRender() {
        window.consoleSection = this;
        this.setupKeyboardShortcuts();
    }

    setupKeyboardShortcuts() {
        const input = document.getElementById('console-input');
        if (!input) return;

        input.addEventListener('keydown', (e) => {
            // Ctrl+Enter pour exécuter
            if (e.ctrlKey && e.key === 'Enter') {
                e.preventDefault();
                this.executeCommand();
            }
            // Flèche haut pour historique précédent
            else if (e.key === 'ArrowUp' && !e.shiftKey) {
                e.preventDefault();
                this.navigateHistory(-1);
            }
            // Flèche bas pour historique suivant  
            else if (e.key === 'ArrowDown' && !e.shiftKey) {
                e.preventDefault();
                this.navigateHistory(1);
            }
        });
    }

    navigateHistory(direction) {
        const input = document.getElementById('console-input');
        if (!input || this.history.length === 0) return;

        this.historyIndex += direction;
        
        if (this.historyIndex < 0) {
            this.historyIndex = 0;
        } else if (this.historyIndex >= this.history.length) {
            this.historyIndex = this.history.length;
            input.value = '';
            return;
        }

        input.value = this.history[this.history.length - 1 - this.historyIndex] || '';
    }

    async executeCommand() {
        const input = document.getElementById('console-input');
        const output = document.getElementById('console-output');
        if (!input || !output) return;

        const code = input.value.trim();
        if (!code) return;

        // Ajouter à l'historique
        this.history.push(code);
        if (this.history.length > this.maxHistory) {
            this.history.shift();
        }
        localStorage.setItem('console-history', JSON.stringify(this.history));
        this.historyIndex = -1;

        // Afficher la commande
        this.appendOutput('input', code);

        // Exécuter via API
        try {
            const response = await this.apiPost('/api/console/execute', { code });
            
            if (response.error) {
                this.appendOutput('error', response.error);
            } else {
                this.appendOutput('output', response.result);
            }
        } catch (error) {
            this.appendOutput('error', `Erreur: ${error.message}`);
        }

        // Vider l'input
        input.value = '';
        
        // Update counter
        const counter = document.getElementById('console-history-count');
        if (counter) {
            counter.textContent = `${this.history.length} commandes dans l'historique`;
        }
    }

    appendOutput(type, content) {
        const output = document.getElementById('console-output');
        if (!output) return;

        const line = document.createElement('div');
        line.className = `console-line console-${type}`;
        line.style.cssText = 'margin-bottom: 0.5rem; padding: 0.25rem 0;';

        const timestamp = new Date().toLocaleTimeString();
        
        if (type === 'input') {
            line.innerHTML = `<span style="color: var(--text-tertiary); font-size: 0.75rem;">[${timestamp}]</span> <span style="color: var(--primary);">❯</span> <span style="color: var(--text-primary);">${this.escapeHtml(content)}</span>`;
        } else if (type === 'output') {
            const formatted = typeof content === 'object' ? JSON.stringify(content, null, 2) : content;
            line.innerHTML = `<span style="color: var(--text-tertiary); font-size: 0.75rem;">[${timestamp}]</span> <span style="color: var(--success);">←</span> <pre style="margin: 0; white-space: pre-wrap; color: var(--text-secondary);">${this.escapeHtml(formatted)}</pre>`;
        } else if (type === 'error') {
            line.innerHTML = `<span style="color: var(--text-tertiary); font-size: 0.75rem;">[${timestamp}]</span> <span style="color: var(--danger);">✗</span> <span style="color: var(--danger);">${this.escapeHtml(content)}</span>`;
        }

        output.appendChild(line);
        output.scrollTop = output.scrollHeight;
    }

    runQuickCommand(cmd) {
        const input = document.getElementById('console-input');
        if (input) {
            input.value = cmd;
            this.executeCommand();
        }
    }

    clearOutput() {
        const output = document.getElementById('console-output');
        if (output) {
            output.innerHTML = '<div style="color: var(--text-tertiary);">Console effacée.</div>';
        }
    }

    exportLogs() {
        const output = document.getElementById('console-output');
        if (!output) return;

        const text = output.innerText;
        const blob = new Blob([text], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `console-${new Date().toISOString().slice(0, 10)}.txt`;
        a.click();
        URL.revokeObjectURL(url);
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('console', ConsoleSection);
}
