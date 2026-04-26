/**
 * Debugger Section - Debugger pas à pas
 * Permet de débugger les scripts avec breakpoints et inspection
 * @extends SectionBase
 */

class DebuggerSection extends SectionBase {
    constructor(container) {
        super(container, 'debugger', {
            autoRefresh: false
        });
        this.breakpoints = [];
        this.currentLine = null;
        this.isPaused = false;
        this.callStack = [];
        this.variables = {};
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/debugger/status');
            this.isPaused = response.paused || false;
            this.currentLine = response.currentLine || null;
            this.callStack = response.callStack || [];
            this.variables = response.variables || {};
        } catch (e) {
            // Debugger non actif
        }
    }

    renderContent() {
        return `
            <div class="debugger-container" style="display: grid; grid-template-columns: 1fr 350px; gap: 1rem; height: calc(100vh - 300px); min-height: 500px;">
                <!-- Panel Principal -->
                <div style="display: flex; flex-direction: column; gap: 1rem;">
                    <!-- Toolbar -->
                    <div class="card" style="flex-shrink: 0;">
                        <div class="card-body" style="padding: 0.75rem;">
                            <div style="display: flex; align-items: center; gap: 0.5rem;">
                                <button class="btn btn-${this.isPaused ? 'success' : 'secondary'}" onclick="window.debuggerSection.resume()" ${!this.isPaused ? 'disabled' : ''}>
                                    ▶️ Resume
                                </button>
                                <button class="btn btn-secondary" onclick="window.debuggerSection.pause()" ${this.isPaused ? 'disabled' : ''}>
                                    ⏸️ Pause
                                </button>
                                <div style="width: 1px; height: 24px; background: var(--border-color);"></div>
                                <button class="btn btn-secondary" onclick="window.debuggerSection.stepOver()" ${!this.isPaused ? 'disabled' : ''} title="Step Over (F10)">
                                    ⏭️ Over
                                </button>
                                <button class="btn btn-secondary" onclick="window.debuggerSection.stepInto()" ${!this.isPaused ? 'disabled' : ''} title="Step Into (F11)">
                                    ⤵️ Into
                                </button>
                                <button class="btn btn-secondary" onclick="window.debuggerSection.stepOut()" ${!this.isPaused ? 'disabled' : ''} title="Step Out (Shift+F11)">
                                    ⤴️ Out
                                </button>
                                <div style="flex: 1;"></div>
                                <span class="badge ${this.isPaused ? 'badge-warning' : 'badge-success'}">
                                    ${this.isPaused ? '⏸️ Paused' : '▶️ Running'}
                                </span>
                            </div>
                        </div>
                    </div>

                    <!-- Code Editor / Viewer -->
                    <div class="card" style="flex: 1; display: flex; flex-direction: column;">
                        <div class="card-header">
                            <div class="card-title">📝 Source Code</div>
                            <select id="debugger-file-select" class="form-control" style="width: 200px;" onchange="window.debuggerSection.loadFile(this.value)">
                                <option value="">Sélectionner un fichier...</option>
                            </select>
                        </div>
                        <div class="card-body" style="flex: 1; padding: 0; overflow: hidden;">
                            <div id="debugger-code-view" class="code-view" style="height: 100%; overflow: auto; font-family: 'Monaco', 'Menlo', 'Consolas', monospace; font-size: 0.85rem;">
                                <div style="padding: 2rem; text-align: center; color: var(--text-tertiary);">
                                    <p>🔍 Debugger SwiftFox</p>
                                    <p style="font-size: 0.8rem;">Sélectionnez un fichier ou démarrez une session de debug</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Panel Latéral -->
                <div style="display: flex; flex-direction: column; gap: 1rem;">
                    <!-- Breakpoints -->
                    <div class="card" style="flex-shrink: 0;">
                        <div class="card-header">
                            <div class="card-title">🔴 Breakpoints</div>
                            <button class="btn btn-small btn-danger" onclick="window.debuggerSection.clearBreakpoints()">Clear</button>
                        </div>
                        <div class="card-body" style="max-height: 150px; overflow-y: auto;">
                            ${this.renderBreakpoints()}
                        </div>
                    </div>

                    <!-- Call Stack -->
                    <div class="card" style="flex-shrink: 0;">
                        <div class="card-header">
                            <div class="card-title">📚 Call Stack</div>
                        </div>
                        <div class="card-body" style="max-height: 150px; overflow-y: auto;">
                            ${this.renderCallStack()}
                        </div>
                    </div>

                    <!-- Variables -->
                    <div class="card" style="flex: 1; min-height: 200px;">
                        <div class="card-header">
                            <div class="card-title">📦 Variables</div>
                            <button class="btn btn-small btn-secondary" onclick="window.debuggerSection.refreshVariables()">🔄</button>
                        </div>
                        <div class="card-body" id="debugger-variables" style="overflow-y: auto;">
                            ${this.renderVariables()}
                        </div>
                    </div>

                    <!-- Watch Expressions -->
                    <div class="card" style="flex-shrink: 0;">
                        <div class="card-header">
                            <div class="card-title">👁️ Watch</div>
                            <button class="btn btn-small btn-secondary" onclick="window.debuggerSection.addWatch()">+</button>
                        </div>
                        <div class="card-body" id="debugger-watch" style="max-height: 120px; overflow-y: auto;">
                            <div style="color: var(--text-tertiary); font-size: 0.8rem;">
                                Cliquez + pour ajouter une expression
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderBreakpoints() {
        if (this.breakpoints.length === 0) {
            return '<div style="color: var(--text-tertiary); font-size: 0.8rem;">Aucun breakpoint</div>';
        }

        return this.breakpoints.map((bp, i) => `
            <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.25rem 0; border-bottom: 1px solid var(--border-color);">
                <input type="checkbox" ${bp.enabled ? 'checked' : ''} onchange="window.debuggerSection.toggleBreakpoint(${i})">
                <span style="color: var(--danger);">●</span>
                <span style="flex: 1; font-size: 0.8rem; font-family: monospace;">${bp.file}:${bp.line}</span>
                <button class="btn-icon" style="font-size: 0.8rem;" onclick="window.debuggerSection.removeBreakpoint(${i})">✕</button>
            </div>
        `).join('');
    }

    renderCallStack() {
        if (this.callStack.length === 0) {
            return '<div style="color: var(--text-tertiary); font-size: 0.8rem;">Pas d\'appels en cours</div>';
        }

        return this.callStack.map((frame, i) => `
            <div style="padding: 0.25rem 0; border-bottom: 1px solid var(--border-color); cursor: pointer;" 
                 onclick="window.debuggerSection.goToFrame(${i})"
                 class="${i === 0 ? 'active-frame' : ''}">
                <span style="color: var(--primary); font-family: monospace; font-size: 0.8rem;">${frame.function || 'anonymous'}</span>
                <span style="color: var(--text-tertiary); font-size: 0.75rem;"> @ ${frame.file}:${frame.line}</span>
            </div>
        `).join('');
    }

    renderVariables() {
        const keys = Object.keys(this.variables);
        if (keys.length === 0) {
            return '<div style="color: var(--text-tertiary); font-size: 0.8rem;">Aucune variable</div>';
        }

        return keys.map(key => {
            const val = this.variables[key];
            const type = typeof val;
            const displayVal = type === 'object' ? JSON.stringify(val).substring(0, 50) : String(val);
            
            return `
                <div style="padding: 0.25rem 0; border-bottom: 1px solid var(--border-color);">
                    <span style="color: var(--primary); font-family: monospace; font-size: 0.8rem;">${key}</span>
                    <span style="color: var(--text-tertiary);">:</span>
                    <span style="color: ${this.getTypeColor(type)}; font-family: monospace; font-size: 0.8rem;"> ${this.escapeHtml(displayVal)}</span>
                </div>
            `;
        }).join('');
    }

    getTypeColor(type) {
        switch (type) {
            case 'string': return 'var(--success)';
            case 'number': return 'var(--info)';
            case 'boolean': return 'var(--warning)';
            case 'object': return 'var(--primary)';
            default: return 'var(--text-secondary)';
        }
    }

    afterRender() {
        window.debuggerSection = this;
        this.setupKeyboardShortcuts();
    }

    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            if (e.key === 'F10') {
                e.preventDefault();
                this.stepOver();
            } else if (e.key === 'F11' && !e.shiftKey) {
                e.preventDefault();
                this.stepInto();
            } else if (e.key === 'F11' && e.shiftKey) {
                e.preventDefault();
                this.stepOut();
            } else if (e.key === 'F5') {
                e.preventDefault();
                this.isPaused ? this.resume() : this.pause();
            }
        });
    }

    async resume() {
        try {
            await this.apiPost('/api/debugger/resume');
            this.isPaused = false;
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    async pause() {
        try {
            await this.apiPost('/api/debugger/pause');
            this.isPaused = true;
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    async stepOver() {
        try {
            await this.apiPost('/api/debugger/step-over');
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    async stepInto() {
        try {
            await this.apiPost('/api/debugger/step-into');
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    async stepOut() {
        try {
            await this.apiPost('/api/debugger/step-out');
            this.refresh();
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    toggleBreakpoint(index) {
        if (this.breakpoints[index]) {
            this.breakpoints[index].enabled = !this.breakpoints[index].enabled;
            this.refresh();
        }
    }

    removeBreakpoint(index) {
        this.breakpoints.splice(index, 1);
        this.refresh();
    }

    clearBreakpoints() {
        this.breakpoints = [];
        this.refresh();
    }

    async refreshVariables() {
        try {
            const response = await this.apiGet('/api/debugger/variables');
            this.variables = response.variables || {};
            const container = document.getElementById('debugger-variables');
            if (container) {
                container.innerHTML = this.renderVariables();
            }
        } catch (e) {
            this.showNotification('error', e.message);
        }
    }

    addWatch() {
        const expr = prompt('Expression à surveiller:');
        if (expr) {
            // TODO: Implement watch expressions
            this.showNotification('info', `Watch ajouté: ${expr}`);
        }
    }

    goToFrame(index) {
        if (this.callStack[index]) {
            this.loadFile(this.callStack[index].file, this.callStack[index].line);
        }
    }

    async loadFile(filename, line = null) {
        if (!filename) return;
        
        const codeView = document.getElementById('debugger-code-view');
        if (!codeView) return;

        try {
            const response = await this.apiGet(`/api/debugger/file?name=${encodeURIComponent(filename)}`);
            const lines = (response.content || '').split('\n');
            
            codeView.innerHTML = lines.map((content, i) => {
                const lineNum = i + 1;
                const isCurrentLine = line && lineNum === line;
                const hasBreakpoint = this.breakpoints.some(bp => bp.file === filename && bp.line === lineNum);
                
                return `
                    <div class="code-line ${isCurrentLine ? 'current-line' : ''}" 
                         style="display: flex; padding: 0 0.5rem; ${isCurrentLine ? 'background: rgba(255, 200, 0, 0.2);' : ''}"
                         ondblclick="window.debuggerSection.toggleBreakpointAtLine('${filename}', ${lineNum})">
                        <span class="line-gutter" style="width: 50px; color: var(--text-tertiary); text-align: right; padding-right: 1rem; user-select: none;">
                            ${hasBreakpoint ? '<span style="color: var(--danger);">●</span>' : ''} ${lineNum}
                        </span>
                        <span class="line-content" style="flex: 1; white-space: pre;">${this.escapeHtml(content)}</span>
                    </div>
                `;
            }).join('');

            if (line) {
                const lineElement = codeView.querySelector(`.code-line:nth-child(${line})`);
                if (lineElement) {
                    lineElement.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
            }
        } catch (e) {
            codeView.innerHTML = `<div style="padding: 1rem; color: var(--danger);">Erreur: ${e.message}</div>`;
        }
    }

    toggleBreakpointAtLine(file, line) {
        const existingIndex = this.breakpoints.findIndex(bp => bp.file === file && bp.line === line);
        
        if (existingIndex >= 0) {
            this.breakpoints.splice(existingIndex, 1);
        } else {
            this.breakpoints.push({ file, line, enabled: true });
        }
        
        this.refresh();
    }
}

// Auto-register
if (window.SectionRegistry) {
    window.SectionRegistry.register('debugger', DebuggerSection);
}
