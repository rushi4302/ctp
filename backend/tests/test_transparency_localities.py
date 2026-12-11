from datetime import datetime, timezone

from app.core.constants import CivicIssueStatus, ReportSeverity
from app.models.report import CivicIssue, CivicIssueStatusLog
from app.schemas.civic_issue import CivicIssueResponse


def _add_issue(db, *, status: str, locality: str = "Wagholi") -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(
        CivicIssue(
            title="Issue for locality score test",
            description="Test-only issue record",
            category="Other",
            status=status,
            severity=ReportSeverity.LOW.value,
            latitude=18.58,
            longitude=73.98,
            locality=locality,
            report_count=1,
            created_at=now,
            updated_at=now,
        )
    )
    db.flush()


def test_locality_statistics_and_score_use_only_locality_issue_records(client, db):
    for status in (
        CivicIssueStatus.RESOLVED.value,
        CivicIssueStatus.RESOLVED.value,
        CivicIssueStatus.CLOSED.value,
        CivicIssueStatus.ASSIGNED.value,
        CivicIssueStatus.PENDING.value,
    ):
        _add_issue(db, status=status)
    _add_issue(db, status=CivicIssueStatus.PENDING.value, locality="Kharadi")

    stats = client.get("/api/v1/transparency/stats", params={"locality": "Wagholi"})
    assert stats.status_code == 200
    data = stats.json()
    assert data["total_unique_civic_issues"] == 5
    assert data["resolved_issues"] == 2
    assert data["closed_issues"] == 1
    assert data["pending_issues"] == 1
    assert data["assigned_issues"] == 1
    assert data["in_progress_issues"] == 0
    assert data["open_issues"] == 2
    assert data["resolution_rate"] == 60.0

    score = client.get("/api/v1/transparency/health-score", params={"locality": "Wagholi"})
    assert score.status_code == 200
    score_data = score.json()
    assert score_data["locality"] == "Wagholi"
    assert score_data["total_issues_analyzed"] == 5
    assert score_data["overall_score"] == 84.0
    assert score_data["components"]["resolution_score"]["score"] == 60.0

    insufficient = client.get(
        "/api/v1/transparency/health-score", params={"locality": "Kharadi"}
    )
    assert insufficient.status_code == 200
    assert insufficient.json()["overall_score"] is None
    assert insufficient.json()["rating"] == "INSUFFICIENT_DATA"
    assert insufficient.json()["total_issues_analyzed"] == 1


def test_transparency_rejects_combined_ward_and_locality_filters(client):
    response = client.get(
        "/api/v1/transparency/health-score",
        params={"ward": "Ward A", "locality": "Wagholi"},
    )
    assert response.status_code == 422


def test_chi_recurrence_component_uses_recorded_recurrence_not_duplicate_reports(client, db):
    for _ in range(5):
        _add_issue(db, status=CivicIssueStatus.PENDING.value)
    issues = db.query(CivicIssue).order_by(CivicIssue.id.asc()).all()
    # A cluster of citizen submissions is counted separately from recurrence.
    issues[0].report_count = 3
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(
        CivicIssueStatusLog(
            civic_issue_id=issues[1].id,
            changed_by_id=None,
            previous_status="NONE",
            new_status=CivicIssueStatus.PENDING.value,
            comment="Possible recurrence: a nearby issue was recently resolved.",
            created_at=now,
        )
    )
    db.flush()

    response = client.get("/api/v1/transparency/health-score")
    assert response.status_code == 200
    component = response.json()["components"]["recurrence_health"]
    assert component["score"] == 94.0
    assert component["recurring_issues_count"] == 1
    assert "1/5 issues have a recorded recurrence" in component["description"]


def test_public_transparency_excludes_synthetic_demo_issues_and_keeps_threshold(client, db):
    for status in (
        CivicIssueStatus.RESOLVED.value,
        CivicIssueStatus.ASSIGNED.value,
        CivicIssueStatus.PENDING.value,
        CivicIssueStatus.IN_PROGRESS.value,
    ):
        _add_issue(db, status=status)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add_all([
        CivicIssue(
            title="[SYNTHETIC DEMO DATASET V2 001] Example roadside drain",
            description="Synthetic fixture; not a citizen submission.",
            category="Drainage Problem",
            status=CivicIssueStatus.RESOLVED.value,
            severity=ReportSeverity.MEDIUM.value,
            latitude=18.58,
            longitude=73.98,
            locality="Wagholi",
            report_count=1,
            created_at=now,
            updated_at=now,
        ),
        CivicIssue(
            title="Example synthetic fixture with unmarked title",
            description="The locality is an explicit synthetic test label.",
            category="Drainage Problem",
            status=CivicIssueStatus.RESOLVED.value,
            severity=ReportSeverity.MEDIUM.value,
            latitude=18.58,
            longitude=73.98,
            locality="Synthetic Test Location",
            report_count=1,
            created_at=now,
            updated_at=now,
        ),
    ])
    db.flush()

    stats_response = client.get("/api/v1/transparency/stats")
    assert stats_response.status_code == 200
    stats = stats_response.json()
    assert stats["total_unique_civic_issues"] == 4
    assert "Synthetic Test Location" not in stats["locality_distribution"]
    assert stats["locality_distribution"]["Wagholi"] == 4
    assert "exclude records marked as synthetic" in stats["data_notice"]

    score_response = client.get("/api/v1/transparency/health-score")
    assert score_response.status_code == 200
    score = score_response.json()
    assert score["rating"] == "INSUFFICIENT_DATA"
    assert score["overall_score"] is None
    assert score["total_issues_analyzed"] == 4

    map_response = client.get("/api/v1/transparency/map")
    assert map_response.status_code == 200
    assert all(point["locality"] != "Synthetic Test Location" for point in map_response.json())


def test_civic_issue_response_preserves_synthetic_marker_as_metadata(db):
    _add_issue(db, status=CivicIssueStatus.PENDING.value)
    issue = db.query(CivicIssue).one()
    issue.title = "[SYNTHETIC DEMO DATASET V2 001] Blocked roadside drain"
    db.flush()

    response = CivicIssueResponse.model_validate(issue)
    assert response.is_synthetic is True
    assert response.title.startswith("[SYNTHETIC DEMO")


def test_civic_issue_response_recognizes_explicit_synthetic_locality(db):
    _add_issue(db, status=CivicIssueStatus.PENDING.value, locality="Synthetic Test Location")
    issue = db.query(CivicIssue).one()
    issue.title = "Example fixture without a synthetic title marker"
    db.flush()

    response = CivicIssueResponse.model_validate(issue)
    assert response.is_synthetic is True
