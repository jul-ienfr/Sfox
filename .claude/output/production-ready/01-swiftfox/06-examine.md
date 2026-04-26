# 06 - Revue Adversariale : Swiftfox

**Date** : 2026-02-19
**Agents** : 3 (Sécurité, Logique, Performance)

---

## Constats de la Revue Adversariale

| ID | Sév. | Cat. | Validité | Fichier:Ligne | Problème | Risque prod | Action |
|----|------|------|----------|---------------|----------|-------------|--------|
| E-001 | CRITIQUE | Sécu | Réel | addon-security:187-194 | Hachage SHA256 brut sans sel pour les mots de passe. Vulnérable aux rainbow tables et attaques par dictionnaire. | Compromission des comptes utilisateurs | CORRIGER |
| E-002 | HAUTE | Sécu | Réel | addon-security:192-194 | Comparaison `==` pour la vérification de mot de passe — vulnérable aux attaques par timing | Extraction du hash caractère par caractère | CORRIGER |
| E-003 | HAUTE | Sécu | Réel | addon-security:497 | Minimum 4 caractères pour les mots de passe — trop faible | Mots de passe devinables par force brute | CORRIGER |
| E-004 | HAUTE | Perf | Réel | addon-dashboard:129-146 | `_rate_limit_store` dict grandit sans limite — jamais nettoyé des anciennes IP | Fuite mémoire sur dashboard long-running | CORRIGER |
| E-005 | MOYENNE | Sécu | Incertain | addon-dashboard:3734-3753 | exec() sandbox bypassable via `().__class__.__bases__[0].__subclasses__()` | Exécution de code arbitraire si utilisateur malveillant a accès | DOCUMENTER |
| E-006 | MOYENNE | Logique | Incertain | addon-queue:38-144 | Pas de verrouillage fichier pour les accès concurrents à la queue | Corruption rare (single-user typique) | DOCUMENTER |
| E-007 | MOYENNE | Perf | Réel | addon-dashboard:70-74 | `_running_checkouts` et logs en mémoire sans limite TTL | Fuite mémoire après de nombreux checkouts | DOCUMENTER |
| E-008 | MOYENNE | Perf | Réel | addon-dashboard:31-32 | `_active_threads` accumule des références à des threads terminés | Fuite mémoire mineure | DOCUMENTER |
| E-009 | BASSE | Logique | Bruit | addon-dashboard:78-79 | Cache addon modules sans invalidation | Comportement intentionnel (redémarrage requis) | IGNORER |
| E-010 | BASSE | Perf | Réel | requirements.txt:9 | `requests>=2.31.0` potentiellement vulnérable | Risque faible en contexte local | DOCUMENTER |
| E-011 | BASSE | Logique | Bruit | src/checkout_runner:495-521 | Addon stealth silencieux si échec chargement | Comportement attendu (fallback) | IGNORER |

**Résumé : 11 constats (1 critique, 3 hauts, 4 moyens, 3 bas)**
- Réels : 7
- Incertains : 2
- Bruit : 2

---

## Détail des constats critiques

### E-001 : Hachage SHA256 sans sel (CRITIQUE)

```python
# addon-security/__init__.py:187-194
def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def _verify_password(password: str, hash: str) -> bool:
    return _hash_password(password) == hash
```

**Problème** : SHA256 est un algorithme de hachage cryptographique rapide, pas un algorithme de hachage de mots de passe. Sans sel, identique mot de passe = identique hash. Les rainbow tables pour SHA256 sont largement disponibles.

**Fix recommandé** : Utiliser `bcrypt` ou `hashlib.pbkdf2_hmac` avec sel aléatoire et au moins 600k itérations.

### E-002 : Comparaison timing-unsafe (HAUTE)

La comparaison `==` entre hashes permet des attaques par timing side-channel. Fix : utiliser `hmac.compare_digest()`.

### E-003 : Mot de passe minimum 4 chars (HAUTE)

`addon-security/__init__.py:497` — minimum 4 caractères. Standard de sécurité minimum : 8 caractères.

### E-004 : Rate limiter memory leak (HAUTE)

`_rate_limit_store[ip]` accumule des timestamps pour chaque IP unique. Pas de nettoyage des IP inactives. Sur un dashboard exposé, chaque IP de scanner/bot crée une entrée permanente.

→ Résolution des constats en cours...
