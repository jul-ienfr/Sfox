/**
 * FormHelper - Utilitaires pour la gestion des formulaires
 * 
 * Fonctionnalités:
 * - Extraction de données de formulaire
 * - Validation
 * - Sérialisation/désérialisation
 * - Gestion des états (dirty, pristine)
 */

const FormHelper = {
    /**
     * Extrait les données d'un formulaire en objet
     * @param {HTMLFormElement|string} form - Formulaire ou sélecteur
     * @returns {object}
     */
    getData(form) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form) return {};
        
        const formData = new FormData(form);
        const data = {};
        
        // Extraire les valeurs
        for (const [key, value] of formData.entries()) {
            // Support des noms avec brackets (array notation)
            if (key.endsWith('[]')) {
                const arrayKey = key.slice(0, -2);
                if (!data[arrayKey]) data[arrayKey] = [];
                data[arrayKey].push(value);
            } else if (key.includes('[')) {
                // Notation object: field[subfield]
                const matches = key.match(/^([^\[]+)\[([^\]]+)\]$/);
                if (matches) {
                    const [, objKey, subKey] = matches;
                    if (!data[objKey]) data[objKey] = {};
                    data[objKey][subKey] = value;
                } else {
                    data[key] = value;
                }
            } else {
                data[key] = value;
            }
        }
        
        // Gérer les checkboxes non cochées
        form.querySelectorAll('input[type="checkbox"]').forEach(cb => {
            const name = cb.name.replace('[]', '');
            if (cb.name.endsWith('[]')) {
                // Checkbox array - déjà géré si coché
            } else if (!formData.has(cb.name)) {
                data[cb.name] = false;
            } else if (formData.get(cb.name) === 'on') {
                data[cb.name] = true;
            }
        });
        
        // Convertir les nombres
        form.querySelectorAll('input[type="number"], input[type="range"]').forEach(input => {
            if (data[input.name] !== undefined && data[input.name] !== '') {
                data[input.name] = parseFloat(data[input.name]);
            }
        });
        
        return data;
    },
    
    /**
     * Remplit un formulaire avec des données
     * @param {HTMLFormElement|string} form - Formulaire ou sélecteur
     * @param {object} data - Données à remplir
     */
    setData(form, data) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form || !data) return;
        
        for (const [key, value] of Object.entries(data)) {
            const elements = form.querySelectorAll(`[name="${key}"], [name="${key}[]"]`);
            
            elements.forEach(el => {
                if (el.type === 'checkbox') {
                    if (Array.isArray(value)) {
                        el.checked = value.includes(el.value);
                    } else {
                        el.checked = Boolean(value);
                    }
                } else if (el.type === 'radio') {
                    el.checked = el.value === String(value);
                } else if (el.tagName === 'SELECT' && el.multiple) {
                    const values = Array.isArray(value) ? value : [value];
                    [...el.options].forEach(opt => {
                        opt.selected = values.includes(opt.value);
                    });
                } else {
                    el.value = value ?? '';
                }
            });
        }
    },
    
    /**
     * Réinitialise un formulaire
     * @param {HTMLFormElement|string} form
     */
    reset(form) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (form) {
            form.reset();
        }
    },
    
    /**
     * Vérifie si un formulaire est valide (validation HTML5)
     * @param {HTMLFormElement|string} form
     * @returns {boolean}
     */
    isValid(form) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        return form?.checkValidity() ?? false;
    },
    
    /**
     * Valide un formulaire avec règles custom
     * @param {HTMLFormElement|string} form
     * @param {object} rules - Règles de validation
     * @returns {object} { valid: boolean, errors: { field: message } }
     */
    validate(form, rules) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        const data = this.getData(form);
        const errors = {};
        
        for (const [field, fieldRules] of Object.entries(rules)) {
            const value = data[field];
            
            // Required
            if (fieldRules.required && (value === undefined || value === '' || value === null)) {
                errors[field] = fieldRules.message || `${field} est requis`;
                continue;
            }
            
            // Skip autres validations si vide et non required
            if (value === undefined || value === '' || value === null) continue;
            
            // Min length
            if (fieldRules.minLength && String(value).length < fieldRules.minLength) {
                errors[field] = fieldRules.message || `${field} doit avoir au moins ${fieldRules.minLength} caractères`;
                continue;
            }
            
            // Max length
            if (fieldRules.maxLength && String(value).length > fieldRules.maxLength) {
                errors[field] = fieldRules.message || `${field} doit avoir au plus ${fieldRules.maxLength} caractères`;
                continue;
            }
            
            // Min value
            if (fieldRules.min !== undefined && Number(value) < fieldRules.min) {
                errors[field] = fieldRules.message || `${field} doit être au moins ${fieldRules.min}`;
                continue;
            }
            
            // Max value
            if (fieldRules.max !== undefined && Number(value) > fieldRules.max) {
                errors[field] = fieldRules.message || `${field} doit être au plus ${fieldRules.max}`;
                continue;
            }
            
            // Pattern
            if (fieldRules.pattern && !fieldRules.pattern.test(String(value))) {
                errors[field] = fieldRules.message || `${field} est invalide`;
                continue;
            }
            
            // Email
            if (fieldRules.email) {
                const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
                if (!emailPattern.test(String(value))) {
                    errors[field] = fieldRules.message || `${field} doit être un email valide`;
                    continue;
                }
            }
            
            // URL
            if (fieldRules.url) {
                try {
                    new URL(String(value));
                } catch {
                    errors[field] = fieldRules.message || `${field} doit être une URL valide`;
                    continue;
                }
            }
            
            // Custom validator
            if (fieldRules.validator && typeof fieldRules.validator === 'function') {
                const result = fieldRules.validator(value, data);
                if (result !== true) {
                    errors[field] = result || fieldRules.message || `${field} est invalide`;
                }
            }
        }
        
        return {
            valid: Object.keys(errors).length === 0,
            errors
        };
    },
    
    /**
     * Affiche les erreurs de validation sur un formulaire
     * @param {HTMLFormElement|string} form
     * @param {object} errors - { field: message }
     */
    showErrors(form, errors) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form) return;
        
        // Effacer les erreurs précédentes
        this.clearErrors(form);
        
        // Afficher les nouvelles erreurs
        for (const [field, message] of Object.entries(errors)) {
            const input = form.querySelector(`[name="${field}"]`);
            if (input) {
                input.classList.add('is-invalid');
                
                // Créer le message d'erreur
                const errorEl = document.createElement('div');
                errorEl.className = 'form-error-message';
                errorEl.style.cssText = 'color: #ef4444; font-size: 0.85rem; margin-top: 0.25rem;';
                errorEl.textContent = message;
                
                // Insérer après l'input
                input.parentNode.insertBefore(errorEl, input.nextSibling);
            }
        }
    },
    
    /**
     * Efface les erreurs affichées
     * @param {HTMLFormElement|string} form
     */
    clearErrors(form) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form) return;
        
        form.querySelectorAll('.is-invalid').forEach(el => {
            el.classList.remove('is-invalid');
        });
        
        form.querySelectorAll('.form-error-message').forEach(el => {
            el.remove();
        });
    },
    
    /**
     * Sérialise un formulaire en query string
     * @param {HTMLFormElement|string} form
     * @returns {string}
     */
    serialize(form) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form) return '';
        
        return new URLSearchParams(new FormData(form)).toString();
    },
    
    /**
     * Vérifie si un formulaire a été modifié
     * @param {HTMLFormElement|string} form
     * @param {object} originalData - Données originales
     * @returns {boolean}
     */
    isDirty(form, originalData) {
        const currentData = this.getData(form);
        return JSON.stringify(currentData) !== JSON.stringify(originalData);
    },
    
    /**
     * Désactive/active un formulaire
     * @param {HTMLFormElement|string} form
     * @param {boolean} disabled
     */
    setDisabled(form, disabled = true) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form) return;
        
        const elements = form.querySelectorAll('input, select, textarea, button');
        elements.forEach(el => {
            el.disabled = disabled;
        });
    },
    
    /**
     * Met le focus sur le premier élément invalide
     * @param {HTMLFormElement|string} form
     */
    focusFirstInvalid(form) {
        if (typeof form === 'string') {
            form = document.querySelector(form);
        }
        
        if (!form) return;
        
        const invalid = form.querySelector(':invalid, .is-invalid');
        if (invalid) {
            invalid.focus();
            invalid.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }
};

// Ajouter les styles pour les erreurs
const style = document.createElement('style');
style.textContent = `
    .is-invalid {
        border-color: #ef4444 !important;
    }
    
    .is-invalid:focus {
        box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.1) !important;
    }
`;
document.head.appendChild(style);

// Export global
window.FormHelper = FormHelper;

// Export ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = FormHelper;
}
