"""Local Profiles, Encrypted Credential Vault & History Reset for JARVIS.

Provides:
- Multiple isolated profiles (default + user-created), each with its own
  conversation session, embedded browser partition key, and saved autofill details.
- Zero-dependency encrypted local vault (SHA-256 CTR keystream + HMAC tag with a
  0600-permission local key file inside JARVIS AI/workspace) so passwords are never
  stored as plaintext in SQLite.
- One-click history reset and full profile reset.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import base64
import datetime
import hashlib
import hmac
import os
import pathlib
import re
import secrets
import sqlite3
import typing
import uuid

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
DEFAULT_KEY_PATH = WORKSPACE_DIR / ".jarvis_vault_key"
PathLike = typing.Union[str, pathlib.Path]


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _resolve_db_path(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = pathlib.Path(db_path).expanduser() if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect(db_path: typing.Optional[PathLike] = None) -> sqlite3.Connection:
    path = _resolve_db_path(db_path)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def _load_or_create_key(key_path: typing.Optional[PathLike] = None) -> bytes:
    path = pathlib.Path(key_path).expanduser() if key_path is not None else DEFAULT_KEY_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raw = path.read_bytes()
        if len(raw) >= 32:
            return raw[:32]
    key = secrets.token_bytes(32)
    path.write_bytes(key)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_secret(plaintext: str, key_path: typing.Optional[PathLike] = None) -> str:
    if not plaintext:
        return ""
    key = _load_or_create_key(key_path)
    nonce = secrets.token_bytes(16)
    data = plaintext.encode("utf-8")
    stream = _keystream(key, nonce, len(data))
    ct = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    return base64.b64encode(nonce + tag + ct).decode("ascii")


def decrypt_secret(token: str, key_path: typing.Optional[PathLike] = None) -> str:
    if not token:
        return ""
    key = _load_or_create_key(key_path)
    raw = base64.b64decode(token.encode("ascii"))
    if len(raw) < 32:
        raise ValueError("Invalid encrypted secret.")
    nonce, tag, ct = raw[:16], raw[16:32], raw[32:]
    expected = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError("Vault integrity check failed.")
    stream = _keystream(key, nonce, len(ct))
    return bytes(a ^ b for a, b in zip(ct, stream)).decode("utf-8")


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").strip().lower()).strip("-")
    return slug[:40] or f"profile-{uuid.uuid4().hex[:6]}"


def init_profiles_tables(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = _resolve_db_path(db_path)
    conn = _connect(path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    full_name TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL DEFAULT '',
                    phone TEXT NOT NULL DEFAULT '',
                    address TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS vault_entries (
                    id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    site_label TEXT NOT NULL,
                    site_domain TEXT NOT NULL DEFAULT '',
                    username TEXT NOT NULL DEFAULT '',
                    password_enc TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_vault_profile
                    ON vault_entries (profile_id, site_label);
                """
            )
            row = conn.execute("SELECT id FROM profiles WHERE id = 'default'").fetchone()
            if not row:
                now = _utc_now()
                conn.execute(
                    """
                    INSERT INTO profiles (id, name, full_name, email, phone, address, created_at, updated_at)
                    VALUES ('default', 'Default', '', '', '', '', ?, ?)
                    """,
                    (now, now),
                )
    finally:
        conn.close()
    return path


