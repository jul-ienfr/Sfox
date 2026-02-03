# Add-on Packaging

Scripts réels pour packager le projet (PyInstaller, Docker).

## PyInstaller (binaire)

**Script fourni** : depuis la racine du projet :

```bash
pip install pyinstaller
python addons/addon-packaging/build_pyinstaller.py
```

Sortie : `dist/CamoufoxOptimizer/` (dossier avec exe + addons, site_configs, data).

Binaire onefile (un seul .exe) : `python addons/addon-packaging/build_pyinstaller.py --onefile`  
→ `dist/CamoufoxOptimizer.exe` (placer addons/, site_configs/, data/ à côté au déploiement).

## Docker

**Fichiers à la racine** : `Dockerfile`, `requirements.txt`, `.dockerignore`.

```bash
docker build -t camoufox-optimizer .
docker run --rm -v "%cd%/profiles:/app/profiles" -v "%cd%/data:/app/data" camoufox-optimizer
```

Sous Linux/Mac : `-v "$(pwd)/profiles:/app/profiles" -v "$(pwd)/data:/app/data"`

L'image inclut src/, addons/, site_configs/ ; data/ et profiles/ sont montés au run.
