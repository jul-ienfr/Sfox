#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon Security - Authentification JWT et gestion des permissions
Version 2.0 avec JWT réel, roles, et audit log complet
"""

import json
import logging
import sqlite3
import hashlib
import secrets
import time
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-security")

# JWT - avec fallback si non installé
try:
    import jwt
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False
    _logger.warning("PyJWT not installed. Run: pip install PyJWT>=2.8.0")

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_DB_PATH = _BASE_DIR / "data" / "security.db"
_logger = logging.getLogger("addon-security")

# Configuration JWT
import os as _os
# Le secret JWT est chargé depuis la variable d'environnement ou généré aléatoirement.
# En production, définir la variable JWT_SECRET pour persister les sessions entre redémarrages.
_jwt_secret_env = _os.environ.get("JWT_SECRET")
if _jwt_secret_env:
    JWT_SECRET = _jwt_secret_env
else:
    JWT_SECRET = secrets.token_urlsafe(64)
    _logger.warning("JWT_SECRET not set in environment. Using random secret (sessions won't persist across restarts).")
    _logger.warning("Set JWT_SECRET env variable for production use.")

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# Sessions en mémoire (fallback si JWT non disponible)
_SESSIONS = {}

# Rôles et permissions avec hiérarchie
ROLES = {
    "admin": {
        "name": "Administrateur",
        "level": 3,
        "permissions": ["*"],  # Toutes permissions
        "description": "Accès complet à toutes les fonctionnalités"
    },
    "operator": {
        "name": "Opérateur",
        "level": 2,
        "permissions": [
            "checkout.run", "checkout.view", "checkout.cancel",
            "profiles.view", "profiles.create", "profiles.edit",
            "configs.view", "configs.create", "configs.edit",
            "metrics.view",
            "queue.view", "queue.add"
        ],
        "description": "Peut lancer des checkouts, gérer les profils et voir les stats"
    },
    "viewer": {
        "name": "Lecteur",
        "level": 1,
        "permissions": [
            "metrics.view",
            "profiles.view",
            "configs.view",
            "logs.view"
        ],
        "description": "Accès en lecture seule"
    }
}

# Mappage des endpoints aux permissions requises
ENDPOINT_PERMISSIONS = {
    "POST:/api/checkout/start": "checkout.run",
    "POST:/api/checkout/cancel": "checkout.cancel",
    "DELETE:/api/profiles": "profiles.delete",
    "POST:/api/profiles": "profiles.create",
    "PUT:/api/profiles": "profiles.edit",
    "DELETE:/api/config": "configs.delete",
    "POST:/api/config": "configs.create",
    "PUT:/api/config": "configs.edit",
    "POST:/api/security/users/create": "admin",
    "DELETE:/api/security/users": "admin",
}


def _init_database():
    """Initialise la base de données SQLite."""
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(str(_DB_PATH))
    cursor = conn.cursor()
    
    # Table users
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'viewer',
            email TEXT,
            created_at TEXT NOT NULL,
            last_login TEXT,
            active INTEGER DEFAULT 1,
            failed_attempts INTEGER DEFAULT 0,
            locked_until TEXT
        )
    ''')
    
    # Table api_keys
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS api_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            name TEXT,
            permissions TEXT,
            created_at TEXT NOT NULL,
            expires_at TEXT,
            last_used TEXT,
            active INTEGER DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # Table audit_log
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            action TEXT NOT NULL,
            resource TEXT,
            details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            timestamp TEXT NOT NULL,
            status TEXT DEFAULT 'success'
        )
    ''')
    
    # Créer un utilisateur admin par défaut si aucun n'existe
    cursor.execute('SELECT COUNT(*) FROM users')
    if cursor.fetchone()[0] == 0:
        # Générer un mot de passe fort aléatoire au premier démarrage
        import string
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        default_password = ''.join(secrets.choice(alphabet) for _ in range(16))
        
        admin_hash = _hash_password(default_password)
        cursor.execute('''
            INSERT INTO users (username, password_hash, role, created_at, active)
            VALUES (?, ?, ?, ?, ?)
        ''', ('admin', admin_hash, 'admin', datetime.now().isoformat(), 1))
        
        _logger.warning("=" * 80)
        _logger.warning("[SECURITY] Default admin account created:")
        _logger.warning(f"[SECURITY]   Username: admin")
        _logger.warning(f"[SECURITY]   Password: {default_password}")
        _logger.warning("[SECURITY] SAVE THIS PASSWORD - You will need it to login!")
        _logger.warning("[SECURITY] Change it immediately via the dashboard after first login.")
        _logger.warning("=" * 80)
    
    conn.commit()
    conn.close()


def _hash_password(password: str) -> str:
    """Hash un mot de passe avec PBKDF2-SHA256 + sel aléatoire."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600_000)
    return f"{salt}${dk.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    """Vérifie un mot de passe (timing-safe)."""
    import hmac
    if "$" not in stored_hash:
        # Legacy SHA256 hash — verify and flag for migration
        legacy_hash = hashlib.sha256(password.encode()).hexdigest()
        return hmac.compare_digest(legacy_hash, stored_hash)
    salt, hash_hex = stored_hash.split("$", 1)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600_000)
    return hmac.compare_digest(dk.hex(), hash_hex)


def _create_jwt_token(user_id: int, username: str, role: str = "viewer") -> str:
    """Crée un token JWT."""
    if not JWT_AVAILABLE:
        # Fallback: token simple
        return _generate_session_token()
    
    payload = {
        "sub": username,
        "user_id": user_id,
        "role": role,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Vérifie et décode un token JWT."""
    if not JWT_AVAILABLE:
        # Fallback: vérifier token simple en mémoire
        return api_verify_token(token)
    
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return {
            "user_id": payload.get("user_id"),
            "username": payload.get("sub"),
            "role": payload.get("role"),
            "exp": payload.get("exp")
        }
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def _generate_session_token() -> str:
    """Génère un token de session sécurisé (fallback)."""
    return secrets.token_urlsafe(32)


