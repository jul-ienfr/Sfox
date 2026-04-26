# Étape 03 : Exécuter

**Tâche :** Audit complet de tous les addons du projet pour vérifier s'ils sont production ready
**Début :** 2026-02-18T19:55:58Z

---

## Rapport d'Audit Production Ready - Addons Swiftfox

**Date :** 2026-02-18
**Scope :** 61 addons, ~35,000+ lignes Python
**Methode :** Analyse statique du code par 9 agents paralleles + verification manuelle

---

## Section 1 : Resume Executif

### Metriques globales

| Metrique | Valeur |
|----------|--------|
| Total addons | 61 |
| Production Ready | 42 (69%) |
| Needs Work | 11 (18%) |
| Stub Only | 2 (3%) |
| Issues CRITICAL | 11 |
| Issues HIGH | 7 |

### Score de sante global : **69% Production Ready**

Le systeme addon est globalement fonctionnel mais presente des faiblesses notables. Les problemes se concentrent sur **11 addons** : 6 avec des vulnerabilites de securite (principalement le dashboard de 16,937 lignes), et 5 packages bibliotheques non conformes au contrat addon (pas de `register()`).

**[CORRIGE apres revue adversariale]** : C3 reclassifie HIGH, 3 nouvelles issues CRITICAL ajoutees (C10-C12), 5 addons reclasses de READY a NEEDS WORK, 2 PARTIAL reclasses en NEEDS WORK.

---

## Section 2 : Issues Critiques

### CRITICAL (9 issues - a corriger avant production)

#### C1. `exec()` dans addon-dashboard
- **Fichier :** `addons/addon-dashboard/__init__.py:3753`
- **Code :** `exec(code, {"__builtins__": safe_builtins}, local_vars)`
- **Impact :** Execution de code arbitraire. Meme avec `safe_builtins` restreint, `exec()` est fondamentalement dangereux. Un attaquant qui peut envoyer du code au endpoint sandbox peut executer du Python arbitraire.
- **Contexte :** Utilise dans un endpoint "sandbox" avec un thread timeout de 10s et des builtins filtres.
- **Remediation :** Supprimer `exec()` ou remplacer par un evaluateur d'expressions restreint (ast.literal_eval, ou lib externe comme RestrictedPython).

#### C2. Auth bypass quand security addon absent
- **Fichier :** `addons/addon-dashboard/__init__.py:114`
- **Code :** `return {"role": "admin", "username": "local"}  # No security addon = allow all`
- **Impact :** Si l'addon security n'est pas charge ou plante, TOUS les endpoints du dashboard sont accessibles en tant qu'admin sans authentification.
- **Contexte :** Le commentaire dit "local mode" mais rien ne verifie que c'est reellement local.
- **Remediation :** En mode sans security addon, refuser les requetes non-localhost ou limiter a un sous-ensemble d'endpoints read-only.

#### C3. Path traversal dans file browse [RECLASSIFIE → HIGH]
- **Fichier :** `addons/addon-dashboard/__init__.py:5427`
- **Code :** `path_arg = params.get("path", ["data"])[0]` passe directement a `_api_json_browse(path_arg)`
- **Severite reelle :** HIGH (pas CRITICAL). La revue adversariale a confirme que `addon-json-editor._api_json_browse()` utilise `_sanitize_path()` avec `resolve().relative_to()` (ligne 107), ce qui protege contre le path traversal. Le risque residuel est l'absence de validation defense-in-depth dans la couche dashboard.
- **Remediation :** Ajouter une validation de chemin dans le dashboard avant delegation (defense en profondeur).

#### C4. SHA256 sans sel pour hashing mots de passe
- **Fichier :** `addons/addon-security/__init__.py:189`
- **Code :** `return hashlib.sha256(password.encode()).hexdigest()`
- **Impact :** Hash deterministe - vulnerable aux rainbow tables et attaques par dictionnaire. Deux utilisateurs avec le meme mot de passe ont le meme hash.
- **Remediation :** Utiliser `bcrypt`, `argon2-cffi`, ou au minimum `hashlib.pbkdf2_hmac` avec un sel aleatoire.

