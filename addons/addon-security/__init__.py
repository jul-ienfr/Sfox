#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon Security - Authentification et gestion des permissions
Version simplifiée avec SQLite pour le stockage
"""

import json
import sqlite3
import hashlib
import secrets
import time
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_DB_PATH = _BASE_DIR / "data" / "security.db"
_SESSIONS = {}  # Sessions en mémoire

# Rôles et permissions
ROLES = {
    "admin": {
        "name": "Administrator",
        "permissions": ["*"]  # Toutes permissions
    },
    "operator": {
        "name": "Operator",
        "permissions": ["checkout.run", "profiles.view", "configs.view", "metrics.view"]
    },
    "viewer": {
        "name": "Viewer",
        "permissions": ["metrics.view", "profiles.view"]
    }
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
            active INTEGER DEFAULT 1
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
        admin_hash = _hash_password('admin123')
        cursor.execute('''
            INSERT INTO users (username, password_hash, role, created_at, active)
            VALUES (?, ?, ?, ?, ?)
        ''', ('admin', admin_hash, 'admin', datetime.now().isoformat(), 1))
    
    conn.commit()
    conn.close()


def _hash_password(password: str) -> str:
    """Hash un mot de passe avec SHA256."""
    return hashlib.sha256(password.encode()).hexdigest()


def _verify_password(password: str, hash: str) -> bool:
    """Vérifie un mot de passe."""
    return _hash_password(password) == hash


def _generate_session_token() -> str:
    """Génère un token de session sécurisé."""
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
    except Exception:
        pass  # Ne pas crasher si log échoue


def api_login(username: str, password: str, ip: str = None) -> Dict[str, Any]:
    """API: Authentification utilisateur."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, username, password_hash, role, active FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        
        if not user:
            _log_audit(None, username, "login", status="failed", ip=ip, details="User not found")
            return {"error": "Invalid credentials", "authenticated": False}
        
        user_id, db_username, password_hash, role, active = user
        
        if not active:
            _log_audit(user_id, username, "login", status="failed", ip=ip, details="Account disabled")
            return {"error": "Account disabled", "authenticated": False}
        
        if not _verify_password(password, password_hash):
            _log_audit(user_id, username, "login", status="failed", ip=ip, details="Wrong password")
            return {"error": "Invalid credentials", "authenticated": False}
        
        # Générer token de session
        token = _generate_session_token()
        _SESSIONS[token] = {
            "user_id": user_id,
            "username": db_username,
            "role": role,
            "created_at": time.time(),
            "expires_at": time.time() + 3600 * 8  # 8 heures
        }
        
        # Mettre à jour last_login
        cursor.execute('UPDATE users SET last_login = ? WHERE id = ?', (datetime.now().isoformat(), user_id))
        conn.commit()
        conn.close()
        
        _log_audit(user_id, username, "login", status="success", ip=ip)
        
        return {
            "authenticated": True,
            "token": token,
            "user": {
                "id": user_id,
                "username": db_username,
                "role": role
            }
        }
    
    except Exception as e:
        return {"error": str(e), "authenticated": False}


def api_logout(token: str) -> Dict[str, Any]:
    """API: Déconnexion."""
    if token in _SESSIONS:
        session = _SESSIONS[token]
        _log_audit(session["user_id"], session["username"], "logout", status="success")
        del _SESSIONS[token]
        return {"success": True}
    return {"error": "Invalid token"}


def api_verify_token(token: str) -> Optional[Dict[str, Any]]:
    """API: Vérifie un token de session."""
    if token not in _SESSIONS:
        return None
    
    session = _SESSIONS[token]
    
    # Vérifier expiration
    if time.time() > session["expires_at"]:
        del _SESSIONS[token]
        return None
    
    return session


def api_get_current_user(token: str) -> Dict[str, Any]:
    """API: Récupère l'utilisateur actuel."""
    session = api_verify_token(token)
    if not session:
        return {"error": "Not authenticated"}
    
    return {
        "authenticated": True,
        "user": {
            "id": session["user_id"],
            "username": session["username"],
            "role": session["role"]
        }
    }


def api_list_users() -> Dict[str, Any]:
    """API: Liste tous les utilisateurs."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, role, email, created_at, last_login, active FROM users')
        rows = cursor.fetchall()
        conn.close()
        
        users = []
        for row in rows:
            users.append({
                "id": row[0],
                "username": row[1],
                "role": row[2],
                "email": row[3],
                "created_at": row[4],
                "last_login": row[5],
                "active": bool(row[6])
            })
        
        return {"users": users}
    except Exception as e:
        return {"error": str(e), "users": []}


def api_create_user(username: str, password: str, role: str = "viewer", email: str = None) -> Dict[str, Any]:
    """API: Crée un nouvel utilisateur."""
    _init_database()
    
    if role not in ROLES:
        return {"error": f"Invalid role. Must be one of: {', '.join(ROLES.keys())}"}
    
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
        
        _log_audit(None, "system", "user.create", resource=f"user:{user_id}", details=f"Created user {username}")
        
        return {"success": True, "user_id": user_id}
    except sqlite3.IntegrityError:
        return {"error": "Username already exists"}
    except Exception as e:
        return {"error": str(e)}


def api_get_audit_log(limit: int = 100, user_id: Optional[int] = None) -> Dict[str, Any]:
    """API: Récupère l'audit log."""
    _init_database()
    
    try:
        conn = sqlite3.connect(str(_DB_PATH))
        cursor = conn.cursor()
        
        if user_id:
            cursor.execute('''
                SELECT id, user_id, username, action, resource, details, ip_address, timestamp, status
                FROM audit_log WHERE user_id = ?
                ORDER BY timestamp DESC LIMIT ?
            ''', (user_id, limit))
        else:
            cursor.execute('''
                SELECT id, user_id, username, action, resource, details, ip_address, timestamp, status
                FROM audit_log
                ORDER BY timestamp DESC LIMIT ?
            ''', (limit,))
        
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
        
        return {"logs": logs, "total": len(logs)}
    except Exception as e:
        return {"error": str(e), "logs": []}


def api_get_roles() -> Dict[str, Any]:
    """API: Récupère la liste des rôles disponibles."""
    return {"roles": ROLES}


def check_permission(session: Dict[str, Any], permission: str) -> bool:
    """Vérifie si une session a une permission."""
    if not session:
        return False
    
    role = session.get("role")
    if not role or role not in ROLES:
        return False
    
    permissions = ROLES[role]["permissions"]
    return "*" in permissions or permission in permissions


# Initialiser la DB au chargement du module
_init_database()


__all__ = [
    "api_login",
    "api_logout",
    "api_verify_token",
    "api_get_current_user",
    "api_list_users",
    "api_create_user",
    "api_get_audit_log",
    "api_get_roles",
    "check_permission",
    "ROLES"
]