def _log_audit(user_id: Optional[int], username: str, action: str, resource: str = None, 
               details: str = None, ip: str = None, user_agent: str = None, status: str = "success"):
    """Enregistre une action dans l'audit log."""
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO audit_log (user_id, username, action, resource, details, ip_address, user_agent, timestamp, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, username, action, resource, details, ip, user_agent, datetime.now().isoformat(), status))
        conn.commit()
        conn.close()
    except Exception as e:
        _logger.error(f"Audit log error: {e}")


def check_permission(session: Dict[str, Any], permission: str) -> bool:
    """Vérifie si une session a une permission."""
    if not session:
        return False
    
    role = session.get("role")
    if not role or role not in ROLES:
        return False
    
    role_info = ROLES[role]
    permissions = role_info["permissions"]
    
    # Admin a tout
    if "*" in permissions:
        return True
    
    # Vérifier la permission spécifique
    return permission in permissions


def check_role_level(session: Dict[str, Any], required_role: str) -> bool:
    """Vérifie si l'utilisateur a le niveau de rôle requis ou supérieur."""
    if not session:
        return False
    
    user_role = session.get("role")
    if not user_role or user_role not in ROLES:
        return False
    
    if required_role not in ROLES:
        return False
    
    user_level = ROLES[user_role]["level"]
    required_level = ROLES[required_role]["level"]
    
    return user_level >= required_level


def require_auth(handler) -> Optional[Dict[str, Any]]:
    """
    Vérifie l'authentification dans les headers d'une requête HTTP.
    
    Args:
        handler: L'objet HTTPRequestHandler avec les headers
    
    Returns:
        Dict avec les infos utilisateur ou None si non authentifié
    """
    auth_header = handler.headers.get("Authorization", "")
    
    if not auth_header.startswith("Bearer "):
        return None
    
    token = auth_header[7:]  # Retirer "Bearer "
    return _verify_jwt_token(token)


