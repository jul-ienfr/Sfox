# 🔍 Diagnostic Dashboard - Problème de Chargement

## Symptôme
Le dashboard affiche "Chargement..." indéfiniment sans afficher le contenu.

## Causes Possibles

### 1. JavaScript ne se charge pas
**Vérifier** :
```
http://localhost:8766/static/js/app.js
http://localhost:8766/static/js/addon-loader.js
```

**Action** : Ouvre la console F12 → onglet Network → regarde si ces fichiers retournent 404

### 2. Erreur JavaScript
**Vérifier** : Console F12 → onglet Console → regarde les erreurs rouges

**Erreurs communes** :
- `Uncaught SyntaxError` → Erreur de syntaxe dans le JS
- `Failed to fetch` → API endpoint inaccessible
- `Cannot read property of undefined` → Variable non définie

### 3. API endpoints non accessibles
**Tester manuellement** :
```bash
curl http://localhost:8766/api/metrics
curl http://localhost:8766/api/profiles
curl http://localhost:8766/api/configs
curl http://localhost:8766/api/urls
curl http://localhost:8766/api/addons
curl http://localhost:8766/api/system/info
```

Si une de ces requêtes échoue, le JavaScript se bloque.

### 4. CORS ou sécurité
**Vérifier** : Console F12 → erreurs `CORS policy` ou `blocked by CORS`

## Solution Rapide - Version Minimaliste

Si le problème persiste, je vais créer une version ultra-simplifiée sans requêtes API qui affiche juste du contenu statique pour vérifier que le HTML/CSS fonctionne.

## Checklist Debug

1. ✅ Ouvrir http://localhost:8766/
2. ✅ Ouvrir F12 (DevTools)
3. ✅ Onglet Console → copier TOUTES les erreurs
4. ✅ Onglet Network → filtrer "JS" → voir si app.js et addon-loader.js sont chargés (200 OK)
5. ✅ Onglet Network → filtrer "XHR" → voir les requêtes API et leurs statuts

## Prochaines Actions

**Si tu vois des erreurs dans la console, partage-les moi** et je vais les corriger immédiatement.

**Si les fichiers JS ne se chargent pas (404)**, c'est un problème de routes dans le backend Python.

**Si les API échouent**, je vais ajouter des fallbacks pour qu'il affiche quand même quelque chose.
