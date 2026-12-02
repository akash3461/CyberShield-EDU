"""
tests/test_url_engine.py
High-value tests for CyberShield URL detection (9-layer heuristic engine).
Tests: typosquatting, entropy/DGA, homoglyph, SSRF blocking, subdomain abuse.
"""
import asyncio
import pytest
from app.services.url_detector import url_detector


# ── Typosquatting ──────────────────────────────────────────────────────────────

def test_typosquatting_detected():
    """Levenshtein distance ≤ 2 from a popular domain should raise typosquatting flag."""
    result = asyncio.run(url_detector.analyze("http://g00gle.com", deep_scan=False))
    assert any("typosquat" in r.lower() or "typosquatting" in r.lower() for r in result["reasoning"]), \
        f"Expected typosquatting warning, got: {result['reasoning']}"


def test_exact_popular_domain_not_flagged_as_typosquatting():
    """Exact match to popular domain should NOT be flagged for typosquatting."""
    result = asyncio.run(url_detector.analyze("https://google.com", deep_scan=False))
    assert not any("typosquat" in r.lower() for r in result["reasoning"]), \
        f"Should not flag genuine google.com: {result['reasoning']}"


# ── Shannon Entropy / DGA Detection ───────────────────────────────────────────

def test_high_entropy_domain_flagged():
    """Machine-generated (DGA) domain must have entropy > 3.5."""
    result = asyncio.run(url_detector.analyze("http://axv12-z99-phish-portal.xyz", deep_scan=False))
    assert result["metadata"]["entropy"] > 3.5, \
        f"Expected entropy > 3.5, got {result['metadata']['entropy']}"


def test_low_entropy_domain_not_flagged_for_dga():
    """Simple common-word domain should have low entropy."""
    result = asyncio.run(url_detector.analyze("https://google.com", deep_scan=False))
    entropy = url_detector.calculate_entropy("google.com")
    assert entropy < 4.0, f"google.com entropy should be low, got {entropy}"


# ── Homoglyph Attack Detection ─────────────────────────────────────────────────

def test_homoglyph_cyrillic_detected():
    """Cyrillic 'а' (U+0430) in paypal should trigger homoglyph warning."""
    # pаypal.com – 'а' is Cyrillic
    result = asyncio.run(url_detector.analyze("http://p\u0430ypal.com", deep_scan=False))
    assert result["prediction"] == "scam", f"Expected scam, got {result['prediction']}"
    assert any("Homoglyph" in r for r in result["reasoning"]), \
        f"Expected Homoglyph in reasoning: {result['reasoning']}"


def test_homoglyph_ascii_domain_clean():
    """Pure ASCII domain with no look-alike chars should not trigger homoglyph."""
    assert not url_detector.check_homoglyphs("paypal.com"), \
        "paypal.com should NOT have homoglyphs"


# ── SSRF Protection ───────────────────────────────────────────────────────────

def test_ssrf_localhost_blocked():
    """SSRF: http://localhost should be blocked from deep scan."""
    safe, reason = url_detector.is_safe_url("http://localhost:8080/admin")
    assert safe is False, f"localhost should be blocked: {reason}"


def test_ssrf_private_ip_blocked():
    """SSRF: Private RFC1918 IP 192.168.x.x must be blocked."""
    safe, reason = url_detector.is_safe_url("http://192.168.1.1/api")
    assert safe is False, f"Private IP should be blocked: {reason}"


def test_ssrf_metadata_ip_blocked():
    """SSRF: AWS/GCP metadata endpoint 169.254.169.254 must be blocked."""
    safe, reason = url_detector.is_safe_url("http://169.254.169.254/latest/meta-data/")
    assert safe is False, f"Metadata IP should be blocked: {reason}"


def test_ssrf_valid_public_url_allowed():
    """SSRF: A syntactically valid public URL should pass the safety check."""
    safe, reason = url_detector.is_safe_url("https://example.com")
    assert safe is True, f"Public URL should pass: {reason}"


# ── Subdomain Abuse ───────────────────────────────────────────────────────────

def test_excessive_subdomains_flagged():
    """Deeply nested subdomain URL should raise subdomain abuse warning."""
    result = asyncio.run(url_detector.analyze(
        "http://paypal.com.secure.verify.login.xyz", deep_scan=False
    ))
    assert any("subdomain" in r.lower() for r in result["reasoning"]), \
        f"Expected subdomain abuse warning: {result['reasoning']}"


# ── Whitelist / Trust Engine ─────────────────────────────────────────────────

def test_whitelist_lowers_risk():
    """Trusted domains (e.g. github.com) should receive -0.50 risk offset and trust_info."""
    from app.database import SessionLocal
    from app.models.schema import VerifiedProvider

    db = SessionLocal()
    created = False
    try:
        existing = db.query(VerifiedProvider).filter(VerifiedProvider.official_url.contains("github.com")).first()
        if not existing:
            db.add(VerifiedProvider(
                name="GitHub",
                official_url="https://github.com",
                category="developer",
                security_tips="Always verify HTTPS"
            ))
            db.commit()
            created = True

        result = asyncio.run(url_detector.analyze("http://github.com/features", deep_scan=False))
        assert result["scam_score"] <= 0.0, \
            f"github.com with -0.50 trust offset and +0.10 http should stay <= 0.0, got {result['scam_score']}"
        assert result["forensics"]["trust_info"] is not None, "Expected trust_info metadata for github.com"
    finally:
        if created:
            db.query(VerifiedProvider).filter(VerifiedProvider.official_url == "https://github.com").delete()
            db.commit()
        db.close()
