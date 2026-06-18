"""Encrypted OAuth token storage for social media platform connections.

Tokens are encrypted at rest using AES-128-CBC with a key derived from the
app's SECRET_KEY. The encrypted blobs are stored in the platform_tokens table.

Trade-off: this is not a hardened HSM solution. It protects tokens from casual
database exfiltration (e.g., a misplaced backup) but assumes the app's
SECRET_KEY remains secret. For production, use a dedicated secrets manager
(e.g., AWS Secrets Manager, HashiCorp Vault) and replace this module.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.config import settings
from app.storage.db import get_db


# ── Key derivation ──
def _derive_key() -> bytes:
    """Derive a 16-byte AES key from the app's SECRET_KEY using SHA-256."""
    return hashlib.sha256(settings.secret_key.encode()).digest()[:16]


def _encrypt(plaintext: str) -> str:
    """Encrypt a plaintext string and return a base64-encoded ciphertext."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    key = _derive_key()
    iv = os.urandom(16)
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    encryptor = cipher.encryptor()

    # PKCS#7 padding
    plaintext_bytes = plaintext.encode()
    pad_len = 16 - (len(plaintext_bytes) % 16)
    padded = plaintext_bytes + bytes([pad_len] * pad_len)

    ciphertext = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode(iv + ciphertext).decode()


def _decrypt(encoded: str) -> str:
    """Decrypt a base64-encoded ciphertext back to the original plaintext."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    key = _derive_key()
    raw = base64.b64decode(encoded)
    iv, ciphertext = raw[:16], raw[16:]

    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()

    # Remove PKCS#7 padding
    pad_len = padded[-1]
    return padded[:-pad_len].decode()


@dataclass(frozen=True)
class PlatformToken:
    workspace_id: int
    platform: str
    access_token: str
    refresh_token: Optional[str] = None
    token_expires_at: Optional[str] = None
    scope: Optional[str] = None
    page_id: Optional[str] = None
    account_name: Optional[str] = None
    is_connected: bool = True


def store_token(token: PlatformToken) -> None:
    """Encrypt and store an OAuth token for a workspace+platform pair."""
    conn = get_db(settings.database_url)
    encrypted_access = _encrypt(token.access_token)
    encrypted_refresh = _encrypt(token.refresh_token) if token.refresh_token else None
    now = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """INSERT INTO platform_tokens
           (workspace_id, platform, access_token, refresh_token,
            token_expires_at, scope, page_id, account_name, is_connected,
            created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
           ON CONFLICT(workspace_id, platform) DO UPDATE SET
           access_token=excluded.access_token,
           refresh_token=excluded.refresh_token,
           token_expires_at=excluded.token_expires_at,
           scope=excluded.scope,
           page_id=excluded.page_id,
           account_name=excluded.account_name,
           is_connected=1,
           updated_at=excluded.updated_at""",
        (
            token.workspace_id,
            token.platform,
            encrypted_access,
            encrypted_refresh,
            token.token_expires_at,
            token.scope,
            token.page_id,
            token.account_name,
            now,
            now,
        ),
    )
    conn.commit()


def get_token(workspace_id: int, platform: str) -> Optional[PlatformToken]:
    """Retrieve and decrypt a stored token. Returns None if not found."""
    conn = get_db(settings.database_url)
    row = conn.execute(
        """SELECT workspace_id, platform, access_token, refresh_token,
                  token_expires_at, scope, page_id, account_name, is_connected
           FROM platform_tokens
           WHERE workspace_id = ? AND platform = ? AND is_connected = 1""",
        (workspace_id, platform),
    ).fetchone()

    if not row:
        return None

    return PlatformToken(
        workspace_id=row["workspace_id"],
        platform=row["platform"],
        access_token=_decrypt(row["access_token"]),
        refresh_token=_decrypt(row["refresh_token"]) if row["refresh_token"] else None,
        token_expires_at=row["token_expires_at"],
        scope=row["scope"],
        page_id=row["page_id"],
        account_name=row["account_name"],
        is_connected=bool(row["is_connected"]),
    )


def list_tokens(workspace_id: int) -> list[PlatformToken]:
    """List all connected platforms for a workspace (tokens NOT decrypted)."""
    conn = get_db(settings.database_url)
    rows = conn.execute(
        """SELECT platform, account_name, is_connected, token_expires_at, page_id
           FROM platform_tokens
           WHERE workspace_id = ? AND is_connected = 1""",
        (workspace_id,),
    ).fetchall()

    return [
        PlatformToken(
            workspace_id=workspace_id,
            platform=row["platform"],
            access_token="",  # Not decrypted for listing
            account_name=row["account_name"],
            is_connected=bool(row["is_connected"]),
            token_expires_at=row["token_expires_at"],
            page_id=row["page_id"],
        )
        for row in rows
    ]


def disconnect_token(workspace_id: int, platform: str) -> None:
    """Mark a platform connection as disconnected (soft delete)."""
    conn = get_db(settings.database_url)
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """UPDATE platform_tokens
           SET is_connected = 0, updated_at = ?
           WHERE workspace_id = ? AND platform = ?""",
        (now, workspace_id, platform),
    )
    conn.commit()
