# Etape 01 : Analyser

**Tache :** Audit complet de production: site recorder, hybrid checkout et IA assistant
**Debut :** 2026-02-18T18:11:33Z

---

## Fichiers Analyses (7 domaines)

| Domaine | Fichiers Principaux | Lignes |
|---------|---------------------|--------|
| Site Recorder | `src/site_recorder.py` | ~2851 |
| Recording Engine | `src/recording_engine.py`, `src/recorder_script.py`, `src/supervised_recorder.js` | ~3565 |
| Hybrid Checkout | `src/hybrid_checkout.py` | ~2800 |
| Checkout Runner | `src/checkout_runner.py`, `src/checkout_phases.py`, `src/injection_engine.py` | ~8838 |
| AI Assistant | `addons/addon-ai-assistant/` (8 fichiers) | ~3195 |
| Dashboard Integration | `addons/addon-dashboard/__init__.py`, JS sections | ~16000+ |
| Config & Dependencies | `src/config_loader.py`, `src/core.py`, `src/addons_loader.py` | ~1500 |

## Problemes Identifies : 12 CRITIQUES, 5 MAJEURS, 6 MOYENS

### CRITIQUES (12)
1. `site_recorder.py:903` - on_console_message() except trop restreint
2. `site_recorder.py:1915` - _on_frame_attached() AUCUN try/except
3. `site_recorder.py:961` - on_navigation() outer except trop restreint
4. `site_recorder.py:757` - _on_cdp_binding_called() pas d'outer except
5. `recorder.js:1525` - PUT /api/recorder/sessions/{folder} manquant
6. `recorder.js:1575` - /annotations vs /notes mismatch
7. `recorder.js:1614` - /api/configs/merge vs /api/config/merge
8. `recorder.js:1649` - /api/selectors/validate manquant
9. `recorder.js:1715` - POST /api/configs vs /api/config/create
10. `ai-ml.js` - 8 endpoints /api/ai/* manquants
11. `checkout_runner.py:37` - ConfigurationError non importe
12. `recording_engine.py:250,258` - frame.evaluate() sans timeout

### MAJEURS (5)
13. `recorder_script.py:1063,1209` - Double listener change
14. `site_recorder.py` - DialogHandler non utilise
15. `checkout_phases.py` vs `checkout/phases/cart.py` - Fonctions dupliquees
16. `site_recorder.py:2284` - Heartbeat non atomique
17. `recording_engine.py:237` - setup_auto_inject() sans try-catch

### MOYENS (6)
18-23. _try_ai sans log, resume_path sans validation, keyboard thread, import inutile, module orphelin, escaping insuffisant

## Verifications Positives
- 7/7 configs JSON valides, 6/6 imports OK, 62/62 addons OK
- 8/8 dependances Python installees, 6/6 repertoires presents
- AI Assistant 100% fonctionnel (routes alignees)
- Checkout: 42 sous-modules, 101 try blocks, 0 bare except
