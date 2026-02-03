# Camoufox Optimizer - image pour exécution checkout (headless)
# Build : docker build -t camoufox-optimizer .
# Run   : docker run --rm -v "$(pwd)/profiles:/app/profiles" -v "$(pwd)/site_configs:/app/site_configs" -v "$(pwd)/data:/app/data" camoufox-optimizer [args]

FROM python:3.11-slim

WORKDIR /app

# Dépendances système pour Playwright
RUN apt-get update && apt-get install -y --no-install-recommends \
    libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
    libgbm1 libasound2 libpango-1.0-0 libcairo2 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN playwright install chromium
RUN playwright install-deps chromium 2>/dev/null || true

COPY src/ ./src/
COPY addons/ ./addons/
COPY site_configs/ ./site_configs/
RUN mkdir -p data profiles

# Monter au run : -v "$(pwd)/data:/app/data" -v "$(pwd)/profiles:/app/profiles"
# Point d'entrée : lancer le checkout (profil + URLs en args ou via env)
# Exemple : docker run ... camoufox-optimizer --profile MonProfil --url "https://..."
ENTRYPOINT ["python", "-B", "src/checkout_runner.py"]
CMD []