def api_login(username: str, password: str, ip: str = None) -> Dict[str, Any]:
    """API: Authentification utilisateur avec JWT."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, username, password_hash, role, active, failed_attempts, locked_until 
            FROM users WHERE username = ?
        ''', (username,))
        user = cursor.fetchone()
        
        if not user:
            _log_audit(None, username, "login", status="failed", ip=ip, details="User not found")
            return {"error": "Identifiants invalides", "authenticated": False}
        
        user_id, db_username, password_hash, role, active, failed_attempts, locked_until = user
        
        # Vérifier si le compte est verrouillé
        if locked_until:
            lock_time = datetime.fromisoformat(locked_until)
            if datetime.now() < lock_time:
                remaining = int((lock_time - datetime.now()).total_seconds() / 60)
                _log_audit(user_id, username, "login", status="failed", ip=ip, details="Account locked")
                return {"error": f"Compte verrouillé. Réessayez dans {remaining} minutes.", "authenticated": False}
            else:
                # Déverrouiller le compte
                cursor.execute('UPDATE users SET locked_until = NULL, failed_attempts = 0 WHERE id = ?', (user_id,))
        
        if not active:
            _log_audit(user_id, username, "login", status="failed", ip=ip, details="Account disabled")
            return {"error": "Compte désactivé", "authenticated": False}
        
        if not _verify_password(password, password_hash):
            # Incrémenter les tentatives échouées
            new_attempts = (failed_attempts or 0) + 1
            
            if new_attempts >= 5:
                # Verrouiller pour 15 minutes
                lock_until = (datetime.now() + timedelta(minutes=15)).isoformat()
                cursor.execute('UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?', 
                             (new_attempts, lock_until, user_id))
                _log_audit(user_id, username, "login", status="failed", ip=ip, details="Account locked after 5 attempts")
                conn.commit()
                conn.close()
                return {"error": "Trop de tentatives. Compte verrouillé pendant 15 minutes.", "authenticated": False}
            else:
                cursor.execute('UPDATE users SET failed_attempts = ? WHERE id = ?', (new_attempts, user_id))
                conn.commit()
            
            _log_audit(user_id, username, "login", status="failed", ip=ip, details="Wrong password")
            conn.close()
            return {"error": "Identifiants invalides", "authenticated": False}
        
        # Login réussi - réinitialiser les tentatives
        cursor.execute('UPDATE users SET failed_attempts = 0, locked_until = NULL, last_login = ? WHERE id = ?', 
                      (datetime.now().isoformat(), user_id))
        conn.commit()
        conn.close()
        
        # Générer le token JWT
        token = _create_jwt_token(user_id, db_username, role)
        
        # Aussi stocker en mémoire pour le fallback
        _SESSIONS[token] = {
            "user_id": user_id,
            "username": db_username,
            "role": role,
            "created_at": time.time(),
            "expires_at": time.time() + 3600 * JWT_EXPIRATION_HOURS
        }
        
        _log_audit(user_id, username, "login", status="success", ip=ip)
        
        return {
            "authenticated": True,
            "token": token,
            "token_type": "Bearer",
            "expires_in": JWT_EXPIRATION_HOURS * 3600,
            "user": {
                "id": user_id,
                "username": db_username,
                "role": role,
                "permissions": ROLES.get(role, {}).get("permissions", [])
            }
        }
    
    except Exception as e:
        _logger.error(f"Login error: {e}")
        return {"error": str(e), "authenticated": False}


def api_logout(token: str) -> Dict[str, Any]:
    """API: Déconnexion."""
    # Vérifier et logger la déconnexion
    session = _verify_jwt_token(token)
    if session:
        _log_audit(session.get("user_id"), session.get("username"), "logout", status="success")
    
    # Supprimer de la mémoire si présent
    if token in _SESSIONS:
        del _SESSIONS[token]
    
    return {"success": True, "message": "Déconnexion réussie"}


def api_verify_token(token: str) -> Optional[Dict[str, Any]]:
    """API: Vérifie un token (JWT ou session)."""
    # D'abord essayer JWT
    result = _verify_jwt_token(token)
    if result:
        return result
    
    # Fallback: vérifier en mémoire
    if token not in _SESSIONS:
        return None
    
    session = _SESSIONS[token]
    
    # Vérifier expiration
    if time.time() > session["expires_at"]:
        del _SESSIONS[token]
        return None
    
    return session


def api_get_current_user(token: str) -> Dict[str, Any]:
    """API: Récupère l'utilisateur actuel depuis le token."""
    session = _verify_jwt_token(token)
    if not session:
        return {"authenticated": False, "error": "Token invalide ou expiré"}
    
    return {
        "authenticated": True,
        "user": {
            "id": session.get("user_id"),
            "username": session.get("username"),
            "role": session.get("role"),
            "permissions": ROLES.get(session.get("role"), {}).get("permissions", [])
        }
    }