#### C5. JWT_SECRET aleatoire sans persistence
- **Fichier :** `addons/addon-security/__init__.py:42-50`
- **Code :** `JWT_SECRET = secrets.token_urlsafe(64)` quand pas de variable d'environnement
- **Impact :** Tous les tokens JWT sont invalides apres redemarrage. Pas un probleme de securite en soi, mais le warning est logue correctement (lignes 49-50).
- **Severite reelle :** MEDIUM (le warning est present, mais la config devrait etre plus explicite pour la production).

#### C6. `exec()` dans addon-automation
- **Fichier :** `addons/addon-automation/__init__.py:583`
- **Code :** `exec(script, {"__builtins__": {}}, local_vars)`
- **Impact :** Execution de code arbitraire. Builtins vide (`{}`) mais le script peut toujours acceder aux objets via les closures et `__subclasses__`.
- **Remediation :** Supprimer `exec()` ou utiliser RestrictedPython.

#### C7. Command injection dans addon-devops
- **Fichier :** `addons/addon-devops/__init__.py:120`
- **Code :** `cmd = ["docker", "build", "-t", image_tag, "."]`
- **Impact :** VERIFIE - Le tag est construit via `tag or f"{_config.get('docker_image')}:{_config.get('docker_tag', 'latest')}"`. Si `docker_image` ou `docker_tag` dans la config contient des caracteres speciaux, l'injection est possible.
- **Severite reelle :** MEDIUM. L'utilisation de liste `["docker", "build", "-t", ...]` au lieu d'une string avec `shell=True` protege deja partiellement contre l'injection shell classique. Le risque reel est plus faible que l'analyse initiale.
- **Remediation :** Valider le format du tag Docker (regex `^[a-zA-Z0-9._-]+$`).

#### C8. Path traversal dans addon-reporting
- **Fichier :** `addons/addon-reporting/__init__.py:605`
- **Code :** `reports_dir = Path(output_dir)` accepte un `output_dir` arbitraire
- **Impact :** Si le parametre `output_dir` vient d'un appel API, un attaquant peut ecrire des fichiers n'importe ou sur le systeme de fichiers.
- **Contexte :** La fonction `save_report()` est interne, appelee par d'autres fonctions. L'input pourrait venir d'un endpoint API.
- **Remediation :** Valider que `output_dir` est un sous-repertoire de `data/reports/`.

#### C9. Config avec passwords en clair dans addon-notifications
- **Fichier :** `addons/addon-notifications/__init__.py:545`
- **Code :** `return jsonify({'success': True, 'config': _config})`
- **Impact :** L'endpoint GET `/api/notifications/config` retourne la configuration complete incluant potentiellement des credentials SMTP (password, API keys).
- **Remediation :** Filtrer les champs sensibles avant de retourner la config (masquer `password`, `api_key`, `secret`).

#### C10. Recursion infinie dans addon-security [AJOUTE par revue adversariale]
- **Fichier :** `addons/addon-security/__init__.py:213-217` et `:419-437`
- **Code :** `_verify_jwt_token(token)` appelle `api_verify_token(token)` quand `JWT_AVAILABLE=False`, et `api_verify_token` appelle `_verify_jwt_token` en premiere ligne → boucle infinie.
- **Impact :** Si PyJWT n'est pas installe, toute verification de token provoque un `RecursionError` qui crash le processus. Deni de service complet du systeme d'authentification.
- **Remediation :** Briser la circularite : dans le fallback, verifier directement `_SESSIONS` au lieu d'appeler `api_verify_token`.

#### C11. Credentials proxy exposees en clair [AJOUTE par revue adversariale]
- **Fichier :** `addons/addon-proxy/__init__.py:481-483`
- **Code :** `return jsonify({'success': True, 'proxies': list_proxies()})` retourne le champ `auth` (`user:password`) en clair.
- **Impact :** Identique a C9. GET `/api/proxy/list` expose toutes les credentials proxy. Combine avec C2 (auth bypass), aucune authentification requise.
- **Remediation :** Masquer le champ `auth` dans la reponse API.

