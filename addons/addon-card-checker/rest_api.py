import logging

logger = logging.getLogger("addon-card-checker.rest_api")
"""
REST API complète pour Card Checker.

Ce module fournit une API REST complète avec FastAPI pour gérer
les tests de cartes bancaires, incluant l'authentification JWT,
les WebSockets temps réel, et la documentation OpenAPI.

Features:
    - FastAPI framework avec documentation automatique
    - Authentication JWT + API keys
    - Rate limiting par client
    - CORS configuré
    - WebSocket pour notifications temps réel
    - Endpoints complets pour CRUD cartes et tests

Classes:
    APIConfig: Configuration de l'API
    CardCheckerAPI: Application FastAPI principale

Endpoints:
    POST /api/cards: Ajouter une carte
    GET /api/cards: Liste des cartes
    POST /api/tests: Lancer un test
    GET /api/tests/{id}: Status d'un test
    GET /api/results: Résultats avec filtres
    GET /api/statistics: Statistiques globales
    WS /api/ws: WebSocket temps réel

Exemple:
    >>> from rest_api import CardCheckerAPI, APIConfig
    >>> config = APIConfig(host="0.0.0.0", port=8000)
    >>> api = CardCheckerAPI(config)
    >>> api.run()

Auteur: Claude Sonnet 4.5
Date: 2026-02-10
Version: 1.0.0
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any, Set
from datetime import datetime, timedelta
from pathlib import Path
import asyncio
import json
import secrets
import hashlib
import hmac

from fastapi import (
    FastAPI, HTTPException, Depends, WebSocket,
    WebSocketDisconnect, status, Header, Request
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import jwt
import uvicorn
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from .constants import is_success


__all__ = ["APIConfig", "CardCheckerAPI", "run_api"]


# ============================================================================
# Configuration
# ============================================================================

@dataclass
class APIConfig:
    """Configuration de l'API REST."""

    host: str = "0.0.0.0"
    port: int = 8000
    jwt_secret: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24
    api_key_length: int = 32

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_default: str = "100/minute"
    rate_limit_auth: str = "200/minute"
    rate_limit_tests: str = "20/minute"

    # CORS - restricted to localhost by default for security
    cors_enabled: bool = True
    cors_origins: List[str] = field(default_factory=lambda: [
        "http://localhost:5000", "http://localhost:8000",
        "http://127.0.0.1:5000", "http://127.0.0.1:8000"
    ])
    cors_methods: List[str] = field(default_factory=lambda: ["GET", "POST", "PUT", "PATCH", "DELETE"])
    cors_headers: List[str] = field(default_factory=lambda: ["Authorization", "Content-Type", "X-API-Key", "X-Admin-Token"])

    # Security
    require_auth: bool = True
    allow_api_keys: bool = True

    # Documentation
    docs_enabled: bool = True
    title: str = "Card Checker API"
    description: str = "API REST complète pour tests de cartes bancaires"
    version: str = "1.0.0"


# ============================================================================
# Pydantic Models
# ============================================================================

class CardCreate(BaseModel):
    """Modèle pour créer une carte."""
    number: str = Field(..., min_length=13, max_length=19)
    expiry_month: int = Field(..., ge=1, le=12)
    expiry_year: int = Field(..., ge=2024, le=2050)
    cvv: str = Field(..., min_length=3, max_length=4)
    cardholder_name: Optional[str] = None
    billing_zip: Optional[str] = None


class CardResponse(BaseModel):
    """Modèle de réponse pour une carte."""
    id: str
    number_masked: str
    expiry: str
    created_at: str
    status: str


class TestCreate(BaseModel):
    """Modèle pour créer un test."""
    card_id: str
    site_config: str
    amount: Optional[float] = 1.00
    currency: str = "USD"
    priority: str = "normal"


class TestResponse(BaseModel):
    """Modèle de réponse pour un test."""
    id: str
    card_id: str
    site_config: str
    status: str
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class TestResult(BaseModel):
    """Modèle de résultat de test."""
    test_id: str
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    error_category: Optional[str] = None
    screenshot_path: Optional[str] = None
    duration_ms: int
    timestamp: str