def list_profiles(db_path: typing.Optional[PathLike] = None) -> list[dict[str, typing.Any]]:
    init_profiles_tables(db_path)
    conn = _connect(db_path)
    try:
        rows = conn.execute("SELECT * FROM profiles ORDER BY CASE WHEN id='default' THEN 0 ELSE 1 END, created_at ASC").fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def create_profile(
    name: str,
    full_name: str = "",
    email: str = "",
    phone: str = "",
    address: str = "",
    db_path: typing.Optional[PathLike] = None,
) -> dict[str, typing.Any]:
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Profile name cannot be empty.")
    init_profiles_tables(db_path)
    pid = _slugify(clean_name)
    now = _utc_now()
    conn = _connect(db_path)
    try:
        with conn:
            existing = conn.execute("SELECT id FROM profiles WHERE id = ?", (pid,)).fetchone()
            if existing:
                pid = f"{pid}-{uuid.uuid4().hex[:4]}"
            conn.execute(
                """
                INSERT INTO profiles (id, name, full_name, email, phone, address, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, clean_name[:80], full_name[:120], email[:160], phone[:40], address[:300], now, now),
            )
    finally:
        conn.close()
    return {
        "id": pid,
        "name": clean_name[:80],
        "full_name": full_name[:120],
        "email": email[:160],
        "phone": phone[:40],
        "address": address[:300],
        "created_at": now,
        "updated_at": now,
    }


def update_profile_details(
    profile_id: str,
    *,
    name: typing.Optional[str] = None,
    full_name: typing.Optional[str] = None,
    email: typing.Optional[str] = None,
    phone: typing.Optional[str] = None,
    address: typing.Optional[str] = None,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    init_profiles_tables(db_path)
    fields: list[str] = []
    values: list[typing.Any] = []
    if name is not None and name.strip():
        fields.append("name = ?")
        values.append(name.strip()[:80])
    if full_name is not None:
        fields.append("full_name = ?")
        values.append(full_name.strip()[:120])
    if email is not None:
        fields.append("email = ?")
        values.append(email.strip()[:160])
    if phone is not None:
        fields.append("phone = ?")
        values.append(phone.strip()[:40])
    if address is not None:
        fields.append("address = ?")
        values.append(address.strip()[:300])
    if not fields:
        return False
    fields.append("updated_at = ?")
    values.append(_utc_now())
    values.append(profile_id)
    conn = _connect(db_path)
    try:
        with conn:
            cur = conn.execute(f"UPDATE profiles SET {', '.join(fields)} WHERE id = ?", values)
            return cur.rowcount > 0
    finally:
        conn.close()


def reset_history(
    session_id: str = "default",
    db_path: typing.Optional[PathLike] = None,
) -> dict[str, int]:
    init_profiles_tables(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            c1 = conn.execute("DELETE FROM conversations WHERE session_id = ?", (session_id,)).rowcount
            c2 = conn.execute("DELETE FROM task_logs WHERE session_id = ?", (session_id,)).rowcount
    finally:
        conn.close()
    return {"conversations_deleted": max(0, c1), "logs_deleted": max(0, c2)}


def reset_profile(
    profile_id: str,
    delete_profile_record: bool = False,
    db_path: typing.Optional[PathLike] = None,
) -> dict[str, typing.Any]:
    init_profiles_tables(db_path)
    hist = reset_history(profile_id, db_path=db_path)
    conn = _connect(db_path)
    try:
        with conn:
            v_del = conn.execute("DELETE FROM vault_entries WHERE profile_id = ?", (profile_id,)).rowcount
            now = _utc_now()
            if delete_profile_record and profile_id != "default":
                conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            else:
                conn.execute(
                    "UPDATE profiles SET full_name='', email='', phone='', address='', updated_at=? WHERE id=?",
                    (now, profile_id),
                )
    finally:
        conn.close()
    return {
        "profile_id": profile_id,
        "deleted": bool(delete_profile_record and profile_id != "default"),
        "vault_entries_deleted": max(0, v_del),
        **hist,
    }


def upsert_vault_entry(
    profile_id: str,
    site_label: str,
    username: str,
    password: str,
    site_domain: str = "",
    notes: str = "",
    db_path: typing.Optional[PathLike] = None,
    key_path: typing.Optional[PathLike] = None,
) -> dict[str, typing.Any]:
    clean_label = (site_label or "").strip()
    if not clean_label:
        raise ValueError("Site label is required.")
    init_profiles_tables(db_path)
    entry_id = str(uuid.uuid4())
    now = _utc_now()
    enc_pw = encrypt_secret(password or "", key_path=key_path)
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO vault_entries (id, profile_id, site_label, site_domain, username, password_enc, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    profile_id,
                    clean_label[:120],
                    (site_domain or "").strip().lower()[:160],
                    (username or "").strip()[:160],
                    enc_pw,
                    (notes or "").strip()[:500],
                    now,
                ),
            )
    finally:
        conn.close()
    return {
        "id": entry_id,
        "profile_id": profile_id,
        "site_label": clean_label[:120],
        "site_domain": (site_domain or "").strip().lower()[:160],
        "username": (username or "").strip()[:160],
        "has_password": bool(password),
        "notes": (notes or "").strip()[:500],
        "updated_at": now,
    }


def list_vault_entries(
    profile_id: str = "default",
    db_path: typing.Optional[PathLike] = None,
) -> list[dict[str, typing.Any]]:
    init_profiles_tables(db_path)
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, profile_id, site_label, site_domain, username, password_enc, notes, updated_at
            FROM vault_entries
            WHERE profile_id = ?
            ORDER BY site_label ASC
            """,
            (profile_id,),
        ).fetchall()
    finally:
        conn.close()
    out: list[dict[str, typing.Any]] = []
    for row in rows:
        out.append(
            {
                "id": row["id"],
                "profile_id": row["profile_id"],
                "site_label": row["site_label"],
                "site_domain": row["site_domain"],
                "username": row["username"],
                "has_password": bool(row["password_enc"]),
                "notes": row["notes"],
                "updated_at": row["updated_at"],
            }
        )
    return out


def get_vault_secret(
    entry_id: str,
    db_path: typing.Optional[PathLike] = None,
    key_path: typing.Optional[PathLike] = None,
) -> typing.Optional[dict[str, typing.Any]]:
    init_profiles_tables(db_path)
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM vault_entries WHERE id = ?", (entry_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    return {
        "id": row["id"],
        "site_label": row["site_label"],
        "site_domain": row["site_domain"],
        "username": row["username"],
        "password": decrypt_secret(row["password_enc"], key_path=key_path) if row["password_enc"] else "",
    }


def delete_vault_entry(
    entry_id: str,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    init_profiles_tables(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            cur = conn.execute("DELETE FROM vault_entries WHERE id = ?", (entry_id,))
            return cur.rowcount > 0
    finally:
        conn.close()


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="jarvis_prof_test_") as tmp:
        db = pathlib.Path(tmp) / "test.db"
        kp = pathlib.Path(tmp) / "vault.key"
        init_profiles_tables(db)
        assert len(list_profiles(db)) == 1
        p = create_profile("Work", full_name="Ankush", email="a@example.com", db_path=db)
        assert update_profile_details(p["id"], phone="99999", db_path=db) is True
        v = upsert_vault_entry(p["id"], "GitHub", "ankush", "s3cr3t!", "github.com", db_path=db, key_path=kp)
        sec = get_vault_secret(v["id"], db_path=db, key_path=kp)
        assert sec is not None and sec["password"] == "s3cr3t!"
        assert delete_vault_entry(v["id"], db_path=db) is True
        print("All profiles & encrypted vault self-tests passed.")
