/**
 * Centralized HTML escaping utility to prevent XSS attacks.
 *
 * Usage (as a module):
 *   import { escapeHtml } from './common/escape-html.js';
 *
 * Usage (as a global):
 *   window.escapeHtml(untrustedString);
 *
 * This escapes the five characters that are meaningful in HTML:
 *   & < > " '
 */

(function (root) {
    'use strict';

    var ENTITY_MAP = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#x27;'
    };

    var UNSAFE_CHARS_RE = /[&<>"']/g;

    /**
     * Escape a string for safe insertion into HTML.
     *
     * @param {*} text - The value to escape.  Non-string values are converted
     *                    to strings first; null / undefined become ''.
     * @returns {string} The escaped string.
     */
    function escapeHtml(text) {
        if (text == null) return '';
        var str = typeof text === 'string' ? text : String(text);
        return str.replace(UNSAFE_CHARS_RE, function (ch) {
            return ENTITY_MAP[ch];
        });
    }

    // Expose as a global
    root.escapeHtml = escapeHtml;

    // Also support ES module / CommonJS import
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = { escapeHtml: escapeHtml };
    }

})(typeof globalThis !== 'undefined' ? globalThis
   : typeof window !== 'undefined' ? window
   : typeof self !== 'undefined' ? self
   : this);