class Statistics(BaseModel):
    """Modèle de statistiques."""
    total_cards: int
    total_tests: int
    tests_passed: int
    tests_failed: int
    success_rate: float
    avg_duration_ms: float


class Token(BaseModel):
    """Modèle de token JWT."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class APIKeyCreate(BaseModel):
    """Modèle pour créer une API key."""
    name: str
    expires_days: Optional[int] = None


class APIKeyResponse(BaseModel):
    """Modèle de réponse pour une API key."""
    key: str
    name: str
    created_at: str
    expires_at: Optional[str] = None


# ============================================================================
# Authentication
# ============================================================================

class AuthManager:
    """Gestionnaire d'authentification JWT et API keys."""

    def __init__(self, config: APIConfig):
        self.config = config
        self.api_keys: Dict[str, Dict[str, Any]] = {}
        self.revoked_tokens: Set[str] = set()

    def create_token(self, user_id: str, scopes: List[str] = None) -> str:
        """Créer un token JWT."""
        now = datetime.utcnow()
        expires = now + timedelta(hours=self.config.jwt_expiration_hours)

        payload = {
            "sub": user_id,
            "iat": now,
            "exp": expires,
            "scopes": scopes or []
        }

        token = jwt.encode(
            payload,
            self.config.jwt_secret,
            algorithm=self.config.jwt_algorithm
        )

        return token

    def verify_token(self, token: str) -> Dict[str, Any]:
        """Vérifier et décoder un token JWT."""
        if token in self.revoked_tokens:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token révoqué"
            )

        try:
            payload = jwt.decode(
                token,
                self.config.jwt_secret,
                algorithms=[self.config.jwt_algorithm]
            )
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expiré"
            )
        except jwt.JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalide"
            )

    def revoke_token(self, token: str) -> None:
        """Révoquer un token."""
        self.revoked_tokens.add(token)

    def create_api_key(self, name: str, expires_days: Optional[int] = None) -> str:
        """Créer une API key."""
        key = secrets.token_urlsafe(self.config.api_key_length)

        expires_at = None
        if expires_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_days)

        self.api_keys[key] = {
            "name": name,
            "created_at": datetime.utcnow().isoformat(),
            "expires_at": expires_at.isoformat() if expires_at else None
        }

        return key

    def verify_api_key(self, key: str) -> bool:
        """Vérifier une API key."""
        if key not in self.api_keys:
            return False

        key_info = self.api_keys[key]
        if key_info["expires_at"]:
            expires = datetime.fromisoformat(key_info["expires_at"])
            if datetime.utcnow() > expires:
                return False

        return True

    def revoke_api_key(self, key: str) -> None:
        """Révoquer une API key."""
        if key in self.api_keys:
            del self.api_keys[key]


# ============================================================================
# WebSocket Manager
# ============================================================================

class WebSocketManager:
    """Gestionnaire de connexions WebSocket."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        """Accepter une connexion WebSocket."""
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        """Fermer une connexion WebSocket."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def send_message(self, message: Dict[str, Any], websocket: WebSocket):
        """Envoyer un message à une connexion."""
        await websocket.send_json(message)

    async def broadcast(self, message: Dict[str, Any]):
        """Broadcaster un message à toutes les connexions."""
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
# ============================================================================
# Rate Limiter
# ============================================================================

class RateLimiterManager:
    """Gestionnaire de rate limiting personnalisé."""

    def __init__(self):
        self.request_counts: Dict[str, List[datetime]] = {}

    def is_allowed(self, client_id: str, max_requests: int, window_seconds: int) -> bool:
        """Vérifier si une requête est autorisée."""
        now = datetime.utcnow()

        if client_id not in self.request_counts:
            self.request_counts[client_id] = []

        # Nettoyer les anciennes entrées
        window_start = now - timedelta(seconds=window_seconds)
        self.request_counts[client_id] = [
            ts for ts in self.request_counts[client_id]
            if ts > window_start
        ]

        # Vérifier la limite
        if len(self.request_counts[client_id]) >= max_requests:
            return False

        # Ajouter la requête actuelle
        self.request_counts[client_id].append(now)
        return True

    def reset(self, client_id: str):
        """Réinitialiser le compteur pour un client."""
        if client_id in self.request_counts:
            del self.request_counts[client_id]


