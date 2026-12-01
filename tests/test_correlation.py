"""
tests/test_correlation.py
Tests for CorrelationService: rule definitions, boost values, and compound detection.
"""
import pytest
from app.services.correlation_service import CorrelationService

correlation_service = CorrelationService()


# ── Individual Rule Tests ─────────────────────────────────────────────────────

def test_academic_financial_fraud_boost():
    """
    Rule: Academic Financial Fraud
    Conditions: FINANCIAL intent + ACADEMIC category
    Expected boost: +0.40
    """
    findings = {"intents": ["FINANCIAL"], "categories": ["ACADEMIC"]}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.40, abs=0.001), \
        f"Expected +0.40 boost, got {result['boost']}"
    assert len(result["reasons"]) >= 1


def test_social_redirection_scam_boost():
    """
    Rule: Social Redirection Scam
    Conditions: URGENCY intent + WhatsApp/Telegram platform
    Expected boost: +0.35
    """
    findings = {"intents": ["URGENCY"], "platform": "WhatsApp"}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.35, abs=0.001), \
        f"Expected +0.35 boost, got {result['boost']}"


def test_social_redirection_telegram_also_triggers():
    """Telegram should also trigger the Social Redirection rule."""
    findings = {"intents": ["URGENCY"], "platform": "Telegram"}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.35, abs=0.001)


def test_unverified_official_document_boost():
    """
    Rule: Unverified Official Document
    Conditions: low metadata_trust + OFFICIAL intent
    Expected boost: +0.30
    """
    findings = {"intents": ["OFFICIAL"], "metadata_trust": "low"}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.30, abs=0.001), \
        f"Expected +0.30 boost, got {result['boost']}"


def test_data_harvesting_bait_boost():
    """
    Rule: Data Harvesting Bait
    Conditions: DATA_HARVESTING intent
    Expected boost: +0.30
    """
    findings = {"intents": ["DATA_HARVESTING"]}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.30, abs=0.001)


def test_high_risk_infrastructure_boost():
    """
    Rule: High-Risk Link Infrastructure
    Conditions: url_status = suspicious + ACADEMIC intent
    Expected boost: +0.25
    """
    findings = {"intents": ["ACADEMIC"], "url_status": "suspicious"}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.25, abs=0.001)


# ── Compound Rule Tests ───────────────────────────────────────────────────────

def test_compound_fraud_multiple_rules_fire():
    """
    A compound academic phishing scam triggers both:
    - Academic Financial Fraud (+0.40)
    - High-Risk Infrastructure (+0.25)
    Total expected boost: +0.65
    """
    findings = {
        "intents": ["FINANCIAL", "ACADEMIC"],
        "categories": ["ACADEMIC"],
        "url_status": "suspicious"
    }
    result = correlation_service.evaluate(findings)
    assert result["boost"] == pytest.approx(0.65, abs=0.001), \
        f"Expected compound boost of 0.65, got {result['boost']}"
    assert len(result["reasons"]) >= 2


def test_no_match_gives_zero_boost():
    """Clean findings with no matching patterns should return zero boost."""
    findings = {"intents": [], "categories": [], "platform": "Unknown", "url_status": "safe"}
    result = correlation_service.evaluate(findings)
    assert result["boost"] == 0.0
    assert result["reasons"] == []


def test_all_five_rules_can_fire():
    """Check that all 5 correlation rules exist in the service."""
    rule_ids = [p["id"] for p in correlation_service.patterns]
    expected = {
        "academic_financial_fraud",
        "social_redirection_scam",
        "unverified_official",
        "high_risk_infrastructure",
        "comment_bait_harvesting"
    }
    assert expected.issubset(set(rule_ids)), \
        f"Missing rules: {expected - set(rule_ids)}"
