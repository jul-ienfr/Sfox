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
    var _overlayMinimized = false;
    var _overlayTheme = 'dark'; // 'dark' ou 'light' (#35)
    var _currentKeybindings = null; // (#36)

    // ===== THEME DETECTION (#35) =====
    function _detectTheme() {
        try {
            // 1. prefers-color-scheme media query
            if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
                return 'light';
            }
            // 2. Background color of body
            var bg = window.getComputedStyle(document.body).backgroundColor;
            if (bg && bg !== 'rgba(0, 0, 0, 0)') {
                var m = bg.match(/\d+/g);
                if (m && m.length >= 3) {
                    var luminance = (parseInt(m[0]) * 299 + parseInt(m[1]) * 587 + parseInt(m[2]) * 114) / 1000;
                    return luminance > 128 ? 'light' : 'dark';
                }
            }
        } catch (e) { /* silencieux */ }
        return 'dark';
    }

    function _getOverlayStyles() {
        _overlayTheme = _detectTheme();
        if (_overlayTheme === 'light') {
            return {
                bg: 'rgba(245,245,250,0.95)',
                color: '#333',
                border: '#e67e22',
                shadow: '0 2px 8px rgba(0,0,0,0.15)',
                statusColor: '#2980b9',
                keysColor: '#666',
                countColor: '#27ae60',
                badgeBg: 'rgba(0,0,0,0.08)'
            };
        }
        return {
            bg: 'rgba(15,15,25,0.92)',
            color: '#fff',
            border: '#f39c12',
            shadow: '0 2px 8px rgba(0,0,0,0.4)',
            statusColor: '#3498db',
            keysColor: '#888',
            countColor: '#2ecc71',
            badgeBg: 'rgba(255,255,255,0.1)'
        };
    }

    function _getKeysDisplay(asHtml) {
        var kb = _currentKeybindings || {retry:'F2',pass:'F3',stop:'F5',drop:'F6',add_mode:'F8',undo:'F9'};
        if (!asHtml) {
            return kb.retry + ':Reprendre ' + kb.pass + ':Passer ' + kb.stop + ':Stop ' +
                   kb.drop + ':Suppr ' + kb.add_mode + ':Ajouter ' + kb.undo + ':Annuler';
        }
        // (#39) HTML avec tooltips sur chaque raccourci
        var items = [
            {key: kb.retry, label: 'Reprendre', action: 'retry'},
            {key: kb.pass, label: 'Passer', action: 'pass'},
            {key: kb.stop, label: 'Stop', action: 'stop'},
            {key: kb.drop, label: 'Suppr', action: 'drop'},
            {key: kb.add_mode, label: 'Ajouter', action: 'add_mode'},
            {key: kb.undo, label: 'Annuler', action: 'undo'}
        ];
        return items.map(function(it) {
            var tip = _tooltipTexts[it.action] || '';
            return '<span title="' + tip.replace(/"/g, '&quot;') + '" style="cursor:help;">' +
                   it.key + ':' + it.label + '</span>';
        }).join(' ');
    }

    // ===== TOOLTIP HELPERS (#39) =====
    var _tooltipTexts = {
        retry: 'Reprendre : applique l\'action capturee et continue le checkout',
        pass: 'Passer : ignore cette etape sans apprentissage',
        stop: 'Stop : arrete la session d\'apprentissage',
        drop: 'Supprimer : marque cette etape pour suppression du config',
        add_mode: 'Ajouter : capture un nouvel element a ajouter au config',
        undo: 'Annuler : annule la derniere action capturee'
    };

    function _createOverlay() {
        if (document.getElementById('_swiftfox_hybrid_overlay')) return;

        var styles = _getOverlayStyles();
        var isMobile = ('ontouchstart' in window) || (navigator.maxTouchPoints > 0);

        var div = document.createElement('div');
        div.id = '_swiftfox_hybrid_overlay';
        div.style.cssText = 'position:fixed;' +
            (isMobile ? 'bottom:0;' : 'top:0;') + // (#38) position bas sur mobile, haut sur desktop
            'left:0;right:0;z-index:2147483647;' +
            'background:' + styles.bg + ';color:' + styles.color + ';font-family:monospace;font-size:13px;' +
            'padding:6px 12px;display:flex;align-items:center;gap:12px;' +
            (isMobile ? 'border-top' : 'border-bottom') + ':2px solid ' + styles.border + ';' +
            'box-shadow:' + styles.shadow + ';flex-wrap:wrap;';

        // Keys display (#36) with tooltips (#39)
        var keysDisplay = _getKeysDisplay(true);

        div.innerHTML =
            '<span id="_sfx_brand" style="color:' + styles.border + ';font-weight:bold;font-size:14px;cursor:pointer;"' +
            ' title="Cliquer pour minimiser/agrandir l\'overlay">SWIFTFOX</span>' +
            '<span id="_sfx_status" style="flex:1;color:' + styles.statusColor + ';">En attente...</span>' +
            '<span id="_sfx_count" style="color:' + styles.countColor + ';min-width:90px;text-align:center;">0 appris</span>' +
            '<span id="_sfx_keys" style="color:' + styles.keysColor + ';font-size:11px;">' +
                keysDisplay +
            '</span>';

        document.body.appendChild(div);
        _overlayEl = div;

        // (#38) Touch-friendly: min touch target 44px on buttons
        if (isMobile) {
            div.style.padding = '10px 12px';
            div.style.fontSize = '14px';
        }

        // (#35) Toggle minimise via clic sur SWIFTFOX
        var brand = document.getElementById('_sfx_brand');
        if (brand) {
            var handler = function() {
                _toggleMinimize();
            };
            brand.addEventListener('click', handler);
            brand.addEventListener('touchstart', handler, {passive: true}); // (#38)
        }

        // (#39) Tooltip aide au premier lancement
        if (!window._sfxHelpShown) {
            window._sfxHelpShown = true;
            var helpDiv = document.createElement('div');
            helpDiv.id = '_sfx_first_help';
            helpDiv.style.cssText = 'position:fixed;' +
                (isMobile ? 'bottom:50px;' : 'top:42px;') +
                'left:50%;transform:translateX(-50%);z-index:2147483646;' +
                'background:' + styles.border + ';color:#fff;padding:8px 16px;border-radius:6px;' +
                'font:12px monospace;pointer-events:none;opacity:1;transition:opacity 1s;' +
                'min-height:' + (isMobile ? '44px' : 'auto') + ';display:flex;align-items:center;'; // (#38)
            helpDiv.textContent = 'Cliquez sur l\'element attendu puis appuyez sur ' +
                (_currentKeybindings ? _currentKeybindings.retry : 'F2');
            document.body.appendChild(helpDiv);
            setTimeout(function() {
                helpDiv.style.opacity = '0';
                setTimeout(function() { if (helpDiv.parentNode) helpDiv.remove(); }, 1000);
            }, 5000);
        }

        // Decaler le body pour ne pas masquer le contenu
        if (!isMobile) {
            document.body.style.marginTop = (div.offsetHeight || 32) + 'px';
        } else {
            document.body.style.marginBottom = (div.offsetHeight || 44) + 'px';
        }
    }

    // (#35) Toggle entre bandeau complet et badge minimise
    function _toggleMinimize() {
        var overlay = document.getElementById('_swiftfox_hybrid_overlay');
        if (!overlay) return;
        _overlayMinimized = !_overlayMinimized;

        var status = document.getElementById('_sfx_status');
        var keys = document.getElementById('_sfx_keys');
        var count = document.getElementById('_sfx_count');

        if (_overlayMinimized) {
            if (status) status.style.display = 'none';
            if (keys) keys.style.display = 'none';
            if (count) {
                count.style.minWidth = 'auto';
                count.style.fontSize = '11px';
            }
            overlay.style.width = 'auto';
            overlay.style.left = 'auto';
            overlay.style.right = '8px';
            overlay.style.borderRadius = '0 0 6px 6px';
            overlay.style.padding = '4px 10px';
        } else {
            if (status) status.style.display = '';
            if (keys) keys.style.display = '';
            if (count) {
                count.style.minWidth = '90px';
                count.style.fontSize = '';
            }
            overlay.style.width = '';
            overlay.style.left = '0';
            overlay.style.right = '0';
            overlay.style.borderRadius = '';
            overlay.style.padding = '6px 12px';
        }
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
     * Met a jour le compteur d'actions apprises avec animation +1 (#35).
     * @param {number} count
     */
    window._hybridUpdateCount = function(count) {
        var el = document.getElementById('_sfx_count');
        if (el) {
            el.textContent = count + ' appris';
            // Flash animation
            var styles = _getOverlayStyles();
            el.style.transition = 'color 0.3s, transform 0.3s';
            el.style.color = '#f1c40f';
            el.style.transform = 'scale(1.2)';
            setTimeout(function() {
                el.style.color = styles.countColor;
                el.style.transform = 'scale(1)';
            }, 400);

            // +1 floating badge (#35)
            try {
                var badge = document.createElement('span');
                badge.textContent = '+1';
                badge.style.cssText = 'position:absolute;color:#f1c40f;font-weight:bold;font-size:14px;' +
                    'pointer-events:none;transition:all 0.6s ease-out;opacity:1;';
                var rect = el.getBoundingClientRect();
                badge.style.left = (rect.right + 4) + 'px';
                badge.style.top = rect.top + 'px';
                document.body.appendChild(badge);
                setTimeout(function() {
                    badge.style.opacity = '0';
                    badge.style.transform = 'translateY(-20px)';
                }, 50);
                setTimeout(function() { if (badge.parentNode) badge.remove(); }, 700);
            } catch (e) { /* silencieux */ }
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
            document.body.style.marginBottom = '';
        }
        // Retirer le tooltip d'aide (#39)
        var help = document.getElementById('_sfx_first_help');
        if (help) help.remove();
        _overlayEl = null;
        _overlayMinimized = false;
    };

    /**
     * Injecte les raccourcis clavier configurables depuis Python (#36).
     * @param {object} bindings - {retry:"F2", pass:"F3", ...}
     */
    window._hybridSetKeybindings = function(bindings) {
        _currentKeybindings = bindings;
        // Mettre a jour l'affichage des raccourcis dans l'overlay (#39 tooltips)
        var keysEl = document.getElementById('_sfx_keys');
        if (keysEl) {
            keysEl.innerHTML = _getKeysDisplay(true);
        }
        // Mettre a jour le keydown map (#36)
        _hybridKeyMap = {};
        if (bindings.retry) _hybridKeyMap[bindings.retry] = bindings.retry;
        if (bindings.pass) _hybridKeyMap[bindings.pass] = bindings.pass;
        if (bindings.stop) _hybridKeyMap[bindings.stop] = bindings.stop;
        if (bindings.drop) _hybridKeyMap[bindings.drop] = bindings.drop;
        if (bindings.add_mode) _hybridKeyMap[bindings.add_mode] = bindings.add_mode;
        if (bindings.undo) _hybridKeyMap[bindings.undo] = bindings.undo;
    };

    // =========================================================================
    //  KEYDOWN LISTENER - Envoie [HYBRID_CMD]:{key} via console.log
    //  F-keys pour eviter les conflits avec la saisie dans les champs
    // =========================================================================

    // (#36) Configurable key map - default F-keys, updated via _hybridSetKeybindings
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

    // (#38) Touch support: touchstart listener mirrors click
    document.addEventListener('touchstart', function(e) {
        // Handled by click listener via touch events - no extra action needed
        // This ensures touch events are captured on devices that don't fire click
    }, {passive: true, capture: true});

    // =========================================================================
    console.log('[SUPERVISED] Tous les listeners installes avec succes');
    console.log('[SUPERVISED] API disponibles: _markBotAction, _markBotActionDone, _getSupervisedEvents, _clearSupervisedEvents, _getSupervisedSummary');
    console.log('[SUPERVISED] Overlay hybride: _hybridShowStatus, _hybridHighlight, _hybridHideOverlay, _hybridUpdateCount, _hybridSetKeybindings');
    console.log('[SUPERVISED] Theme detecte: ' + _detectTheme() + ' | Touch: ' + (('ontouchstart' in window) ? 'oui' : 'non'));
    console.log('[SUPERVISED] Keydown: ' + _getKeysDisplay());
})();