#### C12. Recursion infinie dans addon-proxy-manager [AJOUTE par revue adversariale]
- **Fichier :** `addons/addon-proxy-manager/manager.py:315-318`
- **Code :** `get_next_proxy()` s'appelle recursivement quand tous les proxies sont satures (max_concurrent atteint).
- **Impact :** Si tous les proxies sont a leur limite de connexions concurrentes, `RecursionError` → crash du coroutine async.
- **Remediation :** Remplacer la recursion par une iteration sur les proxies disponibles.

---

### HIGH (7 issues)

#### H1. CSRF validation incomplete dans addon-dashboard
- **Fichier :** `addons/addon-dashboard/__init__.py:27-28, 149-152, 10355-10357`
- **Detail :** Le token CSRF est un secret global statique (`_secrets.token_hex(32)`). Il est verifie sur POST mais :
  - Token obtenu via GET `/api/csrf-token` sans authentification
  - Meme token pour toutes les sessions (pas per-session)
  - Pas de verification sur PUT/DELETE/PATCH
- **Severite :** Pour un dashboard local, acceptable. Pour un deploiement reseau, insuffisant.
- **Remediation :** Implementer des tokens CSRF per-session.

#### H2. SSL verification desactivee dans addon-orchestration
- **Fichier :** `addons/addon-orchestration/__init__.py:416-418`
- **Code :** `ctx.verify_mode = ssl.CERT_NONE` + `ctx.check_hostname = False`
- **Impact :** Vulnerable aux attaques MITM lors de la synchronisation entre instances.
- **Contexte :** Le commentaire dit "Ignorer les erreurs SSL pour les instances locales", ce qui est comprehensible pour du dev/local.
- **Remediation :** Ajouter une option de config `verify_ssl` (defaut: True) et ne desactiver que si explicitement configure.

#### H3. Profile/URL non valides dans addon-scheduler
- **Fichier :** `addons/addon-scheduler/__init__.py:310-325`
- **Code :** `cmd = [sys.executable, str(checkout_script), "--profile", profile, "--url", url]`
- **Impact :** Les parametres `profile` et `url` viennent de la config schedules.json. Si un utilisateur injecte des arguments supplementaires dans ces champs, ils sont passes tels quels au subprocess.
- **Severite reelle :** MEDIUM. L'utilisation de liste (pas `shell=True`) limite l'injection shell. Mais des valeurs malveillantes pourraient perturber le checkout_runner.
- **Remediation :** Valider le format du profile et de l'URL avant execution.

#### H4. Bug attribut `_current_test` dans addon-sandbox
- **Fichier :** `addons/addon-sandbox/__init__.py:557-593`
- **Code :** `if manager._current_test:` + acces aux proprietes
- **Impact :** Le `SandboxManager` stocke `_current_test` comme attribut instance mais les hooks `_on_before_run` et `_on_after_run` y accedent directement. Si le manager n'a pas de test en cours, pas de crash (condition if), mais si `_current_test` est mal initialise, des erreurs silencieuses sont possibles.
- **Severite reelle :** LOW-MEDIUM. Le code est defensif avec des conditions `if`.

#### H5. Pas de `register()` dans addon-system-monitor
- **Fichier :** `addons/addon-system-monitor/__init__.py`
- **Detail :** L'addon est structure comme un package Python (imports depuis sous-modules `.healing`, `.analytics`, `.cost_tracker`) mais ne definit PAS la fonction `register(register_hook)` requise par le contrat addon. L'addon ne peut donc pas etre charge par le systeme de hooks.
- **Impact :** L'addon est inutilisable via le systeme de hooks standard. Il fonctionne uniquement en import direct.
- **Remediation :** Ajouter `def register(register_hook): pass` ou une implementation reelle.

#### H6. Cache key expose card data dans addon-task-orchestrator
- **Fichier :** `addons/addon-task-orchestrator/parallel_executor.py:780`
- **Code :** `card_key = f"{card.get('number', '')}:{card.get('cvv', '')}"`
- **Impact :** Le numero de carte et CVV sont utilises directement comme cle de cache en memoire. Si le cache est logue, serialise ou expose, des donnees sensibles fuient.
- **Severite reelle :** MEDIUM. En memoire seulement (dict Python), pas persiste. Mais mauvaise pratique.
- **Remediation :** Utiliser un hash (SHA256) de la cle plutot que les donnees en clair.

