from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.models.report import CivicIssue
from app.services.civic_issue_service import CivicIssueService
from app.services.semantic_duplicate_service import SemanticDuplicateService


class FakeQuery:
    def __init__(self, issues):
        self.issues = issues

    def filter(self, *_conditions):
        return self

    def all(self):
        return self.issues


class FakeDB:
    def __init__(self, issues):
        self.issues = issues

    def query(self, _model):
        return FakeQuery(self.issues)


def issue(description, *, latitude=18.5204, longitude=73.8567, category="Pothole/Road Damage"):
    return SimpleNamespace(
        id=1,
        status="PENDING",
        category=category,
        ai_category=None,
        latitude=latitude,
        longitude=longitude,
        description=description,
    )


@pytest.fixture(autouse=True)
def semantic_enabled(monkeypatch):
    monkeypatch.setattr(settings, "semantic_duplicate_enabled", True)
    monkeypatch.setattr(settings, "semantic_duplicate_similarity_threshold", 0.86)


def test_semantic_match_handles_different_wording(monkeypatch):
    existing = issue("Deep hole has damaged pavement near the college entrance")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: [0.91])

    match = CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5209, 73.8567, "Pothole/Road Damage",
        "A large pothole by the college gate",
    )

    assert match is existing


@pytest.mark.parametrize(
    ("new_text", "old_text"),
    [
        ("सड़क पर बड़ा गड्ढा कॉलेज के पास", "Large pothole near the college on the road"),
        ("Road pe bada pothole college ke paas", "Large pothole near the college on the road"),
    ],
)
def test_semantic_matching_can_accept_cross_language_pair_with_encoder_score(
    monkeypatch, new_text, old_text
):
    existing = issue(old_text)
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: [0.90])
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5205, 73.8567, "Pothole/Road Damage", new_text
    ) is existing


def test_same_category_at_different_location_is_not_linked(monkeypatch):
    existing = issue("A damaged road surface with a deep hole", latitude=18.5300)
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda _query, passages: [0.99] if passages else [])
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5204, 73.8567, "Pothole/Road Damage", "Deep pothole"
    ) is None


def test_low_semantic_score_does_not_link_by_proximity_alone(monkeypatch):
    existing = issue("A damaged road surface with a deep hole")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: [0.50])
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.52041, 73.8567, "Pothole/Road Damage", "Water is leaking"
    ) is None


def test_semantic_match_requires_compatible_category(monkeypatch):
    existing = issue("A deep road pothole", category="Garbage")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda _query, passages: [0.99] if passages else [])
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5204, 73.8567, "Pothole/Road Damage", "Deep pothole"
    ) is None


def test_missing_semantic_model_uses_legacy_rule_based_fallback(monkeypatch):
    existing = issue("Pothole")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: None)
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.52041, 73.8567, "Pothole/Road Damage", "Unrelated wording"
    ) is existing


@pytest.mark.parametrize(
    ("new_text", "old_text"),
    [
        ("खराड़ी के पास सड़क में गहरा गड्ढा है", "खराड़ी के पास सड़क पर बड़ा गड्ढा दो दिनों से खुला है"),
        ("college ke paas pothole hai road par", "road pe bada pothole college ke paas hai"),
    ],
)
def test_rule_based_fallback_matches_hindi_and_hinglish(monkeypatch, new_text, old_text):
    monkeypatch.setattr(settings, "semantic_duplicate_enabled", False)
    existing = issue(old_text)
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.52041, 73.8567, "Pothole/Road Damage", new_text
    ) is existing


def test_rule_based_fallback_rejects_unrelated_complaint_pair(monkeypatch):
    monkeypatch.setattr(settings, "semantic_duplicate_enabled", False)
    existing = issue("Streetlight is broken near the school gate")
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5208, 73.8567, "Pothole/Road Damage", "Garbage collection was missed"
    ) is None


def test_missing_local_embedding_asset_does_not_trigger_a_download(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "semantic_duplicate_model_path", str(tmp_path / "missing-model"))
    monkeypatch.setattr(SemanticDuplicateService, "_model", None)
    monkeypatch.setattr(SemanticDuplicateService, "_load_attempted", False)

    assert SemanticDuplicateService.similarities("street light is broken", ["lamp is not working"]) is None
    assert SemanticDuplicateService._model is None


def test_invalid_or_empty_text_does_not_load_embedding_model(monkeypatch):
    monkeypatch.setattr(
        SemanticDuplicateService,
        "_load_model",
        lambda: (_ for _ in ()).throw(AssertionError("model should not load")),
    )

    assert SemanticDuplicateService.similarities("  ", ["A pothole near the bridge"]) is None
    assert SemanticDuplicateService.similarities(None, ["A pothole near the bridge"]) is None
    assert SemanticDuplicateService.similarities("A pothole", []) == []


def test_model_status_requires_enabled_and_loaded_local_weights(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "semantic_duplicate_enabled", False)
    disabled = SemanticDuplicateService.model_status()
    assert disabled["available"] is False
    assert disabled["status"] == "disabled"

    monkeypatch.setattr(settings, "semantic_duplicate_enabled", True)
    monkeypatch.setattr(settings, "semantic_duplicate_model_path", str(tmp_path / "missing"))
    monkeypatch.setattr(SemanticDuplicateService, "_model", None)
    monkeypatch.setattr(SemanticDuplicateService, "_load_attempted", False)
    unavailable = SemanticDuplicateService.model_status()
    assert unavailable["available"] is False
    assert unavailable["status"] == "unavailable"
    assert "not found" in unavailable["error"]


def test_close_same_category_with_moderate_semantic_score_links(monkeypatch):
    existing = issue("Deep pothole at the junction near the bus stop")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: [0.84])
    # ~11 m away, same category, semantic below the main threshold.
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5205, 73.8567, "Pothole/Road Damage",
        "The pothole is getting deeper after rain",
    ) is existing


def test_moderate_semantic_score_beyond_30m_does_not_link(monkeypatch):
    existing = issue("Deep pothole at the junction near the bus stop")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: [0.84])
    # ~55 m away: proximity floor does not apply and 0.84 < 0.86.
    assert CivicIssueService.find_matching_issue(
        FakeDB([existing]), 18.5209, 73.8567, "Pothole/Road Damage",
        "The road is getting worse after rain",
    ) is None


def test_explanation_lists_evidence(monkeypatch):
    existing = issue("Deep pothole at the junction near the bus stop")
    monkeypatch.setattr(SemanticDuplicateService, "similarities", lambda *_: [0.93])
    result = CivicIssueService.evaluate_duplicates(
        FakeDB([existing]), 18.5205, 73.8567, "Pothole/Road Damage", "Pothole near the bus stop junction",
    )
    assert result["match"] is existing
    assert result["method"] == "semantic+rules"
    assert any("semantic similarity 0.93" in reason for reason in result["best"]["reasons"])
    assert result["best"]["distance_m"] < 30


def test_empty_issue_category_never_matches():
    assert not CivicIssueService.categories_compatible("Garbage", "", None)
    assert CivicIssueService.categories_compatible("Pothole", "Pothole/Road Damage", None)
