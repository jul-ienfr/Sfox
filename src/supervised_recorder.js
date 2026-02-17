/**
 * supervised_recorder.js
 *
 * Script JavaScript pur injecte dans la page pendant le mode supervise.
 * Capture les corrections humaines (isTrusted === true) par rapport aux actions du bot.
 * Lu par Python avec Path.read_text() puis injecte via page.evaluate().
 */
(function () {
    // ===== Protection contre la double injection =====
    if (window._supervisedRecorderInstalled) {
        console.log('[SUPERVISED] Deja installe sur cette page');
        return;
    }
    window._supervisedRecorderInstalled = true;

    // ===== Stockage global =====
    window._supervisedEvents = [];
    window._botActions = [];

    console.log('[SUPERVISED] Installation sur:', window.location.href);

    // ===== Debounce map: element -> timeout id =====
    var _debounceTimers = new Map();
    var DEBOUNCE_DELAY = 300;

    // ===== Compteurs pour le summary =====
    var _stats = {
        total_bot_actions: 0,
        bot_actions_success: 0,
        bot_actions_failed: 0,
        human_corrections: 0,
        human_new_fields: 0,
        human_clicks: 0,
        human_pastes: 0,
        human_changes: 0,
        start_time: Date.now()
    };

    // =========================================================================
    //  SELECTEUR CSS - getSelector(el)
    //  Priorite : data-testid > #id > [name="..."] > [autocomplete="..."] > CSS path
    // =========================================================================
    function getSelector(el) {
        if (!el || el.nodeType !== Node.ELEMENT_NODE) return 'unknown';

        try {
            // 1. data-testid (priorite Playwright)
            var testid = el.getAttribute('data-testid');
            if (testid) {
                return '[data-testid="' + testid.replace(/"/g, '\\"') + '"]';
            }

            // 2. id (si present et pas trop dynamique)
            if (el.id && !el.id.match(/\d{5,}/)) {
                return '#' + CSS.escape(el.id);
            }

            // 3. name attribute
            var name = el.getAttribute('name');
            if (name) {
                return el.tagName.toLowerCase() + '[name="' + name.replace(/"/g, '\\"') + '"]';
            }

            // 4. autocomplete attribute
            var autocomplete = el.getAttribute('autocomplete');
            if (autocomplete && autocomplete !== 'off' && autocomplete !== 'on') {
                return el.tagName.toLowerCase() + '[autocomplete="' + autocomplete.replace(/"/g, '\\"') + '"]';
            }

            // 5. CSS path (fallback)
            return buildCssPath(el);
        } catch (e) {
            return 'unknown';
        }
    }

    /**
     * Construit un chemin CSS en remontant le DOM (max 5 niveaux).
     */
    function buildCssPath(el) {
        var path = [];
        var current = el;
        for (var i = 0; i < 5 && current && current.nodeType === Node.ELEMENT_NODE && current !== document.documentElement; i++) {
            var segment = current.tagName.toLowerCase();

            if (current.id && !current.id.match(/\d{5,}/)) {
                segment = '#' + CSS.escape(current.id);
                path.unshift(segment);
                break;
            }

            if (current.className && typeof current.className === 'string') {
                var classes = current.className.trim().split(/\s+/)
                    .filter(function (c) { return c && !c.match(/^[0-9]/); })
                    .slice(0, 3);
                if (classes.length > 0) {
                    segment += '.' + classes.join('.');
                }
            }

            // nth-of-type pour disambiguer
            var sibling = current.previousElementSibling;
            var nth = 1;
            while (sibling) {
                if (sibling.tagName === current.tagName) nth++;
                sibling = sibling.previousElementSibling;
            }
            if (nth > 1) segment += ':nth-of-type(' + nth + ')';

            path.unshift(segment);
            current = current.parentElement;
        }
        return path.join(' > ') || 'unknown';
    }

    // =========================================================================
    //  Extraction des metadonnees d'un element
    // =========================================================================
    function getElementMeta(el) {
        if (!el) return {};
        return {
            element_name: el.getAttribute('name') || null,
            element_id: el.id || null,
            element_type: el.getAttribute('type') || null,
            autocomplete: el.getAttribute('autocomplete') || null,
            placeholder: el.getAttribute('placeholder') || null,
            element_tag: el.tagName ? el.tagName.toLowerCase() : null,
            element_text: (el.textContent || '').trim().replace(/\s+/g, ' ').substring(0, 100) || null,
            element_role: el.getAttribute('role') || null
        };
    }

    // =========================================================================
    //  Recherche dans _botActions par selector ou element DOM
    // =========================================================================
    function findBotActionForElement(el) {
        if (!el) return null;
        var selector = getSelector(el);

        for (var i = window._botActions.length - 1; i >= 0; i--) {
            var ba = window._botActions[i];

            // Match par reference DOM directe
            if (ba._element === el) return ba;

            // Match par selector exact
            if (ba.selector && ba.selector === selector) return ba;

            // Match par name attribute
            var elName = el.getAttribute('name');
            if (elName && ba.field_name && ba.field_name === elName) return ba;

            // Match par id
            if (el.id && ba.selector && ba.selector === '#' + CSS.escape(el.id)) return ba;
        }
        return null;
    }

    // =========================================================================
    //  Ajouter un evenement supervise
    // =========================================================================
    function pushEvent(evt) {
        try {
            window._supervisedEvents.push(evt);
            // Cap memoire : max 500 events, supprimer les 100 plus anciens si depasse
            if (window._supervisedEvents.length > 500) {
                window._supervisedEvents.splice(0, 100);
            }
            console.log('[SUPERVISED_EVENT]' + JSON.stringify(evt));
        } catch (e) {
            console.log('[SUPERVISED] Erreur pushEvent:', e.message);
        }
    }

    // =========================================================================
    //  API exposee a Python
    // =========================================================================

    /**
     * Appele par Python AVANT le remplissage bot d'un champ.
     * @param {string} selector - selecteur CSS du champ cible
     * @param {string} fieldName - nom logique du champ (ex: "email", "first_name")
     * @param {string} value - valeur que le bot va saisir
     */
    window._markBotAction = function (selector, fieldName, value) {
        var el = null;
        try {
            el = document.querySelector(selector);
        } catch (e) { /* selector invalide */ }

        var action = {
            selector: selector,
            field_name: fieldName || null,
            value: value != null ? String(value) : '',
            status: 'pending',
            timestamp_start: Date.now(),
            timestamp_end: null,
            success: null,
            _element: el
        };

        window._botActions.push(action);
        _stats.total_bot_actions++;
        console.log('[SUPERVISED] Bot action marquee:', fieldName, '=', String(value).substring(0, 30));
    };

    /**
     * Appele par Python APRES le remplissage bot d'un champ.
     * @param {string} selector - selecteur CSS du champ
     * @param {boolean} success - true si le remplissage a reussi
     */
    window._markBotActionDone = function (selector, success) {
        for (var i = window._botActions.length - 1; i >= 0; i--) {
            var ba = window._botActions[i];
            if (ba.selector === selector && ba.status === 'pending') {
                ba.status = success ? 'done' : 'failed';
                ba.success = !!success;
                ba.timestamp_end = Date.now();
                if (success) {
                    _stats.bot_actions_success++;
                } else {
                    _stats.bot_actions_failed++;
                }
                console.log('[SUPERVISED] Bot action terminee:', ba.field_name, 'success:', success);
                return;
            }
        }
        console.log('[SUPERVISED] Aucune bot action trouvee pour selector:', selector);
    };

    /**
     * Retourne les corrections humaines en JSON string.
     */
    window._getSupervisedEvents = function () {
        return JSON.stringify(window._supervisedEvents);
    };

    /**
     * Vide les corrections humaines.
     */
    window._clearSupervisedEvents = function () {
        window._supervisedEvents = [];
        console.log('[SUPERVISED] Events effaces');
    };

    /**
     * Retourne un resume statistique en JSON string.
     */
    window._getSupervisedSummary = function () {
        var elapsed = Date.now() - _stats.start_time;
        return JSON.stringify({
            total_bot_actions: _stats.total_bot_actions,
            bot_actions_success: _stats.bot_actions_success,
            bot_actions_failed: _stats.bot_actions_failed,
            human_corrections: _stats.human_corrections,
            human_new_fields: _stats.human_new_fields,
            human_clicks: _stats.human_clicks,
            human_pastes: _stats.human_pastes,
            human_changes: _stats.human_changes,
            total_supervised_events: window._supervisedEvents.length,
            total_bot_tracked: window._botActions.length,
            elapsed_ms: elapsed,
            page_url: window.location.href
        });
    };

    // =========================================================================
    //  LISTENER : input (capture phase) - humain tape dans un champ
    //  Debounce 300ms par element pour ne pas capturer chaque keypress
    // =========================================================================
    document.addEventListener('input', function (e) {
        if (!e.isTrusted) return;

        var el = e.target;
        if (!el) return;

        // Debounce par element
        var existingTimer = _debounceTimers.get(el);
        if (existingTimer) {
            clearTimeout(existingTimer);
        }

        var timerId = setTimeout(function () {
            _debounceTimers.delete(el);

            try {
                var selector = getSelector(el);
                var meta = getElementMeta(el);
                var humanValue = el.value || '';
                var botAction = findBotActionForElement(el);

                var evt;

                if (botAction) {
                    // Le bot avait rempli ce champ -> correction humaine
                    evt = {
                        type: 'human_correction',
                        action: 'correction',
                        selector: selector,
                        timestamp: Date.now(),
                        isTrusted: true,
                        element_name: meta.element_name,
                        element_id: meta.element_id,
                        element_type: meta.element_type,
                        autocomplete: meta.autocomplete,
                        placeholder: meta.placeholder,
                        bot_value: botAction.value,
                        human_value: humanValue,
                        field_name: botAction.field_name,
                        page_url: window.location.href
                    };
                    _stats.human_corrections++;
                } else {
                    // Le bot n'avait PAS rempli ce champ -> nouveau champ
                    evt = {
                        type: 'human_correction',
                        action: 'new_field',
                        selector: selector,
                        timestamp: Date.now(),
                        isTrusted: true,
                        element_name: meta.element_name,
                        element_id: meta.element_id,
                        element_type: meta.element_type,
                        autocomplete: meta.autocomplete,
                        placeholder: meta.placeholder,
                        bot_value: null,
                        human_value: humanValue,
                        field_name: meta.element_name || meta.element_id || null,
                        page_url: window.location.href
                    };
                    _stats.human_new_fields++;
                }

                pushEvent(evt);
            } catch (err) {
                console.log('[SUPERVISED] Erreur input handler:', err.message);
            }
        }, DEBOUNCE_DELAY);

        _debounceTimers.set(el, timerId);
    }, true);

    // =========================================================================
    //  LISTENER : click (capture phase) - humain clique
    // =========================================================================
    document.addEventListener('click', function (e) {
        if (!e.isTrusted) return;

        try {
            var el = e.target;
            if (!el) return;

            var selector = getSelector(el);
            var meta = getElementMeta(el);

            var evt = {
                type: 'human_click',
                action: 'click',
                selector: selector,
                timestamp: Date.now(),
                isTrusted: true,
                element_name: meta.element_name,
                element_id: meta.element_id,
                element_type: meta.element_type,
                autocomplete: meta.autocomplete,
                placeholder: meta.placeholder,
                element_tag: meta.element_tag,
                element_text: meta.element_text,
                element_role: meta.element_role,
                position: {
                    clientX: e.clientX,
                    clientY: e.clientY,
                    pageX: e.pageX,
                    pageY: e.pageY
                },
                page_url: window.location.href
            };

            pushEvent(evt);
            _stats.human_clicks++;
        } catch (err) {
            console.log('[SUPERVISED] Erreur click handler:', err.message);
        }
    }, true);

    // =========================================================================
    //  LISTENER : change (capture phase) - selects, checkboxes, radio buttons
    // =========================================================================
    document.addEventListener('change', function (e) {
        if (!e.isTrusted) return;

        try {
            var el = e.target;
            if (!el) return;

            var selector = getSelector(el);
            var meta = getElementMeta(el);
            var tag = (el.tagName || '').toLowerCase();
            var inputType = (el.getAttribute('type') || '').toLowerCase();

            // Determiner la valeur humaine selon le type d'element
            var humanValue;
            if (inputType === 'checkbox') {
                humanValue = el.checked ? 'checked' : 'unchecked';
            } else if (inputType === 'radio') {
                humanValue = el.value || (el.checked ? 'selected' : 'unselected');
            } else if (tag === 'select') {
                humanValue = el.value || '';
                var selectedOption = el.options && el.options[el.selectedIndex];
                if (selectedOption) {
                    humanValue = humanValue + ' (' + (selectedOption.text || '').trim().substring(0, 60) + ')';
                }
            } else {
                humanValue = el.value || '';
            }

            var botAction = findBotActionForElement(el);

            var evt;

            if (botAction) {
                evt = {
                    type: 'human_correction',
                    action: 'correction',
                    selector: selector,
                    timestamp: Date.now(),
                    isTrusted: true,
                    element_name: meta.element_name,
                    element_id: meta.element_id,
                    element_type: meta.element_type || inputType || tag,
                    autocomplete: meta.autocomplete,
                    placeholder: meta.placeholder,
                    bot_value: botAction.value,
                    human_value: humanValue,
                    field_name: botAction.field_name,
                    page_url: window.location.href
                };
                _stats.human_corrections++;
            } else {
                evt = {
                    type: 'human_correction',
                    action: 'new_field',
                    selector: selector,
                    timestamp: Date.now(),
                    isTrusted: true,
                    element_name: meta.element_name,
                    element_id: meta.element_id,
                    element_type: meta.element_type || inputType || tag,
                    autocomplete: meta.autocomplete,
                    placeholder: meta.placeholder,
                    bot_value: null,
                    human_value: humanValue,
                    field_name: meta.element_name || meta.element_id || null,
                    page_url: window.location.href
                };
                _stats.human_new_fields++;
            }

            pushEvent(evt);
            _stats.human_changes++;
        } catch (err) {
            console.log('[SUPERVISED] Erreur change handler:', err.message);
        }
    }, true);

    // =========================================================================
    //  LISTENER : paste (capture phase) - humain colle du texte
    // =========================================================================
    document.addEventListener('paste', function (e) {
        if (!e.isTrusted) return;

        try {
            var el = e.target;
            if (!el) return;

            var selector = getSelector(el);
            var meta = getElementMeta(el);

            var pastedText = '';
            if (e.clipboardData && e.clipboardData.getData) {
                pastedText = e.clipboardData.getData('text/plain') || '';
            }

            var botAction = findBotActionForElement(el);

            var evt = {
                type: 'human_paste',
                action: 'paste',
                selector: selector,
                timestamp: Date.now(),
                isTrusted: true,
                element_name: meta.element_name,
                element_id: meta.element_id,
                element_type: meta.element_type,
                autocomplete: meta.autocomplete,
                placeholder: meta.placeholder,
                pasted_value: pastedText.substring(0, 500),
                pasted_length: pastedText.length,
                bot_had_filled: botAction !== null,
                bot_value: botAction ? botAction.value : null,
                field_name: botAction ? botAction.field_name : (meta.element_name || meta.element_id || null),
                page_url: window.location.href
            };

            pushEvent(evt);
            _stats.human_pastes++;
        } catch (err) {
            console.log('[SUPERVISED] Erreur paste handler:', err.message);
        }
    }, true);

    // =========================================================================
    //  OVERLAY HYBRIDE - Bandeau visuel + commandes clavier
    //  Injecte un bandeau fixe en haut de page avec status, commandes, compteur
    // =========================================================================

    var _overlayEl = null;
    var _highlightedEl = null;
    var _pulseInterval = null;

    function _createOverlay() {
        if (document.getElementById('_swiftfox_hybrid_overlay')) return;

        var div = document.createElement('div');
        div.id = '_swiftfox_hybrid_overlay';
        div.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:2147483647;' +
            'background:rgba(15,15,25,0.92);color:#fff;font-family:monospace;font-size:13px;' +
            'padding:6px 12px;display:flex;align-items:center;gap:12px;' +
            'border-bottom:2px solid #f39c12;box-shadow:0 2px 8px rgba(0,0,0,0.4);';

        div.innerHTML =
            '<span style="color:#f39c12;font-weight:bold;font-size:14px;">SWIFTFOX</span>' +
            '<span id="_sfx_status" style="flex:1;color:#3498db;">En attente...</span>' +
            '<span id="_sfx_count" style="color:#2ecc71;min-width:90px;text-align:center;">0 appris</span>' +
            '<span id="_sfx_keys" style="color:#888;font-size:11px;">' +
                'F2:Reprendre F3:Passer F5:Stop F6:Suppr F8:Ajouter F9:Annuler' +
            '</span>';

        document.body.appendChild(div);
        _overlayEl = div;

        // Decaler le body pour ne pas masquer le contenu
        document.body.style.marginTop = (div.offsetHeight || 32) + 'px';
    }

    /**
     * Met a jour le message de status dans l'overlay.
     * @param {string} msg - Message a afficher
     * @param {string} type - "info"|"warn"|"error"|"ok"
     */
    window._hybridShowStatus = function(msg, type) {
        _createOverlay();
        var el = document.getElementById('_sfx_status');
        if (!el) return;
        var colors = {info: '#3498db', warn: '#f39c12', error: '#e74c3c', ok: '#2ecc71'};
        el.textContent = msg;
        el.style.color = colors[type] || '#3498db';
    };

    /**
     * Met a jour le compteur d'actions apprises.
     * @param {number} count
     */
    window._hybridUpdateCount = function(count) {
        var el = document.getElementById('_sfx_count');
        if (el) {
            el.textContent = count + ' appris';
            // Flash animation
            el.style.transition = 'color 0.3s';
            el.style.color = '#f1c40f';
            setTimeout(function() { el.style.color = '#2ecc71'; }, 400);
        }
    };

    /**
     * Highlighte un element cible avec bordure + label + pulse.
     * @param {string} selector - CSS selector
     * @param {string} color - Couleur de la bordure (defaut orange)
     * @param {string} label - Texte du label flottant
     */
    window._hybridHighlight = function(selector, color, label) {
        // Retirer le highlight precedent
        _hybridRemoveHighlight();

        color = color || '#f39c12';
        try {
            var el = document.querySelector(selector);
            if (!el) return;

            _highlightedEl = el;
            el.dataset._sfxOrigOutline = el.style.outline;
            el.dataset._sfxOrigOutlineOffset = el.style.outlineOffset;
            el.style.outline = '3px solid ' + color;
            el.style.outlineOffset = '2px';
            el.classList.add('_sfx_highlighted');

            // Label flottant
            if (label) {
                var lbl = document.createElement('div');
                lbl.id = '_sfx_highlight_label';
                lbl.style.cssText = 'position:absolute;z-index:2147483646;background:' + color +
                    ';color:#fff;font-family:monospace;font-size:11px;padding:2px 8px;' +
                    'border-radius:3px;pointer-events:none;white-space:nowrap;';
                lbl.textContent = label;
                var rect = el.getBoundingClientRect();
                lbl.style.top = (window.scrollY + rect.top - 22) + 'px';
                lbl.style.left = (window.scrollX + rect.left) + 'px';
                document.body.appendChild(lbl);
            }

            // Pulse animation
            var pulseState = false;
            _pulseInterval = setInterval(function() {
                if (!_highlightedEl) { clearInterval(_pulseInterval); return; }
                pulseState = !pulseState;
                _highlightedEl.style.outline = pulseState
                    ? '3px solid ' + color
                    : '1px solid ' + color;
            }, 600);

            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        } catch (e) { /* silencieux */ }
    };

    function _hybridRemoveHighlight() {
        if (_pulseInterval) { clearInterval(_pulseInterval); _pulseInterval = null; }
        if (_highlightedEl) {
            _highlightedEl.style.outline = _highlightedEl.dataset._sfxOrigOutline || '';
            _highlightedEl.style.outlineOffset = _highlightedEl.dataset._sfxOrigOutlineOffset || '';
            _highlightedEl.classList.remove('_sfx_highlighted');
            _highlightedEl = null;
        }
        var lbl = document.getElementById('_sfx_highlight_label');
        if (lbl) lbl.remove();
    }

    /**
     * Masque l'overlay et retire les highlights.
     */
    window._hybridHideOverlay = function() {
        _hybridRemoveHighlight();
        var overlay = document.getElementById('_swiftfox_hybrid_overlay');
        if (overlay) {
            overlay.remove();
            document.body.style.marginTop = '';
        }
        _overlayEl = null;
    };

    // =========================================================================
    //  KEYDOWN LISTENER - Envoie [HYBRID_CMD]:{key} via console.log
    //  F-keys pour eviter les conflits avec la saisie dans les champs
    // =========================================================================

    var _hybridKeyMap = {
        'F2': 'F2',   // retry/reprendre
        'F3': 'F3',   // pass/passer
        'F5': 'F5',   // stop
        'F6': 'F6',   // drop/supprimer
        'F8': 'F8',   // add_mode/ajouter
        'F9': 'F9'    // undo/annuler
    };

    document.addEventListener('keydown', function(e) {
        var key = _hybridKeyMap[e.key];
        if (key) {
            e.preventDefault();
            e.stopPropagation();
            console.log('[HYBRID_CMD]:' + key);
        }
    }, true);

    // =========================================================================
    console.log('[SUPERVISED] Tous les listeners installes avec succes');
    console.log('[SUPERVISED] API disponibles: _markBotAction, _markBotActionDone, _getSupervisedEvents, _clearSupervisedEvents, _getSupervisedSummary');
    console.log('[SUPERVISED] Overlay hybride: _hybridShowStatus, _hybridHighlight, _hybridHideOverlay, _hybridUpdateCount');
    console.log('[SUPERVISED] Keydown: F2=Reprendre F3=Passer F5=Stop F6=Suppr F8=Ajouter F9=Annuler');
})();
