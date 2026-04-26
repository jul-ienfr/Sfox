/**
 * ModalManager - Gestionnaire de modals réutilisable
 * 
 * Fournit une API simple pour créer des modals:
 * - Modals de base (titre, contenu, footer)
 * - Modals de confirmation
 * - Modals de formulaire
 * - Gestion du focus et accessibilité
 * 
 * Usage:
 *   // Modal simple
 *   ModalManager.show({
 *       title: 'Mon titre',
 *       content: '<p>Contenu HTML</p>',
 *       footer: '<button onclick="ModalManager.close()">Fermer</button>'
 *   });
 *   
 *   // Confirmation
 *   const confirmed = await ModalManager.confirm('Êtes-vous sûr ?');
 *   
 *   // Formulaire
 *   const result = await ModalManager.form({
 *       title: 'Ajouter',
 *       fields: [
 *           { name: 'nom', label: 'Nom', required: true },
 *           { name: 'email', label: 'Email', type: 'email' }
 *       ]
 *   });
 */

const ModalManager = {
    _stack: [],
    _zIndex: 10000,
    
    /**
     * Affiche un modal
     * @param {object} options - Options du modal
     * @returns {string} ID du modal créé
     */
    show(options = {}) {
        const {
            id = `modal-${Date.now()}`,
            title = '',
            content = '',
            footer = null,
            size = 'medium', // small, medium, large, full
            closable = true,
            onClose = null,
            className = ''
        } = options;
        
        // Tailles en pixels
        const sizes = {
            small: '400px',
            medium: '600px',
            large: '900px',
            full: '95vw'
        };
        
        const maxWidth = sizes[size] || sizes.medium;
        
        // Créer le modal
        const modal = document.createElement('div');
        modal.className = `modal-overlay ${className}`;
        modal.id = id;
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0, 0, 0, 0.5);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: ${this._zIndex + this._stack.length};
            animation: fadeIn 0.15s ease-out;
        `;
        
        modal.innerHTML = `
            <div class="modal-content" style="
                background: var(--bg-primary, white);
                border-radius: 12px;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
                max-width: ${maxWidth};
                width: 90%;
                max-height: 90vh;
                display: flex;
                flex-direction: column;
                animation: slideUp 0.2s ease-out;
            ">
                ${title ? `
                <div class="modal-header" style="
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    padding: 1rem 1.5rem;
                    border-bottom: 1px solid var(--border-color, #e5e7eb);
                ">
                    <h3 style="margin: 0; font-size: 1.1rem;">${title}</h3>
                    ${closable ? `
                        <button class="modal-close-btn" style="
                            background: none;
                            border: none;
                            font-size: 1.5rem;
                            cursor: pointer;
                            padding: 0;
                            line-height: 1;
                            opacity: 0.6;
                        " aria-label="Fermer">&times;</button>
                    ` : ''}
                </div>
                ` : ''}
                
                <div class="modal-body" style="
                    padding: 1.5rem;
                    overflow-y: auto;
                    flex: 1;
                ">
                    ${content}
                </div>
                
                ${footer ? `
                <div class="modal-footer" style="
                    display: flex;
                    gap: 0.5rem;
                    justify-content: flex-end;
                    padding: 1rem 1.5rem;
                    border-top: 1px solid var(--border-color, #e5e7eb);
                ">
                    ${footer}
                </div>
                ` : ''}
            </div>
        `;
        
        // Event listeners
        if (closable) {
            // Fermer sur clic backdrop
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    this.close(id);
                }
            });
            
            // Fermer sur bouton X
            modal.querySelector('.modal-close-btn')?.addEventListener('click', () => {
                this.close(id);
            });
            
            // Fermer sur Escape
            const escHandler = (e) => {
                if (e.key === 'Escape' && this._stack[this._stack.length - 1] === id) {
                    this.close(id);
                }
            };
            document.addEventListener('keydown', escHandler);
            modal._escHandler = escHandler;
        }
        
        // Stocker le callback onClose
        modal._onClose = onClose;
        
        // Ajouter au DOM
        document.body.appendChild(modal);
        this._stack.push(id);
        
        // Focus sur le premier élément focusable
        setTimeout(() => {
            const focusable = modal.querySelector('input, button, select, textarea, [tabindex]:not([tabindex="-1"])');
            focusable?.focus();
        }, 100);
        
        // Empêcher le scroll du body
        if (this._stack.length === 1) {
            document.body.style.overflow = 'hidden';
        }
        
        return id;
    },
    
    /**
     * Ferme un modal (ou le dernier si pas d'ID)
     * @param {string} id - ID du modal à fermer
     */
    close(id = null) {
        const modalId = id || this._stack[this._stack.length - 1];
        if (!modalId) return;
        
        const modal = document.getElementById(modalId);
        if (!modal) return;
        
        // Animation de fermeture
        modal.style.animation = 'fadeOut 0.15s ease-in forwards';
        modal.querySelector('.modal-content').style.animation = 'slideDown 0.15s ease-in forwards';
        
        setTimeout(() => {
            // Callback onClose
            if (modal._onClose) {
                modal._onClose();
            }
            
            // Retirer le handler Escape
            if (modal._escHandler) {
                document.removeEventListener('keydown', modal._escHandler);
            }
            
            // Retirer du DOM
            modal.remove();
            
            // Retirer de la stack
            const index = this._stack.indexOf(modalId);
            if (index > -1) {
                this._stack.splice(index, 1);
            }
            
            // Restaurer le scroll si c'était le dernier modal
            if (this._stack.length === 0) {
                document.body.style.overflow = '';
            }
        }, 150);
    },
    
    /**
     * Ferme tous les modals
     */
    closeAll() {
        [...this._stack].reverse().forEach(id => this.close(id));
    },
    
    /**
     * Modal de confirmation
     * @param {string} message - Message de confirmation
     * @param {object} options - Options additionnelles
     * @returns {Promise<boolean>}
     */
    async confirm(message, options = {}) {
        return new Promise((resolve) => {
            const {
                title = 'Confirmation',
                confirmText = 'Confirmer',
                cancelText = 'Annuler',
                confirmClass = 'btn-primary',
                danger = false
            } = options;
            
            const id = this.show({
                title,
                content: `<p style="margin: 0;">${message}</p>`,
                footer: `
                    <button class="btn btn-secondary" data-action="cancel">${cancelText}</button>
                    <button class="btn ${danger ? 'btn-danger' : confirmClass}" data-action="confirm">${confirmText}</button>
                `,
                size: 'small',
                closable: true,
                onClose: () => resolve(false)
            });
            
            const modal = document.getElementById(id);
            modal.querySelector('[data-action="cancel"]')?.addEventListener('click', () => {
                this.close(id);
                resolve(false);
            });
            modal.querySelector('[data-action="confirm"]')?.addEventListener('click', () => {
                this.close(id);
                resolve(true);
            });
        });
    },
    
    /**
     * Modal d'alerte
     * @param {string} message - Message
     * @param {object} options - Options
     * @returns {Promise<void>}
     */
    async alert(message, options = {}) {
        return new Promise((resolve) => {
            const {
                title = 'Information',
                buttonText = 'OK',
                type = 'info' // info, success, warning, error
            } = options;
            
            const icons = {
                info: 'ℹ️',
                success: '✅',
                warning: '⚠️',
                error: '❌'
            };
            
            const id = this.show({
                title,
                content: `
                    <div style="text-align: center;">
                        <div style="font-size: 2rem; margin-bottom: 1rem;">${icons[type] || icons.info}</div>
                        <p style="margin: 0;">${message}</p>
                    </div>
                `,
                footer: `<button class="btn btn-primary" data-action="ok">${buttonText}</button>`,
                size: 'small',
                closable: true,
                onClose: () => resolve()
            });
            
            const modal = document.getElementById(id);
            modal.querySelector('[data-action="ok"]')?.addEventListener('click', () => {
                this.close(id);
                resolve();
            });
        });
    },
    
    /**
     * Modal de formulaire
     * @param {object} options - Configuration du formulaire
     * @returns {Promise<object|null>} Données du formulaire ou null si annulé
     */
    async form(options = {}) {
        return new Promise((resolve) => {
            const {
                title = 'Formulaire',
                fields = [],
                submitText = 'Valider',
                cancelText = 'Annuler',
                size = 'medium',
                validate = null // Fonction de validation custom
            } = options;
            
            // Générer les champs du formulaire
            const fieldsHtml = fields.map(field => {
                const {
                    name,
                    label,
                    type = 'text',
                    value = '',
                    placeholder = '',
                    required = false,
                    options: fieldOptions = [],
                    rows = 3,
                    min,
                    max,
                    step
                } = field;
                
                let inputHtml = '';
                
                switch (type) {
                    case 'select':
                        inputHtml = `
                            <select name="${name}" class="form-input" ${required ? 'required' : ''}>
                                ${fieldOptions.map(opt => `
                                    <option value="${opt.value}" ${opt.value === value ? 'selected' : ''}>
                                        ${opt.label}
                                    </option>
                                `).join('')}
                            </select>
                        `;
                        break;
                        
                    case 'textarea':
                        inputHtml = `
                            <textarea name="${name}" class="form-input" rows="${rows}"
                                placeholder="${placeholder}" ${required ? 'required' : ''}>${value}</textarea>
                        `;
                        break;
                        
                    case 'checkbox':
                        inputHtml = `
                            <label style="display: flex; align-items: center; gap: 0.5rem;">
                                <input type="checkbox" name="${name}" ${value ? 'checked' : ''}>
                                ${label}
                            </label>
                        `;
                        return `<div class="form-group">${inputHtml}</div>`;
                        
                    default:
                        const attrs = [];
                        if (min !== undefined) attrs.push(`min="${min}"`);
                        if (max !== undefined) attrs.push(`max="${max}"`);
                        if (step !== undefined) attrs.push(`step="${step}"`);
                        
                        inputHtml = `
                            <input type="${type}" name="${name}" class="form-input"
                                value="${value}" placeholder="${placeholder}"
                                ${required ? 'required' : ''} ${attrs.join(' ')}>
                        `;
                }
                
                return `
                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: block; margin-bottom: 0.25rem; font-weight: 500;">
                            ${label}${required ? ' <span style="color: red;">*</span>' : ''}
                        </label>
                        ${inputHtml}
                    </div>
                `;
            }).join('');
            
            const id = this.show({
                title,
                content: `<form id="modal-form">${fieldsHtml}</form>`,
                footer: `
                    <button type="button" class="btn btn-secondary" data-action="cancel">${cancelText}</button>
                    <button type="submit" form="modal-form" class="btn btn-primary">${submitText}</button>
                `,
                size,
                closable: true,
                onClose: () => resolve(null)
            });
            
            const modal = document.getElementById(id);
            const form = modal.querySelector('#modal-form');
            
            // Cancel
            modal.querySelector('[data-action="cancel"]')?.addEventListener('click', () => {
                this.close(id);
                resolve(null);
            });
            
            // Submit
            form?.addEventListener('submit', async (e) => {
                e.preventDefault();
                
                const formData = new FormData(form);
                const data = {};
                
                for (const [key, value] of formData.entries()) {
                    data[key] = value;
                }
                
                // Gérer les checkboxes
                form.querySelectorAll('input[type="checkbox"]').forEach(cb => {
                    data[cb.name] = cb.checked;
                });
                
                // Validation custom
                if (validate) {
                    const error = await validate(data);
                    if (error) {
                        // Afficher l'erreur
                        const errorDiv = form.querySelector('.form-error') || document.createElement('div');
                        errorDiv.className = 'form-error';
                        errorDiv.style.cssText = 'color: red; margin-bottom: 1rem; padding: 0.5rem; background: #fee; border-radius: 4px;';
                        errorDiv.textContent = error;
                        if (!form.querySelector('.form-error')) {
                            form.insertBefore(errorDiv, form.firstChild);
                        }
                        return;
                    }
                }
                
                this.close(id);
                resolve(data);
            });
        });
    },
    
    /**
     * Modal de prompt (input simple)
     * @param {string} message - Message
     * @param {object} options - Options
     * @returns {Promise<string|null>}
     */
    async prompt(message, options = {}) {
        const {
            title = 'Saisie',
            defaultValue = '',
            placeholder = '',
            type = 'text',
            required = true
        } = options;
        
        const result = await this.form({
            title,
            fields: [
                { name: 'value', label: message, type, value: defaultValue, placeholder, required }
            ],
            size: 'small'
        });
        
        return result?.value ?? null;
    }
};

// Ajouter les animations CSS
const style = document.createElement('style');
style.textContent = `
    @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
    }
    @keyframes fadeOut {
        from { opacity: 1; }
        to { opacity: 0; }
    }
    @keyframes slideUp {
        from { transform: translateY(20px); opacity: 0; }
        to { transform: translateY(0); opacity: 1; }
    }
    @keyframes slideDown {
        from { transform: translateY(0); opacity: 1; }
        to { transform: translateY(20px); opacity: 0; }
    }
    
    .modal-content .form-input {
        width: 100%;
        padding: 0.5rem 0.75rem;
        border: 1px solid var(--border-color, #e5e7eb);
        border-radius: 6px;
        font-size: 0.95rem;
        background: var(--bg-secondary, #f9fafb);
    }
    
    .modal-content .form-input:focus {
        outline: none;
        border-color: var(--color-primary, #3b82f6);
        box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
    }
`;
document.head.appendChild(style);

// Export global
window.ModalManager = ModalManager;

// Export ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = ModalManager;
}
