# Étape 05 : Examiner

**Tâche :** Audit complet de tous les addons du projet pour vérifier s'ils sont production ready
**Début :** 2026-02-18T19:55:58Z

---

## Revue Contradictoire de l'Audit

La revue adversariale a identifie des gaps significatifs dans l'audit initial. 2 agents de revue ont ete lances en parallele.

### Constats

| ID | Severite | Categorie | Emplacement | Probleme | Validite |
|----|----------|-----------|-------------|----------|----------|
| R1 | CRITIQUE | Securite manquee | addon-security:213-217 | Recursion infinie `api_verify_token` ↔ `_verify_jwt_token` quand JWT_AVAILABLE=False | Reel |
| R2 | CRITIQUE | Securite manquee | addon-proxy:481-483 | GET /api/proxy/list expose credentials proxy (`auth` = `user:pass`) en clair | Reel |
| R3 | CRITIQUE | Securite manquee | addon-proxy-manager/manager.py:315-318 | Recursion infinie dans `get_next_proxy` quand tous les proxies sont satures | Reel |
| R4 | HIGH | Faux positif | addon-json-editor:83-113 | C3 surevalue : `_api_json_browse` valide les chemins via `resolve().relative_to()` | Reel |
| R5 | HIGH | Conformite manquee | 5 addons | 5 addons packages (api-framework, browser-stealth, database-orm, ml-predictor, task-orchestrator) n'ont pas de `register()` | Reel |
| R6 | HIGH | Classification erronee | browser-stealth, proxy-manager | Classes "PARTIAL" mais sont des bibliotheques completes sans register() - doivent etre "NEEDS WORK" | Reel |
| R7 | MOYENNE | Conformite | 9 addons card-checker-* + email + sms + recorder | `register()` present mais effectivement `pass` - aucun hook enregistre | Bruit |
| R8 | FAIBLE | Qualite code | addon-proxy:260/419 | Double definition de `_build_proxy_url` | Reel |
| R9 | FAIBLE | Validation | addon-queue:349-363 | Pas de validation de type sur les entrees API (priority, urls) | Reel |

**Resume :** 9 constats (3 CRITIQUE, 2 HIGH reclassification, 1 HIGH conformite, 1 MOYENNE, 2 FAIBLES)

### Impact sur l'audit original

#### Corrections a apporter au rapport

1. **C3 reclassifie de CRITICAL a HIGH** - La protection existe dans `addon-json-editor._sanitize_path()` via `resolve().relative_to()`. Le risque residuel est l'absence de validation dans la couche dashboard avant delegation.

2. **Nouvelles issues CRITICAL a ajouter :**
   - **C10** : Recursion infinie dans addon-security quand PyJWT absent (`api_verify_token` ↔ `_verify_jwt_token`)
   - **C11** : Credentials proxy exposees en clair dans GET `/api/proxy/list` (addon-proxy)
   - **C12** : Recursion infinie dans addon-proxy-manager `get_next_proxy` quand proxies satures

3. **Reclassification des PARTIAL :**
   - `addon-browser-stealth` : PARTIAL → NEEDS WORK (code complet, manque `register()`)
   - `addon-proxy-manager` : PARTIAL → NEEDS WORK (code complet, manque `register()`, + recursion infinie)

4. **Nouveaux addons NEEDS WORK :**
   - `addon-api-framework` : manque `register()`
   - `addon-database-orm` : manque `register()`
   - `addon-ml-predictor` : manque `register()`

5. **Classification finale revisee :**

| Categorie | Nombre | Delta |
|-----------|--------|-------|
| PRODUCTION READY | 42 | -5 (proxy retrogade, + 4 packages sans register) |
| NEEDS WORK | 11 | +5 (browser-stealth, proxy-manager, api-framework, database-orm, ml-predictor) |
| STUB ONLY | 2 | = |
| PARTIAL | 0 | -2 (reclasses en NEEDS WORK) |

### Plan de remediation mis a jour

#### P0 - Immediat (ajouter)

| # | Addon | Issue | Action | Effort |
|---|-------|-------|--------|--------|
| + | security | R1 - Recursion infinie JWT | Briser la circularite dans `_verify_jwt_token` | 30min |
| + | proxy | R2 - Credentials exposees | Masquer `auth` dans reponse API | 30min |
| + | proxy-manager | R3 - Recursion infinie | Remplacer recursion par iteration | 30min |

#### P2 - Moyen terme (ajouter)

| # | Addon | Issue | Action | Effort |
|---|-------|-------|--------|--------|
| + | api-framework | R5 - register() | Ajouter `def register(register_hook): pass` | 5min |
| + | database-orm | R5 - register() | Ajouter `def register(register_hook): pass` | 5min |
| + | ml-predictor | R5 - register() | Ajouter `def register(register_hook): pass` | 5min |
| + | browser-stealth | R5 - register() | Ajouter `def register(register_hook): pass` | 5min |
| + | proxy-manager | R5 - register() | Ajouter `def register(register_hook): pass` | 5min |
| + | task-orchestrator | R5 - register() | Ajouter `def register(register_hook): pass` | 5min |

---
## Etape terminee
**Statut :** ✓ Termine
**Constats :** 9
**Critiques :** 3 (tous Reels)
**Corrections au rapport :** 5 items
**Suivant :** step-06-resolve.md
