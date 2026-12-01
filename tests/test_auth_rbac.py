"""
tests/test_auth_rbac.py
Tests for JWT authentication, password hashing, token expiry, and RBAC enforcement.
Runs entirely in-memory SQLite (conftest.py wires DATABASE_URL=sqlite:///:memory:).
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.utils.auth import get_password_hash, verify_password, create_access_token, decode_access_token
from datetime import timedelta

client = TestClient(app)


# ── Password Hashing ──────────────────────────────────────────────────────────

def test_password_hash_is_not_plaintext():
    """Stored hash must not equal the original password."""
    pw = "supersecret123"
    hashed = get_password_hash(pw)
    assert hashed != pw, "Hash must not be stored as plaintext"


def test_password_verify_correct():
    """verify_password(plain, hash) must return True for the correct password."""
    pw = "supersecret123"
    hashed = get_password_hash(pw)
    assert verify_password(pw, hashed), "Correct password should verify successfully"


def test_password_verify_wrong():
    """verify_password with wrong password must return False."""
    hashed = get_password_hash("correct")
    assert not verify_password("wrong", hashed), "Wrong password must not verify"


# ── JWT Token Creation / Decoding ─────────────────────────────────────────────

def test_token_encodes_user_data():
    """Access token must decode back to the original payload."""
    payload = {"sub": "alice", "role": "student", "id": 42}
    token = create_access_token(data=payload)
    decoded = decode_access_token(token)
    assert decoded["sub"] == "alice"
    assert decoded["role"] == "student"
    assert decoded["id"] == 42


def test_expired_token_returns_none():
    """An immediately-expired token must decode to None."""
    token = create_access_token(data={"sub": "alice"}, expires_delta=timedelta(seconds=-1))
    result = decode_access_token(token)
    assert result is None, "Expired token should not decode successfully"


def test_tampered_token_returns_none():
    """A manually corrupted JWT signature must not decode."""
    token = create_access_token(data={"sub": "alice"}) + "TAMPERED"
    result = decode_access_token(token)
    assert result is None, "Tampered token should be rejected"


# ── API: Protected endpoints return 401 when unauthenticated ──────────────────

def test_admin_route_requires_auth():
    """GET /api/v1/admin/system/stats without token must return 401."""
    response = client.get("/api/v1/admin/system/stats")
    assert response.status_code == 401, \
        f"Expected 401, got {response.status_code}: {response.text}"


def test_gamification_profile_requires_auth():
    """GET /api/v1/gamification/profile without token must return 401."""
    response = client.get("/api/v1/gamification/profile")
    assert response.status_code == 401, \
        f"Expected 401, got {response.status_code}: {response.text}"


def test_student_cannot_access_admin():
    """A valid student JWT must be rejected with 403 on admin routes."""
    student_token = create_access_token(data={"sub": "bob", "role": "student", "id": 99})
    headers = {"Authorization": f"Bearer {student_token}"}
    response = client.get("/api/v1/admin/system/stats", headers=headers)
    assert response.status_code == 403, \
        f"Student role must be forbidden on admin routes, got {response.status_code}"


def test_admin_role_accepted():
    """A valid admin JWT should be accepted on admin routes (200 or 500 for missing DB, not 401/403)."""
    admin_token = create_access_token(data={"sub": "admin", "role": "admin", "id": 1})
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/api/v1/admin/system/stats", headers=headers)
    # Accept 200 (success) or 500 (DB not available in test) — but NOT 401/403
    assert response.status_code not in (401, 403), \
        f"Admin token must not be rejected with 401/403, got {response.status_code}"