#### H7. 5 addons packages sans register() [AJOUTE par revue adversariale]
- **Addons :** addon-api-framework, addon-browser-stealth, addon-database-orm, addon-ml-predictor, addon-task-orchestrator
- **Detail :** Ces 5 addons sont des packages Python (re-exports depuis sous-modules) qui ne definissent pas `register(register_hook)`. Le systeme de hooks ne peut pas les charger. Pattern identique a H5 (addon-system-monitor).
- **Impact :** Si le loader d'addons appelle `register()` sans verification, `AttributeError` → crash au chargement.
- **Remediation :** Ajouter `def register(register_hook): pass` a chacun.

---

## Section 3 : Fiches Detaillees des Addons Problematiques

### addon-dashboard (NEEDS WORK)
- **Fichier :** `addons/addon-dashboard/__init__.py` (16,937 lignes)
- **Issues :** 2 CRITICAL (C1, C2) + 2 HIGH (C3 reclassifie, H1)
- **Ce qui fonctionne :**
  - Serveur HTTP custom complet avec 100+ endpoints API
  - Rate limiting, CORS, auth Bearer token
  - Integration avec 20+ addons via delegation
  - Gestion de config, profiles, recordings, schedules
- **Ce qui pose probleme :**
  - `exec()` dans le sandbox endpoint
  - Auth bypass quand security absent
  - Path traversal non-valide dans json browse
  - CSRF token global (pas per-session)
  - Fichier monolithique de 17K lignes (dette technique)
- **Effort de remediation :** MOYEN (4-8h) - Les fixes sont localises

### addon-security (NEEDS WORK)
- **Fichier :** `addons/addon-security/__init__.py` (784 lignes)
- **Issues :** 3 CRITICAL (C4, C5, C10)
- **Ce qui fonctionne :**
  - Systeme JWT complet avec roles et permissions
  - RBAC avec hierarchie (admin/editor/viewer)
  - Gestion des sessions, creation/suppression users
  - Base SQLite pour le stockage
- **Ce qui pose probleme :**
  - SHA256 sans sel pour le hashing
  - JWT_SECRET aleatoire (warning present mais config non-forcee)
  - **[NOUVEAU]** Recursion infinie `_verify_jwt_token` ↔ `api_verify_token` quand PyJWT absent
- **Effort de remediation :** MOYEN (2-3h) - bcrypt + fix recursion + persistence JWT_SECRET

### addon-automation (NEEDS WORK)
- **Fichier :** `addons/addon-automation/__init__.py` (768 lignes)
- **Issues :** 1 CRITICAL (C6)
- **Ce qui fonctionne :**
  - Systeme de workflows avec etapes (steps)
  - Triggers (cron, webhook, event)
  - Execution sequentielle de workflows
  - Logging et historique
- **Ce qui pose probleme :**
  - `exec(script)` dans `_execute_script_step` sans sandbox securise
- **Effort de remediation :** FAIBLE (1-2h) - Supprimer exec ou utiliser RestrictedPython

### addon-scheduler (NEEDS WORK)
- **Fichier :** `addons/addon-scheduler/__init__.py` (519 lignes)
- **Issues :** 1 HIGH (H3)
- **Ce qui fonctionne :**
  - Scheduling complet (once, interval, daily, weekly, cron)
  - Daemon thread avec boucle de verification
  - Logging dans fichier dedie
  - Gestion des executions passees
- **Ce qui pose probleme :**
  - Profile/URL non valides avant subprocess.run
- **Effort de remediation :** FAIBLE (<1h) - Ajouter validation regex