# ============================================================================
# Main API Application
# ============================================================================

class CardCheckerAPI:
    """Application FastAPI principale pour Card Checker."""

    def __init__(self, config: APIConfig = None, data_dir: Path = None):
        self.config = config or APIConfig()
        self.data_dir = data_dir or Path("data")

        # Managers
        self.auth_manager = AuthManager(self.config)
        self.ws_manager = WebSocketManager()
        self.rate_limiter = RateLimiterManager()

        # Storage
        self.cards: Dict[str, Dict[str, Any]] = {}
        self.tests: Dict[str, Dict[str, Any]] = {}
        self.results: Dict[str, TestResult] = {}

        # FastAPI app
        self.app = self._create_app()
        self._setup_routes()

    def _create_app(self) -> FastAPI:
        """Créer l'application FastAPI."""
        app = FastAPI(
            title=self.config.title,
            description=self.config.description,
            version=self.config.version,
            docs_url="/docs" if self.config.docs_enabled else None,
            redoc_url="/redoc" if self.config.docs_enabled else None
        )

        # CORS
        if self.config.cors_enabled:
            app.add_middleware(
                CORSMiddleware,
                allow_origins=self.config.cors_origins,
                allow_credentials=True,
                allow_methods=self.config.cors_methods,
                allow_headers=self.config.cors_headers
            )

        return app

    def _get_current_user(
        self,
        credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
        x_api_key: Optional[str] = Header(None)
    ) -> Dict[str, Any]:
        """Dépendance pour authentification."""
        if not self.config.require_auth:
            return {"sub": "anonymous"}

        # Vérifier API key
        if x_api_key and self.config.allow_api_keys:
            if self.auth_manager.verify_api_key(x_api_key):
                return {"sub": "api_key", "key": x_api_key}

        # Vérifier JWT token
        if credentials:
            token = credentials.credentials
            return self.auth_manager.verify_token(token)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication requise"
        )

    def _check_rate_limit(self, request: Request, max_requests: int = 100):
        """Vérifier le rate limit."""
        if not self.config.rate_limit_enabled:
            return

        client_id = get_remote_address(request)
        if not self.rate_limiter.is_allowed(client_id, max_requests, 60):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit dépassé"
            )

    def _setup_routes(self):
        """Configurer les routes de l'API."""

        # ===== Authentication =====

        @self.app.post("/api/auth/token", response_model=Token, tags=["Authentication"])
        async def create_token(username: str, password: str):
            """Créer un token JWT. Credentials are checked against CARD_CHECKER_ADMIN_USER/PASS env vars."""
            import os
            expected_user = os.environ.get("CARD_CHECKER_ADMIN_USER")
            expected_pass = os.environ.get("CARD_CHECKER_ADMIN_PASS")

            if not expected_user or not expected_pass:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Admin credentials not configured. Set CARD_CHECKER_ADMIN_USER and CARD_CHECKER_ADMIN_PASS environment variables."
                )

            if secrets.compare_digest(username, expected_user) and secrets.compare_digest(password, expected_pass):
                token = self.auth_manager.create_token(username)
                return Token(
                    access_token=token,
                    expires_in=self.config.jwt_expiration_hours * 3600
                )

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Credentials invalides"
            )

        @self.app.post("/api/auth/api-keys", response_model=APIKeyResponse, tags=["Authentication"])
        async def create_api_key(
            data: APIKeyCreate,
            user: Dict = Depends(self._get_current_user)
        ):
            """Créer une API key."""
            key = self.auth_manager.create_api_key(data.name, data.expires_days)
            key_info = self.auth_manager.api_keys[key]

            return APIKeyResponse(
                key=key,
                name=key_info["name"],
                created_at=key_info["created_at"],
                expires_at=key_info["expires_at"]
            )

        # ===== Cards =====

        @self.app.post("/api/cards", response_model=CardResponse, tags=["Cards"])
        async def add_card(
            card: CardCreate,
            request: Request,
            user: Dict = Depends(self._get_current_user)
        ):
            """Ajouter une carte."""
            self._check_rate_limit(request, 100)

            card_id = f"card_{secrets.token_hex(8)}"
            now = datetime.utcnow().isoformat()

            # Masquer le numéro
            number_masked = card.number[:6] + "*" * (len(card.number) - 10) + card.number[-4:]

            self.cards[card_id] = {
                "id": card_id,
                "number": card.number,
                "number_masked": number_masked,
                "expiry_month": card.expiry_month,
                "expiry_year": card.expiry_year,
                "cvv": card.cvv,
                "cardholder_name": card.cardholder_name,
                "billing_zip": card.billing_zip,
                "created_at": now,
                "status": "active"
            }

            # Broadcast event
            await self.ws_manager.broadcast({
                "event": "card_added",
                "data": {"card_id": card_id}
            })

            return CardResponse(
                id=card_id,
                number_masked=number_masked,
                expiry=f"{card.expiry_month:02d}/{card.expiry_year}",
                created_at=now,
                status="active"
            )

        @self.app.get("/api/cards", response_model=List[CardResponse], tags=["Cards"])
        async def list_cards(
            request: Request,
            user: Dict = Depends(self._get_current_user),
            limit: int = 100,
            offset: int = 0
        ):
            """Lister les cartes."""
            self._check_rate_limit(request, 100)

            cards = list(self.cards.values())[offset:offset + limit]

            return [
                CardResponse(
                    id=c["id"],
                    number_masked=c["number_masked"],
                    expiry=f"{c['expiry_month']:02d}/{c['expiry_year']}",
                    created_at=c["created_at"],
                    status=c["status"]
                )
                for c in cards
            ]

        @self.app.get("/api/cards/{card_id}", response_model=CardResponse, tags=["Cards"])
        async def get_card(
            card_id: str,
            request: Request,
            user: Dict = Depends(self._get_current_user)
        ):
            """Récupérer une carte."""
            self._check_rate_limit(request, 100)

            if card_id not in self.cards:
                raise HTTPException(status_code=404, detail="Carte non trouvée")

            c = self.cards[card_id]
            return CardResponse(
                id=c["id"],
                number_masked=c["number_masked"],
                expiry=f"{c['expiry_month']:02d}/{c['expiry_year']}",
                created_at=c["created_at"],
                status=c["status"]
            )

        # ===== Tests =====

        @self.app.post("/api/tests", response_model=TestResponse, tags=["Tests"])
        async def create_test(
            test: TestCreate,
            request: Request,
            user: Dict = Depends(self._get_current_user)
        ):
            """Lancer un test."""
            self._check_rate_limit(request, 20)

            if test.card_id not in self.cards:
                raise HTTPException(status_code=404, detail="Carte non trouvée")

            test_id = f"test_{secrets.token_hex(8)}"
            now = datetime.utcnow().isoformat()

            self.tests[test_id] = {
                "id": test_id,
                "card_id": test.card_id,
                "site_config": test.site_config,
                "amount": test.amount,
                "currency": test.currency,
                "priority": test.priority,
                "status": "pending",
                "created_at": now,
                "started_at": None,
                "completed_at": None
            }

            # Simuler le démarrage du test (dans la vraie vie, appeler test_runner)
            asyncio.create_task(self._execute_test(test_id))

            # Broadcast event
            await self.ws_manager.broadcast({
                "event": "test_created",
                "data": {"test_id": test_id}
            })

            return TestResponse(**self.tests[test_id])

        @self.app.get("/api/tests/{test_id}", response_model=TestResponse, tags=["Tests"])
        async def get_test(
            test_id: str,
            request: Request,
            user: Dict = Depends(self._get_current_user)
        ):
            """Récupérer le status d'un test."""
            self._check_rate_limit(request, 200)

            if test_id not in self.tests:
                raise HTTPException(status_code=404, detail="Test non trouvé")

            return TestResponse(**self.tests[test_id])

        # ===== Results =====

        @self.app.get("/api/results", response_model=List[TestResult], tags=["Results"])
        async def get_results(
            request: Request,
            user: Dict = Depends(self._get_current_user),
            test_id: Optional[str] = None,
            status: Optional[str] = None,
            limit: int = 100,
            offset: int = 0
        ):
            """Récupérer les résultats avec filtres."""
            self._check_rate_limit(request, 200)

            results = list(self.results.values())

            # Filtrer
            if test_id:
                results = [r for r in results if r.test_id == test_id]
            if status:
                results = [r for r in results if r.status == status]

            return results[offset:offset + limit]

        # ===== Statistics =====

        @self.app.get("/api/statistics", response_model=Statistics, tags=["Statistics"])
        async def get_statistics(
            request: Request,
            user: Dict = Depends(self._get_current_user)
        ):
            """Récupérer les statistiques globales."""
            self._check_rate_limit(request, 100)

            total_cards = len(self.cards)
            total_tests = len(self.results)
            tests_passed = len([r for r in self.results.values() if is_success(r.status)])
            tests_failed = len([r for r in self.results.values() if r.status == "failed"])

            success_rate = (tests_passed / total_tests * 100) if total_tests > 0 else 0.0
            avg_duration = sum(r.duration_ms for r in self.results.values()) / total_tests if total_tests > 0 else 0.0

            return Statistics(
                total_cards=total_cards,
                total_tests=total_tests,
                tests_passed=tests_passed,
                tests_failed=tests_failed,
                success_rate=success_rate,
                avg_duration_ms=avg_duration
            )

        # ===== WebSocket =====

        @self.app.websocket("/api/ws")
        async def websocket_endpoint(websocket: WebSocket):
            """WebSocket endpoint pour temps réel."""
            await self.ws_manager.connect(websocket)

            try:
                while True:
                    # Recevoir des messages du client
                    data = await websocket.receive_json()

                    # Echo du message
                    await self.ws_manager.send_message({
                        "event": "echo",
                        "data": data
                    }, websocket)

            except WebSocketDisconnect:
                self.ws_manager.disconnect(websocket)

        # ===== Health Check =====

        @self.app.get("/health", tags=["Health"])
        async def health_check():
            """Health check endpoint."""
            return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

    async def _execute_test(self, test_id: str):
        """Exécuter un test (simulation)."""
        await asyncio.sleep(2)  # Simuler le temps d'exécution

        self.tests[test_id]["status"] = "running"
        self.tests[test_id]["started_at"] = datetime.utcnow().isoformat()

        await self.ws_manager.broadcast({
            "event": "test_started",
            "data": {"test_id": test_id}
        })

        await asyncio.sleep(3)

        # Simuler un résultat
        import random
        success = random.choice([True, False])

        self.tests[test_id]["status"] = "completed"
        self.tests[test_id]["completed_at"] = datetime.utcnow().isoformat()

        result = TestResult(
            test_id=test_id,
            status="success" if success else "failed",
            error_code="DECLINED" if not success else None,
            error_message="Card declined" if not success else None,
            error_category="card_error" if not success else None,
            screenshot_path=None,
            duration_ms=5000,
            timestamp=datetime.utcnow().isoformat()
        )

        self.results[test_id] = result

        await self.ws_manager.broadcast({
            "event": "test_completed",
            "data": {
                "test_id": test_id,
                "status": result.status
            }
        })

    def run(self, host: str = None, port: int = None):
        """Lancer le serveur API."""
        uvicorn.run(
            self.app,
            host=host or self.config.host,
            port=port or self.config.port
        )


# ============================================================================
# Helper Functions
# ============================================================================

def run_api(config: APIConfig = None, data_dir: Path = None):
    """Fonction helper pour lancer l'API."""
    api = CardCheckerAPI(config, data_dir)
    api.run()


if __name__ == "__main__":
    # Exemple d'utilisation
    config = APIConfig(
        host="0.0.0.0",
        port=8000,
        rate_limit_enabled=True,
        cors_enabled=True,
        docs_enabled=True
    )

    run_api(config)