def api_list_users() -> Dict[str, Any]:
    """API: Liste tous les utilisateurs (admin seulement)."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, username, role, email, created_at, last_login, active 
            FROM users ORDER BY created_at DESC
        ''')
        rows = cursor.fetchall()
        conn.close()
        
        users = []
        for row in rows:
            users.append({
                "id": row[0],
                "username": row[1],
                "role": row[2],
                "role_name": ROLES.get(row[2], {}).get("name", row[2]),
                "email": row[3],
                "created_at": row[4],
                "last_login": row[5],
                "active": bool(row[6])
            })
        
        return {"success": True, "users": users}
    except Exception as e:
        return {"error": str(e), "users": []}


def api_create_user(username: str, password: str, role: str = "viewer", email: str = None) -> Dict[str, Any]:
    """API: Crée un nouvel utilisateur (admin seulement)."""
    _init_database()
    
    # Validation
    if not username or len(username) < 3:
        return {"error": "Le nom d'utilisateur doit faire au moins 3 caractères"}
    
    if not password or len(password) < 8:
        return {"error": "Le mot de passe doit faire au moins 8 caractères"}

    if role not in ROLES:
        return {"error": f"Rôle invalide. Doit être: {', '.join(ROLES.keys())}"}
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        password_hash = _hash_password(password)
        cursor.execute('''
            INSERT INTO users (username, password_hash, role, email, created_at, active)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (username, password_hash, role, email, datetime.now().isoformat(), 1))
        
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        _log_audit(None, "system", "user.create", resource=f"user:{user_id}", 
                   details=f"Created user {username} with role {role}")
        
        return {
            "success": True, 
            "user_id": user_id,
            "message": f"Utilisateur '{username}' créé avec succès"
        }
    except sqlite3.IntegrityError:
        return {"error": "Ce nom d'utilisateur existe déjà"}
    except Exception as e:
        return {"error": str(e)}


def api_change_password(token: str, current_password: str, new_password: str) -> Dict[str, Any]:
    """API: Change le mot de passe de l'utilisateur connecté."""
    _init_database()
    
    session = _verify_jwt_token(token)
    if not session:
        return {"error": "Non authentifié", "success": False}
    
    user_id = session.get("user_id")
    username = session.get("username")
    
    # Validation
    if not new_password or len(new_password) < 8:
        return {"error": "Le nouveau mot de passe doit faire au moins 8 caractères", "success": False}
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        # Vérifier le mot de passe actuel
        cursor.execute('SELECT password_hash FROM users WHERE id = ?', (user_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return {"error": "Utilisateur non trouvé", "success": False}
        
        if not _verify_password(current_password, row[0]):
            _log_audit(user_id, username, "password.change", status="failed", details="Wrong current password")
            conn.close()
            return {"error": "Mot de passe actuel incorrect", "success": False}
        
        # Mettre à jour le mot de passe
        new_hash = _hash_password(new_password)
        cursor.execute('UPDATE users SET password_hash = ? WHERE id = ?', (new_hash, user_id))
        conn.commit()
        conn.close()
        
        _log_audit(user_id, username, "password.change", status="success")
        
        return {"success": True, "message": "Mot de passe modifié avec succès"}
    except Exception as e:
        return {"error": str(e), "success": False}


def api_update_user(user_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
    """API: Met à jour un utilisateur (admin seulement)."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        updates = []
        params = []
        
        if "role" in data and data["role"] in ROLES:
            updates.append("role = ?")
            params.append(data["role"])
        
        if "email" in data:
            updates.append("email = ?")
            params.append(data["email"])
        
        if "active" in data:
            updates.append("active = ?")
            params.append(1 if data["active"] else 0)
        
        if "password" in data and data["password"]:
            updates.append("password_hash = ?")
            params.append(_hash_password(data["password"]))
        
        if not updates:
            conn.close()
            return {"error": "Aucune modification à effectuer"}
        
        params.append(user_id)
        query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(query, params)
        
        if cursor.rowcount == 0:
            conn.close()
            return {"error": "Utilisateur non trouvé"}
        
        conn.commit()
        conn.close()
        
        _log_audit(None, "admin", "user.update", resource=f"user:{user_id}", 
                   details=f"Updated fields: {', '.join(updates)}")
        
        return {"success": True, "message": "Utilisateur mis à jour"}
    except Exception as e:
        return {"error": str(e)}


def api_delete_user(user_id: int, requesting_user_id: int = None) -> Dict[str, Any]:
    """API: Supprime un utilisateur (admin seulement)."""
    _init_database()
    
    # Empêcher l'auto-suppression
    if requesting_user_id and user_id == requesting_user_id:
        return {"error": "Vous ne pouvez pas supprimer votre propre compte"}
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        # Vérifier que ce n'est pas le dernier admin
        cursor.execute('SELECT role FROM users WHERE id = ?', (user_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return {"error": "Utilisateur non trouvé"}
        
        if row[0] == "admin":
            cursor.execute('SELECT COUNT(*) FROM users WHERE role = ? AND active = 1', ("admin",))
            admin_count = cursor.fetchone()[0]
            if admin_count <= 1:
                conn.close()
                return {"error": "Impossible de supprimer le dernier administrateur"}
        
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        conn.close()
        
        _log_audit(requesting_user_id, "admin", "user.delete", resource=f"user:{user_id}")
        
        return {"success": True, "message": "Utilisateur supprimé"}
    except Exception as e:
        return {"error": str(e)}


def api_get_audit_log(limit: int = 100, user_id: Optional[int] = None, action: str = None) -> Dict[str, Any]:
    """API: Récupère l'audit log."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        query = '''
            SELECT id, user_id, username, action, resource, details, ip_address, timestamp, status
            FROM audit_log
        '''
        params = []
        conditions = []
        
        if user_id:
            conditions.append("user_id = ?")
            params.append(user_id)
        
        if action:
            conditions.append("action LIKE ?")
            params.append(f"%{action}%")
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        logs = []
        for row in rows:
            logs.append({
                "id": row[0],
                "user_id": row[1],
                "username": row[2],
                "action": row[3],
                "resource": row[4],
                "details": row[5],
                "ip_address": row[6],
                "timestamp": row[7],
                "status": row[8]
            })
        
        return {"success": True, "logs": logs, "total": len(logs)}
    except Exception as e:
        return {"error": str(e), "logs": []}


def api_get_roles() -> Dict[str, Any]:
    """API: Récupère la liste des rôles disponibles."""
    roles_list = []
    for role_id, role_info in ROLES.items():
        roles_list.append({
            "id": role_id,
            "name": role_info["name"],
            "level": role_info["level"],
            "description": role_info.get("description", ""),
            "permissions": role_info["permissions"]
        })
    return {"success": True, "roles": roles_list}


def api_get_auth_logs(limit: int = 20) -> Dict[str, Any]:
    """API: Récupère les logs d'authentification."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        cursor.execute('''
            SELECT username, ip_address, timestamp, status
            FROM audit_log 
            WHERE action = 'login'
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
        rows = cursor.fetchall()
        conn.close()
        
        logs = []
        for row in rows:
            logs.append({
                "username": row[0],
                "ip_address": row[1],
                "timestamp": row[2],
                "success": row[3] == "success"
            })
        
        return {"success": True, "logs": logs}
    except Exception as e:
        return {"error": str(e), "logs": []}


# Initialiser la DB au chargement du module
_init_database()


__all__ = [
    "api_login",
    "api_logout",
    "api_verify_token",
    "api_get_current_user",
    "api_list_users",
    "api_create_user",
    "api_change_password",
    "api_update_user",
    "api_delete_user",
    "api_get_audit_log",
    "api_get_auth_logs",
    "api_get_roles",
    "check_permission",
    "check_role_level",
    "require_auth",
    "ROLES",
    "ENDPOINT_PERMISSIONS",
    "JWT_AVAILABLE"
]