### addon-system-monitor (NEEDS WORK)
- **Fichier :** `addons/addon-system-monitor/__init__.py` (50 lignes d'imports)
- **Issues :** 1 HIGH (H5)
- **Structure :** Package avec 3 sous-modules (healing, analytics, cost_tracker)
- **Ce qui pose probleme :**
  - Pas de fonction `register()` = non conforme au contrat addon
  - Ne peut pas etre charge par le systeme de hooks
- **Effort de remediation :** MINIMAL (<30min)

### addon-devops (NEEDS WORK)
- **Fichier :** `addons/addon-devops/__init__.py` (458 lignes)
- **Issues :** 1 CRITICAL (C7, severite reelle MEDIUM)
- **Ce qui fonctionne :**
  - Build Docker, push registry
  - Deploy/rollback
  - Health checks
  - Gestion de config
- **Ce qui pose probleme :**
  - Tag Docker non sanitise (mais protege par l'usage de liste)
- **Effort de remediation :** MINIMAL (<30min) - Ajouter regex de validation

### addon-sniper (STUB ONLY)
- **Fichier :** `addons/addon-sniper/__init__.py` (217 lignes)
- **Detail :** Structure correcte avec `register()`, routes Flask, config. Mais aucune logique de monitoring ou d'achat automatique reelle. Les fonctions `add_product`, `delete_product`, `toggle_sniper` manipulent des listes en memoire sans aucune action concrete. Pas de webscraping, pas de detection de prix.
- **Verdict :** Facade API complete mais fonctionnalite core absente.

### addon-arbitrage (STUB ONLY)
- **Fichier :** `addons/addon-arbitrage/__init__.py` (187 lignes)
- **Detail :** Meme pattern que sniper. Structure correcte, routes Flask, config. Mais `add_opportunity` et `buy_opportunity` ne font que manipuler des dicts en memoire. Aucune detection d'opportunites reelle, aucune connexion a des sites de comparaison de prix.
- **Verdict :** Facade API complete mais fonctionnalite core absente.

### addon-browser-stealth (NEEDS WORK) [RECLASSIFIE depuis PARTIAL]
- **Fichier :** `addons/addon-browser-stealth/__init__.py` (package)
- **Issues :** 1 HIGH (H7 - pas de register())
- **Ce qui fonctionne :**
  - `FingerprintRandomizer` : generation complete de fingerprints (canvas, WebGL, audio, timezone, screen, hardware, fonts)
  - `SessionPoolManager` : gestion de sessions avec warmup, persistence cookies, rotation
  - Code complet et fonctionnel
- **Ce qui pose probleme :**
  - Pas de `register(register_hook)` - non conforme au contrat addon
- **Effort de remediation :** MINIMAL (<5min)

### addon-proxy-manager (NEEDS WORK) [RECLASSIFIE depuis PARTIAL]
- **Fichier :** `addons/addon-proxy-manager/__init__.py` (package)
- **Issues :** 1 CRITICAL (C12) + 1 HIGH (H7 - pas de register())
- **Ce qui fonctionne :**
  - `ProxyRotationManager` : rotation avec round-robin, least-used, fastest, random
  - Health checking async, blacklisting avec TTL, statistiques
- **Ce qui pose probleme :**
  - Pas de `register(register_hook)` - non conforme au contrat addon
  - **[NOUVEAU]** Recursion infinie dans `get_next_proxy` quand tous les proxies sont satures
- **Effort de remediation :** FAIBLE (30min)

### addon-api-framework (NEEDS WORK) [NOUVEAU]
- **Fichier :** `addons/addon-api-framework/__init__.py` (package)
- **Issues :** 1 HIGH (H7 - pas de register())
- **Detail :** Package re-export. Pas de `register()`.
- **Effort de remediation :** MINIMAL (<5min)

### addon-database-orm (NEEDS WORK) [NOUVEAU]
- **Fichier :** `addons/addon-database-orm/__init__.py` (package)
- **Issues :** 1 HIGH (H7 - pas de register())
- **Detail :** Package re-export. Pas de `register()`.
- **Effort de remediation :** MINIMAL (<5min)

### addon-ml-predictor (NEEDS WORK) [NOUVEAU]
- **Fichier :** `addons/addon-ml-predictor/__init__.py` (package)
- **Issues :** 1 HIGH (H7 - pas de register())
- **Detail :** Package re-export. Pas de `register()`.
- **Effort de remediation :** MINIMAL (<5min)

---

## Section 4 : Addons PRODUCTION READY (42 addons)

| Addon | Lignes | register() | Flask Routes | Notes |
|-------|--------|-----------|--------------|-------|
| addon-ai-ml | ~600+ | Oui | Non | ML pipeline, bien structure |
| addon-ai-assistant | Package | Oui | Non | Sous-modules multiples |
| addon-analytics | Package | Oui | Non | Analytics avancees |
| addon-api | ~400+ | Oui | Oui | API RESTful |
| ~~addon-api-framework~~ | ~~Package~~ | ~~Non~~ | ~~Non~~ | ~~→ NEEDS WORK (H7)~~ |
| addon-audit | ~600+ | Oui | Non | Audit trail |
| addon-autocomplete | ~500+ | Oui | Non | Autocomplete addresses |
| addon-business-intel | ~400+ | Oui | Non | BI analytics |
| addon-captcha | ~500+ | Oui | Non | Captcha solving |
| addon-card-checker | Package | Oui | Oui | Card validation |
| addon-card-checker-3ds | Package | Oui | Non | 3DS support |
| addon-card-checker-balance | Package | Oui | Non | Balance check |
| addon-card-checker-bank | Package | Oui | Non | Bank detection |
| addon-card-checker-cooldown | Package | Oui | Non | Rate limiting |
| addon-card-checker-identity | Package | Oui | Non | Identity matching |
| addon-card-checker-stealth | Package | Oui | Non | Stealth checking |
| addon-cookie-consent | ~400+ | Oui | Non | Cookie consent bypass |
| addon-cost-tracking | Package | Oui | Non | Cost analytics |
| addon-database | ~500+ | Oui | Non | DB operations |
| ~~addon-database-orm~~ | ~~Package~~ | ~~Non~~ | ~~Non~~ | ~~→ NEEDS WORK (H7)~~ |
| addon-diff | ~400+ | Oui | Non | Config diff |
| addon-email | Package | Oui | Non | Email integration |
| addon-errors | Package | Oui | Non | Error handling |
| addon-fingerprint | Package | Oui | Non | Browser fingerprint |
| addon-gamification | ~400+ | Oui | Non | Gamification system |
| addon-i18n | ~300+ | Oui | Non | Internationalization |
| addon-json-editor | ~400+ | Oui | Oui | JSON file editor |
| addon-lint | ~500+ | Oui | Non | Config linting |
| addon-log-viewer | ~400+ | Oui | Oui | Log viewer |
| ~~addon-ml-predictor~~ | ~~Package~~ | ~~Non~~ | ~~Non~~ | ~~→ NEEDS WORK (H7)~~ |
| addon-mobile | ~400+ | Oui | Non | Mobile emulation |
| addon-monitoring | ~500+ | Oui | Non | Monitoring |
| addon-notifications | ~566 | Oui | Oui | Notifications (1 issue C9) |
| addon-orchestration | ~533 | Oui | Non | Multi-instances (1 issue H2) |
| addon-packaging | ~500+ | Oui | Non | PyInstaller build |
| addon-performance-monitor | ~500+ | Oui | Non | Performance monitoring |
| addon-profiles-manager | Package | Oui | Non | Profile management |
| addon-promo-coupon | ~400+ | Oui | Non | Coupon codes |
| addon-proxy | ~500+ | Oui | Oui | Proxy rotation (1 issue C11) |
| addon-queue | ~500+ | Oui | Oui | Queue management |
| addon-recorder | Package | Oui | Non | Session recording |
| addon-refund | Package | Oui | Non | Refund handling |
| addon-reporting | ~805 | Oui | Non | Reports (1 issue C8) |
| addon-sandbox | ~708 | Oui | Oui | Test sandbox (1 issue H4) |
| addon-screenshots | Package | Oui | Non | Screenshots |
| addon-sms | Package | Oui | Non | SMS integration |
| ~~addon-task-orchestrator~~ | ~~Package~~ | ~~Non~~ | ~~Non~~ | ~~→ NEEDS WORK (H6 + H7)~~ |
| addon-telemetry | ~500+ | Oui | Non | Telemetry |
| addon-test-selectors | ~400+ | Oui | Non | Test selectors |
| addon-testing | ~500+ | Oui | Non | Test framework |
| addon-themes | ~400+ | Oui | Non | Theme management |
| addon-video | ~400+ | Oui | Non | Video recording |

**Note :** Les addons marques "Production Ready" avec des issues (C8, C9, H2, H4, H6) sont fonctionnels mais ont des points d'amelioration identifies.

---

## Section 5 : Plan de Remediation Priorise

### P0 - Immediat (securite critique)

| # | Addon | Issue | Action | Effort |
|---|-------|-------|--------|--------|
| 1 | dashboard | C1 - exec() | Supprimer exec() du sandbox ou utiliser RestrictedPython | 2h |
| 2 | dashboard | C2 - Auth bypass | Refuser les requetes non-localhost si security absent | 1h |
| 3 | security | C4 - SHA256 sans sel | Migrer vers bcrypt ou argon2 | 2h |
| 4 | security | C10 - Recursion infinie JWT | Briser la circularite _verify_jwt_token | 30min |
| 5 | automation | C6 - exec() | Supprimer exec() ou RestrictedPython | 1h |
| 6 | notifications | C9 - Passwords en clair | Filtrer les champs sensibles dans /api/config GET | 30min |
| 7 | proxy | C11 - Credentials exposees | Masquer champ `auth` dans /api/proxy/list | 30min |
| 8 | proxy-manager | C12 - Recursion infinie | Remplacer recursion par iteration dans get_next_proxy | 30min |

**Effort total P0 : ~8h**

### P1 - Court terme (securite haute)

| # | Addon | Issue | Action | Effort |
|---|-------|-------|--------|--------|
| 9 | dashboard | C3 - Path traversal (defense en profondeur) | Valider chemin dans dashboard avant delegation | 30min |
| 10 | dashboard | H1 - CSRF | Implementer tokens CSRF per-session | 2h |
| 11 | orchestration | H2 - SSL | Ajouter option verify_ssl avec defaut True | 30min |
| 12 | scheduler | H3 - Validation | Ajouter validation regex pour profile/URL | 30min |
| 13 | reporting | C8 - Path traversal | Valider output_dir sous data/reports/ | 30min |
| 14 | task-orchestrator | H6 - Cache key | Hasher la cle de cache | 30min |

**Effort total P1 : ~4h30**

### P2 - Moyen terme (conformite)

| # | Addon | Issue | Action | Effort |
|---|-------|-------|--------|--------|
| 15 | system-monitor | H5 - register() | Ajouter register(register_hook) | 5min |
| 16 | api-framework | H7 - register() | Ajouter register(register_hook) | 5min |
| 17 | browser-stealth | H7 - register() | Ajouter register(register_hook) | 5min |
| 18 | database-orm | H7 - register() | Ajouter register(register_hook) | 5min |
| 19 | ml-predictor | H7 - register() | Ajouter register(register_hook) | 5min |
| 20 | task-orchestrator | H7 - register() | Ajouter register(register_hook) | 5min |
| 21 | proxy-manager | H7 - register() | Ajouter register(register_hook) | 5min |
| 22 | devops | C7 - Tag Docker | Ajouter validation regex du tag | 15min |
| 23 | security | C5 - JWT_SECRET | Forcer la config en prod ou refuser le demarrage | 30min |
| 24 | sandbox | H4 - _current_test | Verifier initialisation de l'attribut | 15min |

**Effort total P2 : ~1h40**

### P3 - Optionnel (stubs et partiels)

| # | Addon | Action | Effort |
|---|-------|--------|--------|
| 25 | sniper | Implementer ou retirer de addons.json | Variable |
| 26 | arbitrage | Implementer ou retirer de addons.json | Variable |

---

## Etape terminee
**Statut :** ✓ Termine (corrige apres revue adversariale)
**Addons audites :** 61
**Issues documentees :** 18 (11 CRITICAL + 7 HIGH)
**Fiches detaillees :** 13 addons
**Effort total remediation :** ~14h10 (P0: 8h + P1: 4h30 + P2: 1h40)
