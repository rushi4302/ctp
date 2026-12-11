"""
Civic Issue Service.

Manages the lifecycle of unique real-world Civic Issues and links citizen Reports
to them using explainable duplicate/related issue detection.
Enforces Role-Based Access Control (RBAC), audit logging, soft moderation,
and computes explainable Civic Health Scores.
"""

from datetime import datetime, timezone, timedelta
import logging
import re
from typing import List, Optional, Tuple, Dict, Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_

from app.core.config import settings
from app.core.constants import (
    CivicIssueStatus,
    LocationValidationStatus,
    ModerationStatus,
    ReportSeverity,
    ReportStatus,
)
from app.core.roles import UserRole
from app.models.report import (
    CivicIssue,
    CivicIssueStatusLog,
    Report,
    ReportStatusLog,
)
from app.models.user import User
from app.services.location_service import LocationService
from app.services.semantic_duplicate_service import SemanticDuplicateService
from app.services.ward_service import WardService

logger = logging.getLogger(__name__)

# Severity hierarchy for comparison
SEVERITY_WEIGHTS = {
    ReportSeverity.LOW.value: 1,
    ReportSeverity.MEDIUM.value: 2,
    ReportSeverity.HIGH.value: 3,
    ReportSeverity.CRITICAL.value: 4,
}

STOP_WORDS = {
    "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "of",
    "with", "is", "was", "are", "near", "by", "road", "street", "area",
    "please", "fix", "here", "there", "very", "big", "small",
    # Common Hindi/Hinglish function words. Keep issue nouns such as "sadak",
    # "gaddha", "naali", and "kachra" available to the rule matcher.
    "hai", "hain", "tha", "thi", "the", "ke", "ka", "ki", "ko",
    "se", "mein", "me", "par", "pe", "aur", "kaafi", "bahut",
    "koi", "ye", "yah", "woh", "vo", "kripya", "please",
}

# Heuristic floor used only together with the 30 m proximity gate. E5 cosine
# scores are compressed (unrelated civic complaints often score 0.80-0.85), so
# this is not a standalone duplicate signal. Not calibrated on labelled pairs.
SEMANTIC_PROXIMITY_FLOOR = 0.80


class CivicIssueService:
    @staticmethod
    def _sync_linked_report_statuses(
        db: Session,
        issue: CivicIssue,
        report_status: str,
        changed_by_id: Optional[int],
        now: datetime,
        comment: str,
    ) -> None:
        """Keep citizen report status and audit history aligned with its issue."""
        for report in issue.reports:
            if (
                report.moderation_status != ModerationStatus.ACTIVE.value
                or report.status == report_status
                or report.status in [ReportStatus.REJECTED.value, ReportStatus.FLAGGED.value]
            ):
                continue
            previous_status = report.status
            report.status = report_status
            report.updated_at = now
            db.add(
                ReportStatusLog(
                    report_id=report.id,
                    changed_by_id=changed_by_id,
                    previous_status=previous_status,
                    new_status=report_status,
                    comment=comment,
                    created_at=now,
                )
            )

    @staticmethod
    def _tokenize(text: str) -> set:
        """Tokenize text into lowercase alphanumeric words, filtering out short/stopwords."""
        if not text:
            return set()
        # Unicode word runs retain Devanagari and other scripts, allowing the
        # deterministic fallback to work for Hindi instead of silently
        # producing an empty token set.
        words = re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE)
        return {w for w in words if len(w) >= 3 and w not in STOP_WORDS}

    @classmethod
    def calculate_text_similarity(cls, text1: str, text2: str) -> float:
        """
        Explainable Jaccard similarity index between token sets of two descriptions.
        Range: 0.0 to 1.0.
        """
        tokens1 = cls._tokenize(text1)
        tokens2 = cls._tokenize(text2)
        if not tokens1 or not tokens2:
            return 0.0
        intersection = tokens1.intersection(tokens2)
        union = tokens1.union(tokens2)
        return float(len(intersection)) / float(len(union)) if union else 0.0

    @staticmethod
    def categories_compatible(category: str, issue_category: Optional[str], issue_ai_category: Optional[str] = None) -> bool:
        """Same platform category (case-insensitive), or the issue's AI category.

        Substring compatibility is kept for legacy composite labels such as
        "Pothole" vs "Pothole/Road Damage", but an empty value never matches.
        """
        clean = (category or "").strip().lower()
        if not clean:
            return False
        for other in (issue_category, issue_ai_category):
            other_clean = (other or "").strip().lower()
            if not other_clean:
                continue
            if clean == other_clean or clean in other_clean or other_clean in clean:
                return True
        return False

    @classmethod
    def evaluate_duplicates(
        cls,
        db: Session,
        lat: float,
        lon: float,
        category: str,
        description: str,
        max_radius_meters: float = 75.0,
        min_similarity: float = 0.20,
        image_bytes: Optional[bytes] = None,
        is_demo_data: Optional[bool] = None,
        exclude_issue_ids: Optional[set] = None,
    ) -> Dict[str, Any]:
        """
        Explainable duplicate/related issue detection.

        Gates (all required): issue is active (PENDING/ASSIGNED/IN_PROGRESS),
        compatible category, distance <= ``max_radius_meters``.
        Evidence (any one links the report):
          * semantic similarity >= configured threshold (when the optional
            multilingual E5 model is enabled and loaded),
          * token Jaccard similarity >= ``min_similarity``,
          * near-identical photograph (dHash Hamming distance <= 6),
          * rule fallback only (no semantic model): distance <= 30 m.
        Returns the chosen issue plus a per-candidate explanation.
        """
        from app.services.image_similarity_service import (
            ImageSimilarityService,
            NEAR_DUPLICATE_MAX_DISTANCE,
        )

        active_statuses = [
            CivicIssueStatus.PENDING.value,
            CivicIssueStatus.ASSIGNED.value,
            CivicIssueStatus.IN_PROGRESS.value,
        ]
        query = db.query(CivicIssue).filter(CivicIssue.status.in_(active_statuses))
        if is_demo_data is not None:
            # Demonstration submissions only link to demonstration issues and
            # real submissions never link to them.
            query = query.filter(CivicIssue.is_demo_data.is_(bool(is_demo_data)))
        active_issues = query.all()

        candidates = []
        for issue in active_issues:
            if exclude_issue_ids and issue.id in exclude_issue_ids:
                continue
            if bool(getattr(issue, "is_demo_data", False)) != bool(is_demo_data) and is_demo_data is not None:
                continue
            if not cls.categories_compatible(category, issue.category, getattr(issue, "ai_category", None)):
                continue
            distance = LocationService.haversine_distance_meters(lat, lon, issue.latitude, issue.longitude)
            if distance <= max_radius_meters:
                candidates.append((issue, distance))

        semantic_scores = None
        semantic_used = False
        if settings.semantic_duplicate_enabled and candidates:
            semantic_scores = SemanticDuplicateService.similarities(
                description, [issue.description or "" for issue, _ in candidates]
            )
            semantic_used = semantic_scores is not None
        method = "semantic+rules" if semantic_used else "rules"
        threshold = settings.semantic_duplicate_similarity_threshold

        image_hash = ImageSimilarityService.dhash(image_bytes) if image_bytes else None
        evaluated = []
        for index, (issue, distance) in enumerate(candidates):
            text_similarity = cls.calculate_text_similarity(description, issue.description)
            semantic = semantic_scores[index] if semantic_used else None
            media_urls = [
                media.file_url
                for report in (getattr(issue, "reports", None) or [])
                for media in (getattr(report, "media", None) or [])
            ]
            image_distance = ImageSimilarityService.min_distance(image_hash, media_urls) if image_hash is not None else None

            reasons = []
            if semantic is not None and semantic >= threshold:
                reasons.append(f"semantic similarity {semantic:.2f} >= {threshold:.2f}")
            if text_similarity >= min_similarity:
                reasons.append(f"keyword overlap {text_similarity:.2f} >= {min_similarity:.2f}")
            if image_distance is not None and image_distance <= NEAR_DUPLICATE_MAX_DISTANCE:
                reasons.append(f"near-identical photo (hash distance {image_distance}/64)")
            if not semantic_used and distance <= 30.0:
                reasons.append(f"same category within 30 m ({distance:.0f} m)")
            elif semantic is not None and distance <= 30.0 and semantic >= SEMANTIC_PROXIMITY_FLOOR and not reasons:
                # Very close, same category and moderately similar wording.
                reasons.append(
                    f"same category within 30 m ({distance:.0f} m) and semantic similarity {semantic:.2f} >= {SEMANTIC_PROXIMITY_FLOOR:.2f}"
                )
            evaluated.append({
                "issue": issue,
                "issue_id": issue.id,
                "distance_m": round(distance, 1),
                "text_similarity": round(text_similarity, 3),
                "semantic_similarity": round(semantic, 3) if semantic is not None else None,
                "image_hash_distance": image_distance,
                "matched": bool(reasons),
                "reasons": reasons,
            })

        matched = [item for item in evaluated if item["matched"]]
        best = None
        if matched:
            # Strongest semantic evidence first (when present), then distance.
            best = max(
                matched,
                key=lambda item: (
                    item["semantic_similarity"] if item["semantic_similarity"] is not None else -1.0,
                    -item["distance_m"],
                ),
            )
        return {
            "match": best["issue"] if best else None,
            "method": method,
            "semantic_threshold": threshold if semantic_used else None,
            "radius_m": max_radius_meters,
            "best": {k: v for k, v in best.items() if k != "issue"} if best else None,
            "candidates": [{k: v for k, v in item.items() if k != "issue"} for item in evaluated],
        }

    @classmethod
    def find_matching_issue(
        cls,
        db: Session,
        lat: float,
        lon: float,
        category: str,
        description: str,
        max_radius_meters: float = 75.0,
        min_similarity: float = 0.20,
    ) -> Optional[CivicIssue]:
        """Backward-compatible wrapper returning only the matched issue."""
        return cls.evaluate_duplicates(
            db, lat, lon, category, description,
            max_radius_meters=max_radius_meters, min_similarity=min_similarity,
        )["match"]

    @classmethod
    def find_recent_resolved_issue(
        cls, db: Session, report: Report, radius_m: float = 75.0, days: int = 90
    ) -> Optional[Tuple[CivicIssue, float]]:
        """A recently resolved/closed issue of the same category nearby (recurrence hint)."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        query = db.query(CivicIssue).filter(
            CivicIssue.status.in_([CivicIssueStatus.RESOLVED.value, CivicIssueStatus.CLOSED.value]),
            CivicIssue.updated_at >= cutoff,
            CivicIssue.is_demo_data.is_(bool(report.is_demo_data)),
        )
        best = None
        for issue in query.all():
            if not cls.categories_compatible(report.category, issue.category, issue.ai_category):
                continue
            distance = LocationService.haversine_distance_meters(
                report.latitude, report.longitude, issue.latitude, issue.longitude
            )
            if distance <= radius_m and (best is None or distance < best[1]):
                best = (issue, distance)
        return best

    @classmethod
    def attach_report_to_issue(
        cls,
        db: Session,
        report: Report,
        issue: CivicIssue,
        match_explanation: Optional[str] = None,
    ) -> CivicIssue:
        """
        Attaches a citizen submission (Report) to an existing Civic Issue.
        Increments report count and records audit history.
        """
        now = datetime.now(timezone.utc)
        report.civic_issue_id = issue.id
        issue.report_count += 1
        issue.updated_at = now

        # Elevate severity if new report is more severe
        report_sev_weight = SEVERITY_WEIGHTS.get(report.severity, 2)
        issue_sev_weight = SEVERITY_WEIGHTS.get(issue.severity, 2)
        if report_sev_weight > issue_sev_weight:
            issue.severity = report.severity

        # Add status log entry to issue
        log = CivicIssueStatusLog(
            civic_issue_id=issue.id,
            changed_by_id=report.reporter_id,
            previous_status=issue.status,
            new_status=issue.status,
            comment=(
                f"New citizen submission (Report #{report.id}) linked as duplicate/related issue."
                + (f" Evidence: {match_explanation}." if match_explanation else "")
            ),
            created_at=now,
        )
        db.add(log)
        db.commit()
        db.refresh(issue)
        return issue

    @classmethod
    def create_issue_from_report(
        cls,
        db: Session,
        report: Report,
        ward: Optional[str] = None,
        creation_note: Optional[str] = None,
    ) -> CivicIssue:
        """
        Creates a new Civic Issue representing a newly identified civic problem
        from an initial citizen Report submission.
        """
        now = datetime.now(timezone.utc)
        assigned_ward = ward or report.ward or WardService.assign_ward(report.latitude, report.longitude)

        issue = CivicIssue(
            title=report.title,
            description=report.description,
            category=report.category,
            status=CivicIssueStatus.PENDING.value,
            severity=report.severity,
            latitude=report.latitude,
            longitude=report.longitude,
            address=report.address,
            locality=report.locality,
            city=report.city,
            district=report.district,
            state=report.state,
            postal_code=report.postal_code,
            ward=assigned_ward,
            report_count=1,
            assigned_department_id=report.assigned_department_id,
            assigned_worker_id=None,
            ai_category=report.ai_category,
            ai_confidence=report.ai_confidence,
            is_demo_data=bool(report.is_demo_data),
            created_at=now,
            updated_at=now,
        )
        db.add(issue)
        db.flush()

        # Link report
        report.civic_issue_id = issue.id

        # Status log
        log = CivicIssueStatusLog(
            civic_issue_id=issue.id,
            changed_by_id=report.reporter_id,
            previous_status="NONE",
            new_status=CivicIssueStatus.PENDING.value,
            comment=f"Civic Issue created from initial citizen Report #{report.id}."
            + (f" {creation_note}" if creation_note else ""),
            created_at=now,
        )
        db.add(log)
        db.commit()
        db.refresh(issue)
        return issue

    @classmethod
    def process_report_civic_issue_linkage(
        cls,
        db: Session,
        report: Report,
        image_bytes: Optional[bytes] = None,
    ) -> Tuple[CivicIssue, bool]:
        """
        Checks for an existing active Civic Issue.
        If found, attaches the report. Otherwise creates a new Civic Issue.
        Returns (issue, is_duplicate). The explanation is stored on
        ``report.duplicate_detection`` (transient) for the API response.
        """
        evaluation = cls.evaluate_duplicates(
            db=db,
            lat=report.latitude,
            lon=report.longitude,
            category=report.category,
            description=report.description,
            image_bytes=image_bytes,
            is_demo_data=bool(report.is_demo_data),
        )
        matching_issue = evaluation["match"]
        summary = {k: v for k, v in evaluation.items() if k != "match"}

        if matching_issue:
            explanation = "; ".join(evaluation["best"]["reasons"]) + f"; {evaluation['best']['distance_m']:.0f} m from the issue"
            updated_issue = cls.attach_report_to_issue(db, report, matching_issue, match_explanation=explanation)
            summary.update({"linked_to_existing_issue": True, "issue_id": updated_issue.id,
                            "report_count": updated_issue.report_count, "explanation": explanation})
            report.duplicate_detection = summary
            return updated_issue, True

        note = None
        recurrence = cls.find_recent_resolved_issue(db, report)
        if recurrence:
            previous, distance = recurrence
            note = (
                f"Possible recurrence: issue #{previous.id} in the same category was "
                f"{previous.status.lower()} {distance:.0f} m away; a new issue was opened for review."
            )
            summary["possible_recurrence_of_issue_id"] = previous.id
        new_issue = cls.create_issue_from_report(db, report, creation_note=note)
        summary.update({"linked_to_existing_issue": False, "issue_id": new_issue.id,
                        "report_count": new_issue.report_count,
                        "explanation": note or "No active issue of a compatible category with matching evidence nearby; a new civic issue was created."})
        report.duplicate_detection = summary
        return new_issue, False

    @classmethod
    def get_civic_issues(
        cls,
        db: Session,
        status_filter: Optional[str] = None,
        category: Optional[str] = None,
        ward: Optional[str] = None,
        assigned_worker_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 50,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: Optional[float] = None,
    ) -> List[CivicIssue]:
        """Queries civic issues with filters and optional proximity."""
        query = db.query(CivicIssue).options(
            joinedload(CivicIssue.assigned_worker),
            joinedload(CivicIssue.reports),
        )

        if status_filter and status_filter.strip():
            query = query.filter(CivicIssue.status == status_filter.strip())

        if category and category.strip():
            query = query.filter(CivicIssue.category == category.strip())

        if ward and ward.strip():
            query = query.filter(CivicIssue.ward == ward.strip())

        if assigned_worker_id:
            query = query.filter(CivicIssue.assigned_worker_id == assigned_worker_id)

        query = query.order_by(CivicIssue.created_at.desc())
        issues = query.offset(skip).limit(limit).all()

        if lat is not None and lon is not None and radius_km is not None:
            max_dist_m = radius_km * 1000.0
            filtered = []
            for issue in issues:
                dist = LocationService.haversine_distance_meters(lat, lon, issue.latitude, issue.longitude)
                if dist <= max_dist_m:
                    filtered.append(issue)
            issues = filtered

        return issues

    @classmethod
    def get_civic_issue_by_id(cls, db: Session, issue_id: int) -> Optional[CivicIssue]:
        """Fetches full Civic Issue with linked reports and status logs."""
        return (
            db.query(CivicIssue)
            .options(
                joinedload(CivicIssue.assigned_worker),
                joinedload(CivicIssue.reports).joinedload(Report.media),
                joinedload(CivicIssue.status_logs).joinedload(CivicIssueStatusLog.changed_by),
            )
            .filter(CivicIssue.id == issue_id)
            .first()
        )

    @classmethod
    def update_status(
        cls,
        db: Session,
        issue_id: int,
        new_status: str,
        user: User,
        comment: Optional[str] = None,
    ) -> CivicIssue:
        """
        Transitions Civic Issue status with RBAC enforcement and audit logging.
        """
        # RBAC Check first: Citizens cannot modify municipal workflow
        user_role = user.role
        if user_role in [UserRole.CITIZEN]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Citizens are not authorized to update municipal civic issue status.",
            )

        valid_statuses = [s.value for s in CivicIssueStatus]
        if new_status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Invalid status: {new_status}")

        issue = db.query(CivicIssue).filter(CivicIssue.id == issue_id).first()
        if not issue:
            raise HTTPException(status_code=404, detail="Civic Issue not found.")

        if user_role in [UserRole.FIELD_WORKER, UserRole.CONTRACTOR]:
            if issue.assigned_worker_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Field workers can only update civic issues assigned to them.",
                )
            allowed_worker_transitions = {
                CivicIssueStatus.ASSIGNED.value: {CivicIssueStatus.IN_PROGRESS.value},
                CivicIssueStatus.IN_PROGRESS.value: {CivicIssueStatus.RESOLVED.value},
            }
            if new_status not in allowed_worker_transitions.get(issue.status, set()):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Workers cannot transition issue from {issue.status} to {new_status}.",
                )

        allowed_transitions = {
            CivicIssueStatus.PENDING.value: {
                CivicIssueStatus.ASSIGNED.value,
                CivicIssueStatus.IN_PROGRESS.value,
                CivicIssueStatus.RESOLVED.value,
                CivicIssueStatus.CLOSED.value,
            },
            CivicIssueStatus.ASSIGNED.value: {
                CivicIssueStatus.IN_PROGRESS.value,
                CivicIssueStatus.RESOLVED.value,
                CivicIssueStatus.CLOSED.value,
            },
            CivicIssueStatus.IN_PROGRESS.value: {
                CivicIssueStatus.RESOLVED.value,
                CivicIssueStatus.CLOSED.value,
            },
            CivicIssueStatus.RESOLVED.value: {
                CivicIssueStatus.IN_PROGRESS.value,
                CivicIssueStatus.CLOSED.value,
            },
            CivicIssueStatus.CLOSED.value: {CivicIssueStatus.PENDING.value},
        }
        if new_status == issue.status:
            return issue
        if new_status not in allowed_transitions.get(issue.status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot transition civic issue from {issue.status} to {new_status}.",
            )
        now = datetime.now(timezone.utc)
        prev_status = issue.status
        issue.status = new_status
        issue.updated_at = now

        if new_status == CivicIssueStatus.RESOLVED.value and not issue.resolved_at:
            issue.resolved_at = now
            # Synchronize linked active reports to RESOLVED
        elif new_status == CivicIssueStatus.CLOSED.value and not issue.closed_at:
            issue.closed_at = now
        elif new_status in [CivicIssueStatus.PENDING.value, CivicIssueStatus.IN_PROGRESS.value]:
            issue.resolved_at = None
            issue.closed_at = None

        linked_report_status = {
            CivicIssueStatus.PENDING.value: ReportStatus.SUBMITTED.value,
            CivicIssueStatus.ASSIGNED.value: ReportStatus.VERIFIED.value,
            CivicIssueStatus.IN_PROGRESS.value: ReportStatus.IN_PROGRESS.value,
            CivicIssueStatus.RESOLVED.value: ReportStatus.RESOLVED.value,
        }.get(new_status)
        if linked_report_status:
            cls._sync_linked_report_statuses(
                db,
                issue,
                linked_report_status,
                user.id,
                now,
                comment or f"Report status synchronized with civic issue transition to {new_status}.",
            )

        log = CivicIssueStatusLog(
            civic_issue_id=issue.id,
            changed_by_id=user.id,
            previous_status=prev_status,
            new_status=new_status,
            comment=comment or f"Status changed from {prev_status} to {new_status}.",
            created_at=now,
        )
        db.add(log)
        db.commit()
        db.refresh(issue)
        return issue

    @classmethod
    def assign_worker(
        cls,
        db: Session,
        issue_id: int,
        worker_id: Optional[int],
        authority: User,
        department_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> CivicIssue:
        """
        Assigns a department and optionally a Field Worker to a Civic Issue.
        """
        if authority.role not in [UserRole.ADMIN, UserRole.MUNICIPALITY]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only municipal authorities or administrators can assign workers.",
            )

        issue = db.query(CivicIssue).filter(CivicIssue.id == issue_id).first()
        if not issue:
            raise HTTPException(status_code=404, detail="Civic Issue not found.")

        department = department_id.strip() if department_id and department_id.strip() else None
        if worker_id is None and department is None:
            raise HTTPException(status_code=422, detail="Provide a department or a field worker.")
        worker = None
        if worker_id is not None:
            worker = db.query(User).filter(User.id == worker_id).first()
            if not worker:
                raise HTTPException(status_code=404, detail="Assigned worker user not found.")
            if worker.role != UserRole.FIELD_WORKER:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Only registered field workers can be assigned to civic issues.",
                )
        if issue.status not in [CivicIssueStatus.PENDING.value, CivicIssueStatus.ASSIGNED.value]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot assign a worker while the civic issue is {issue.status}.",
            )

        now = datetime.now(timezone.utc)
        prev_status = issue.status
        if worker is not None:
            issue.assigned_worker_id = worker.id
        if department is not None:
            issue.assigned_department_id = department
            for linked_report in issue.reports:
                if linked_report.moderation_status == ModerationStatus.ACTIVE.value:
                    linked_report.assigned_department_id = department

        # If issue was PENDING, automatically advance to ASSIGNED
        if issue.status == CivicIssueStatus.PENDING.value:
            issue.status = CivicIssueStatus.ASSIGNED.value
            cls._sync_linked_report_statuses(
                db,
                issue,
                ReportStatus.VERIFIED.value,
                authority.id,
                now,
                (
                    f"Assigned to {issue.assigned_department_id} by the municipality."
                    if issue.assigned_department_id
                    else "Report status synchronized with administrative assignment."
                ),
            )

        issue.updated_at = now

        assignments = []
        if department:
            assignments.append(f"department {department}")
        if worker:
            assignments.append(f"{worker.full_name} ({worker.email})")
        comment = f"Assigned to {' and '.join(assignments)}."
        if notes:
            comment += f" Notes: {notes}"

        log = CivicIssueStatusLog(
            civic_issue_id=issue.id,
            changed_by_id=authority.id,
            previous_status=prev_status,
            new_status=issue.status,
            comment=comment,
            created_at=now,
        )
        db.add(log)
        db.commit()
        db.refresh(issue)
        return issue

    @classmethod
    def update_category_and_severity(
        cls,
        db: Session,
        issue_id: int,
        authority: User,
        category: Optional[str] = None,
        severity: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> CivicIssue:
        """
        Allows Municipal Authority or Admin to correct category and severity.
        Preserves original AI prediction for full transparency and auditability.
        """
        if authority.role not in [UserRole.ADMIN, UserRole.MUNICIPALITY]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorities can modify category or severity.",
            )

        issue = db.query(CivicIssue).filter(CivicIssue.id == issue_id).first()
        if not issue:
            raise HTTPException(status_code=404, detail="Civic Issue not found.")

        now = datetime.now(timezone.utc)
        audit_changes = []

        if category and category.strip() and category.strip() != issue.category:
            audit_changes.append(f"Category changed from '{issue.category}' to '{category.strip()}'. Original AI: '{issue.ai_category}'")
            issue.category = category.strip()

        if severity and severity.strip() and severity.strip() != issue.severity:
            audit_changes.append(f"Severity changed from '{issue.severity}' to '{severity.strip()}'.")
            issue.severity = severity.strip()

        if audit_changes:
            issue.updated_at = now
            comment_text = " | ".join(audit_changes)
            if reason:
                comment_text += f" Reason: {reason}"
            log = CivicIssueStatusLog(
                civic_issue_id=issue.id,
                changed_by_id=authority.id,
                previous_status=issue.status,
                new_status=issue.status,
                comment=comment_text,
                created_at=now,
            )
            db.add(log)
            db.commit()
            db.refresh(issue)

        return issue

    @classmethod
    def resolve_with_evidence(
        cls,
        db: Session,
        issue_id: int,
        user: User,
        resolution_notes: str,
        resolution_evidence_url: Optional[str] = None,
        resolution_latitude: Optional[float] = None,
        resolution_longitude: Optional[float] = None,
        resolution_timestamp: Optional[datetime] = None,
    ) -> CivicIssue:
        """
        Marks an issue RESOLVED with proof notes and optional evidence media.
        """
        issue = db.query(CivicIssue).filter(CivicIssue.id == issue_id).first()
        if not issue:
            raise HTTPException(status_code=404, detail="Civic Issue not found.")

        if user.role not in [UserRole.ADMIN, UserRole.MUNICIPALITY, UserRole.FIELD_WORKER, UserRole.CONTRACTOR]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Citizens are not authorized to mark civic issues resolved.",
            )

        if user.role in [UserRole.FIELD_WORKER, UserRole.CONTRACTOR] and issue.assigned_worker_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workers can only resolve tasks assigned to them.",
            )

        if issue.status in [CivicIssueStatus.RESOLVED.value, CivicIssueStatus.CLOSED.value]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot resolve a civic issue while it is {issue.status}.",
            )

        now = datetime.now(timezone.utc)
        prev_status = issue.status
        issue.status = CivicIssueStatus.RESOLVED.value
        issue.resolution_notes = resolution_notes.strip()
        if resolution_evidence_url:
            issue.resolution_evidence_url = resolution_evidence_url.strip()
        
        issue.resolution_latitude = resolution_latitude
        issue.resolution_longitude = resolution_longitude
        issue.resolution_timestamp = resolution_timestamp

        if resolution_latitude is not None and resolution_longitude is not None:
            dist = LocationService.haversine_distance_meters(
                resolution_latitude, resolution_longitude, issue.latitude, issue.longitude
            )
            issue.resolution_location_status = (
                LocationValidationStatus.VALID.value if dist <= 150 else LocationValidationStatus.MISMATCH.value
            )
        else:
            issue.resolution_location_status = "NO_LOCATION"

        issue.resolved_at = now
        issue.updated_at = now

        cls._sync_linked_report_statuses(
            db,
            issue,
            ReportStatus.RESOLVED.value,
            user.id,
            now,
            f"Resolved by the municipality. Resolution notes: {issue.resolution_notes}",
        )

        log = CivicIssueStatusLog(
            civic_issue_id=issue.id,
            changed_by_id=user.id,
            previous_status=prev_status,
            new_status=CivicIssueStatus.RESOLVED.value,
            comment=f"Issue resolved. Evidence/Notes: {resolution_notes}",
            created_at=now,
        )
        try:
            db.add(log)
            db.commit()
            db.refresh(issue)
        except Exception:
            db.rollback()
            raise
        return issue

    @classmethod
    def request_reopen(
        cls,
        db: Session,
        issue_id: int,
        user: User,
    ) -> CivicIssue:
        """
        Citizen reports an issue is still not resolved. Changes status to REOPENED/PENDING.
        """
        issue = db.query(CivicIssue).filter(CivicIssue.id == issue_id).first()
        if not issue:
            raise HTTPException(status_code=404, detail="Civic Issue not found.")

        # Ensure the user has reported this issue or is an admin
        user_reported = any(r.reporter_id == user.id for r in issue.reports)
        if not user_reported and user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only reopen issues you have reported.",
            )

        if issue.status not in [CivicIssueStatus.RESOLVED.value, CivicIssueStatus.CLOSED.value]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only resolved or closed issues can be reopened.",
            )

        now = datetime.now(timezone.utc)
        prev_status = issue.status
        issue.status = CivicIssueStatus.PENDING.value
        issue.updated_at = now

        issue.resolved_at = None
        issue.closed_at = None
        cls._sync_linked_report_statuses(
            db,
            issue,
            ReportStatus.SUBMITTED.value,
            user.id,
            now,
            "Report resubmitted after citizen requested the issue be reopened.",
        )

        log = CivicIssueStatusLog(
            civic_issue_id=issue.id,
            changed_by_id=user.id,
            previous_status=prev_status,
            new_status=CivicIssueStatus.PENDING.value,
            comment="Citizen reported issue is still not resolved. Reopened.",
            created_at=now,
        )
        db.add(log)
        db.commit()
        db.refresh(issue)
        return issue

    @classmethod
    def moderate_report(
        cls,
        db: Session,
        report_id: int,
        action: str,
        admin: User,
        reason: Optional[str] = None,
    ) -> Report:
        """
        Soft moderation of reports by Admin.
        Rejection hides the report from public views and statistics without hard-deleting.
        Preserves full audit trail.
        """
        if admin.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators are authorized to moderate reports.",
            )

        report = db.query(Report).filter(Report.id == report_id).first()
        if not report:
            raise HTTPException(status_code=404, detail="Report not found.")

        now = datetime.now(timezone.utc)
        action_upper = action.strip().upper()

        if action_upper == "REJECT":
            report.moderation_status = ModerationStatus.REJECTED.value
            report.status = ReportStatus.REJECTED.value
            report.rejected_at = now
            report.rejected_by_id = admin.id
            report.rejection_reason = reason or "Flagged as invalid or spam report."
            report.updated_at = now

            # Decrement report count on associated civic issue
            if report.civic_issue_id:
                issue = db.query(CivicIssue).filter(CivicIssue.id == report.civic_issue_id).first()
                if issue:
                    issue.report_count = max(0, issue.report_count - 1)
                    issue.updated_at = now

            status_log = ReportStatusLog(
                report_id=report.id,
                changed_by_id=admin.id,
                previous_status=report.status,
                new_status=ReportStatus.REJECTED.value,
                comment=f"Moderation REJECT by admin {admin.email}. Reason: {report.rejection_reason}",
                created_at=now,
            )
            db.add(status_log)

        elif action_upper == "RESTORE":
            report.moderation_status = ModerationStatus.ACTIVE.value
            report.status = ReportStatus.SUBMITTED.value
            report.rejected_at = None
            report.rejected_by_id = None
            report.rejection_reason = None
            report.updated_at = now

            if report.civic_issue_id:
                issue = db.query(CivicIssue).filter(CivicIssue.id == report.civic_issue_id).first()
                if issue:
                    issue.report_count += 1
                    issue.updated_at = now

            status_log = ReportStatusLog(
                report_id=report.id,
                changed_by_id=admin.id,
                previous_status=ReportStatus.REJECTED.value,
                new_status=ReportStatus.SUBMITTED.value,
                comment=f"Moderation RESTORE by admin {admin.email}.",
                created_at=now,
            )
            db.add(status_log)
        else:
            raise HTTPException(status_code=400, detail=f"Unknown moderation action: {action}")

        db.commit()
        db.refresh(report)
        return report

    @staticmethod
    def public_issue_filter():
        """Public views exclude demonstration data unless local demo mode is on."""
        from sqlalchemy import true

        if settings.public_stats_include_demo_data:
            return true()
        return ~CivicIssue.is_synthetic

    @staticmethod
    def public_data_notice(base: str) -> str:
        if settings.public_stats_include_demo_data:
            return (
                "DEMONSTRATION MODE: these figures include fictional demonstration records "
                "created for a project presentation. They are not real civic activity. " + base
            )
        return "Public metrics exclude records marked as synthetic demonstrations. " + base

    @staticmethod
    def _recurring_issue_ids(db: Session, issue_ids: List[int]) -> set[int]:
        """Return new issues explicitly linked to a recently resolved issue.

        Recurrence is recorded when a new civic issue is opened after a nearby,
        same-category issue was resolved or closed. Multiple citizen reports
        linked to one active issue are duplicate/related reports, not recurrence.
        """
        if not issue_ids:
            return set()
        rows = (
            db.query(CivicIssueStatusLog.civic_issue_id, CivicIssueStatusLog.comment)
            .filter(
                CivicIssueStatusLog.civic_issue_id.in_(issue_ids),
                CivicIssueStatusLog.previous_status == "NONE",
            )
            .all()
        )
        return {
            issue_id
            for issue_id, comment in rows
            if "possible recurrence" in (comment or "").casefold()
        }

    @classmethod
    def _extended_issue_metrics(cls, db: Session, issues: List[CivicIssue]) -> Dict[str, Any]:
        """Response time, department performance, ageing, recurrence and hotspots."""
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        open_statuses = {
            CivicIssueStatus.PENDING.value,
            CivicIssueStatus.ASSIGNED.value,
            CivicIssueStatus.IN_PROGRESS.value,
        }
        done_statuses = {CivicIssueStatus.RESOLVED.value, CivicIssueStatus.CLOSED.value}

        def naive(value):
            if value is None:
                return None
            return value.replace(tzinfo=None) if value.tzinfo else value

        issue_ids = [issue.id for issue in issues]
        first_action: Dict[int, datetime] = {}
        recurrence_ids = cls._recurring_issue_ids(db, issue_ids)
        if issue_ids:
            logs = (
                db.query(CivicIssueStatusLog)
                .filter(CivicIssueStatusLog.civic_issue_id.in_(issue_ids))
                .order_by(CivicIssueStatusLog.created_at.asc())
                .all()
            )
            for log in logs:
                if (
                    log.previous_status == CivicIssueStatus.PENDING.value
                    and log.new_status != CivicIssueStatus.PENDING.value
                    and log.civic_issue_id not in first_action
                ):
                    first_action[log.civic_issue_id] = naive(log.created_at)

        response_hours = []
        for issue in issues:
            acted = first_action.get(issue.id)
            created = naive(issue.created_at)
            if acted and created and acted >= created:
                response_hours.append((acted - created).total_seconds() / 3600.0)

        ageing = {"0-7 days": 0, "8-30 days": 0, "31+ days": 0}
        for issue in issues:
            if issue.status in open_statuses and issue.created_at:
                age_days = (now - naive(issue.created_at)).days
                key = "0-7 days" if age_days <= 7 else "8-30 days" if age_days <= 30 else "31+ days"
                ageing[key] += 1

        departments: Dict[str, Dict[str, Any]] = {}
        for issue in issues:
            name = (issue.assigned_department_id or "").strip() or "Unassigned"
            entry = departments.setdefault(name, {"department": name, "total": 0, "open": 0, "resolved": 0, "_hours": []})
            entry["total"] += 1
            if issue.status in done_statuses:
                entry["resolved"] += 1
                resolved_at, created = naive(issue.resolved_at or issue.closed_at), naive(issue.created_at)
                if resolved_at and created and resolved_at >= created:
                    entry["_hours"].append((resolved_at - created).total_seconds() / 3600.0)
            elif issue.status in open_statuses:
                entry["open"] += 1
        department_performance = []
        for entry in sorted(departments.values(), key=lambda item: -item["total"]):
            hours = entry.pop("_hours")
            entry["resolution_rate"] = round(entry["resolved"] / entry["total"] * 100.0, 1) if entry["total"] else 0.0
            entry["average_resolution_hours"] = round(sum(hours) / len(hours), 1) if hours else None
            department_performance.append(entry)

        hotspots: Dict[str, Dict[str, Any]] = {}
        for issue in issues:
            if issue.status not in open_statuses:
                continue
            name = (issue.locality or "").strip() or "Unknown locality"
            spot = hotspots.setdefault(name, {"locality": name, "open_issues": 0, "reports": 0, "high_critical": 0})
            spot["open_issues"] += 1
            spot["reports"] += issue.report_count or 0
            if issue.severity in (ReportSeverity.HIGH.value, ReportSeverity.CRITICAL.value):
                spot["high_critical"] += 1
        hotspot_list = sorted(hotspots.values(), key=lambda item: (-item["open_issues"], -item["high_critical"]))

        return {
            "average_response_hours": round(sum(response_hours) / len(response_hours), 1) if response_hours else None,
            "response_time_sample_size": len(response_hours),
            "pending_ageing": ageing,
            "department_performance": department_performance,
            "recurring_issues_count": len(recurrence_ids),
            "duplicate_reports_linked": sum(max(0, (issue.report_count or 0) - 1) for issue in issues),
            "hotspots": hotspot_list[:8],
        }

    @classmethod
    def get_transparency_statistics(
        cls,
        db: Session,
        ward: Optional[str] = None,
        locality: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Public-safe civic transparency statistics.
        Excludes rejected/hidden reports and maintains distinction between
        citizen submissions (reports) and unique civic issues.
        """
        # Active reports only
        rep_query = db.query(Report).filter(
            Report.moderation_status == ModerationStatus.ACTIVE.value,
        )
        if not settings.public_stats_include_demo_data:
            rep_query = rep_query.filter(
                ~Report.civic_issue.has(CivicIssue.is_synthetic),
                Report.is_demo_data.is_(False),
            )
        issue_query = db.query(CivicIssue).filter(
            CivicIssue.report_count > 0,
            cls.public_issue_filter(),
        )

        if ward and ward.strip():
            rep_query = rep_query.filter(Report.ward == ward.strip())
            issue_query = issue_query.filter(CivicIssue.ward == ward.strip())
        if locality and locality.strip():
            rep_query = rep_query.filter(Report.locality == locality.strip())
            issue_query = issue_query.filter(CivicIssue.locality == locality.strip())

        total_reports = rep_query.count()
        total_issues = issue_query.count()

        pending_issues = issue_query.filter(CivicIssue.status == CivicIssueStatus.PENDING.value).count()
        assigned_issues = issue_query.filter(CivicIssue.status == CivicIssueStatus.ASSIGNED.value).count()
        in_progress_issues = issue_query.filter(CivicIssue.status == CivicIssueStatus.IN_PROGRESS.value).count()
        resolved_issues = issue_query.filter(CivicIssue.status == CivicIssueStatus.RESOLVED.value).count()
        closed_issues = issue_query.filter(CivicIssue.status == CivicIssueStatus.CLOSED.value).count()

        high_critical = issue_query.filter(
            CivicIssue.severity.in_([ReportSeverity.HIGH.value, ReportSeverity.CRITICAL.value])
        ).count()

        # Average resolution time in hours
        resolved_with_times = issue_query.filter(
            CivicIssue.resolved_at.isnot(None),
            CivicIssue.created_at.isnot(None),
        ).all()
        resolution_durations = [
            (issue.resolved_at - issue.created_at).total_seconds()
            for issue in resolved_with_times
            if issue.resolved_at and issue.created_at and issue.resolved_at >= issue.created_at
        ]
        avg_res_time_hours: Optional[float] = None
        if resolution_durations:
            avg_res_time_hours = round(
                sum(resolution_durations) / (len(resolution_durations) * 3600.0), 1
            )

        # Category distribution of issues
        category_rows = (
            issue_query.with_entities(CivicIssue.category, func.count(CivicIssue.id))
            .group_by(CivicIssue.category)
            .all()
        )
        category_breakdown = {cat: count for cat, count in category_rows}

        severity_rows = (
            issue_query.with_entities(CivicIssue.severity, func.count(CivicIssue.id))
            .group_by(CivicIssue.severity)
            .all()
        )
        severity_breakdown = {severity: count for severity, count in severity_rows}

        # Ward distribution
        ward_rows = (
            issue_query.filter(CivicIssue.ward.isnot(None))
            .with_entities(CivicIssue.ward, func.count(CivicIssue.id))
            .group_by(CivicIssue.ward)
            .all()
        )
        ward_breakdown = {w: count for w, count in ward_rows}

        locality_rows = (
            issue_query.filter(CivicIssue.locality.isnot(None), CivicIssue.locality != "")
            .with_entities(CivicIssue.locality, func.count(CivicIssue.id))
            .group_by(CivicIssue.locality)
            .all()
        )
        locality_breakdown = {locality: count for locality, count in locality_rows}

        # Multi-report duplicate count
        multi_report_issues = issue_query.filter(CivicIssue.report_count > 1).count()

        return {
            "total_valid_reports": total_reports,
            "total_unique_civic_issues": total_issues,
            "pending_issues": pending_issues,
            "assigned_issues": assigned_issues,
            "in_progress_issues": in_progress_issues,
            "resolved_issues": resolved_issues,
            "closed_issues": closed_issues,
            "open_issues": pending_issues + assigned_issues + in_progress_issues,
            "resolution_rate": round(((resolved_issues + closed_issues) / total_issues) * 100.0, 1)
            if total_issues
            else 0.0,
            "high_critical_issues": high_critical,
            "average_resolution_hours": avg_res_time_hours,
            "category_distribution": category_breakdown,
            "severity_distribution": severity_breakdown,
            "locality_distribution": locality_breakdown,
            "ward_distribution": ward_breakdown,
            "multi_report_issues_count": multi_report_issues,
            **cls._extended_issue_metrics(db, issue_query.all()),
            "includes_demo_data": bool(settings.public_stats_include_demo_data),
            "data_notice": cls.public_data_notice(
                "The Civic Health Index is a project-defined indicator, not an official municipal rating."
            ),
        }

    @classmethod
    def calculate_civic_health_score(
        cls,
        db: Session,
        ward: Optional[str] = None,
        locality: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Explainable Civic Health Score (0 - 100).
        Formula:
          Civic Health Score =
              (Resolution Score * 0.30)
            + (Response/Handling * 0.20)
            + (Severity Health * 0.25)
            + (Pending Age Health * 0.15)
            + (Recurrence Health * 0.10)
        Component normalization: unresolved critical issues cost 25/total points,
        unresolved high issues cost 10/total points, stale pending issues are
        measured as a share of all active issues, and recorded recurrence is
        measured as a share of issues. Fewer than five active issues returns
        INSUFFICIENT_DATA instead of a numeric score.
        """
        issue_query = db.query(CivicIssue).filter(
            CivicIssue.report_count > 0,
            cls.public_issue_filter(),
        )
        if ward and ward.strip():
            issue_query = issue_query.filter(CivicIssue.ward == ward.strip())
        if locality and locality.strip():
            issue_query = issue_query.filter(CivicIssue.locality == locality.strip())

        total_issues = issue_query.count()
        if total_issues < 5:
            return {
                "overall_score": None,
                "rating": "INSUFFICIENT_DATA",
                "ward": ward,
                "locality": locality,
                "total_issues_analyzed": total_issues,
                "components": {},
                "data_notice": cls.public_data_notice(
                    f"Insufficient data for a Civic Health Index: {total_issues} issues in this scope; "
                    "at least 5 are required, so no score is shown."
                ),
            }

        resolved_count = issue_query.filter(
            CivicIssue.status.in_([CivicIssueStatus.RESOLVED.value, CivicIssueStatus.CLOSED.value])
        ).count()

        handled_count = issue_query.filter(
            CivicIssue.status.in_([
                CivicIssueStatus.ASSIGNED.value,
                CivicIssueStatus.IN_PROGRESS.value,
                CivicIssueStatus.RESOLVED.value,
                CivicIssueStatus.CLOSED.value,
            ])
        ).count()

        unresolved_critical = issue_query.filter(
            CivicIssue.status.in_([CivicIssueStatus.PENDING.value, CivicIssueStatus.ASSIGNED.value, CivicIssueStatus.IN_PROGRESS.value]),
            CivicIssue.severity == ReportSeverity.CRITICAL.value,
        ).count()

        unresolved_high = issue_query.filter(
            CivicIssue.status.in_([CivicIssueStatus.PENDING.value, CivicIssueStatus.ASSIGNED.value, CivicIssueStatus.IN_PROGRESS.value]),
            CivicIssue.severity == ReportSeverity.HIGH.value,
        ).count()

        # 1. Resolution Score (0 - 100): 30%
        resolution_score = round((resolved_count / total_issues) * 100.0, 1)

        # 2. Response / Handling Score (0 - 100): 20%
        response_score = round((handled_count / total_issues) * 100.0, 1)

        # 3. Severity Health (0 - 100): 25% (Penalizes unresolved high/critical issues)
        severity_penalty = (
            ((unresolved_critical * 25.0) + (unresolved_high * 10.0)) / total_issues
        )
        severity_health = round(max(0.0, min(100.0, 100.0 - severity_penalty)), 1)

        # 4. Pending Age Health (0 - 100): 15% (Penalizes pending issues older than 7 days)
        cutoff_7d = datetime.now(timezone.utc) - timedelta(days=7)
        stale_pending = issue_query.filter(
            CivicIssue.status == CivicIssueStatus.PENDING.value,
            CivicIssue.created_at < cutoff_7d,
        ).count()
        pending_age_penalty = (stale_pending / total_issues) * 100.0
        pending_age_health = round(max(0.0, min(100.0, 100.0 - pending_age_penalty)), 1)

        # 5. Recurrence Health (0 - 100): 10%
        # A new issue linked to a recently resolved/closed issue counts as
        # recurrence. Multiple reports attached to one active issue remain a
        # separate duplicate-report metric and do not reduce this component.
        scoped_issue_ids = [row[0] for row in issue_query.with_entities(CivicIssue.id).all()]
        recurring_issue_ids = cls._recurring_issue_ids(db, scoped_issue_ids)
        recurring_issue_count = len(recurring_issue_ids)
        recurrence_ratio = recurring_issue_count / total_issues
        recurrence_health = round(max(50.0, min(100.0, 100.0 - (recurrence_ratio * 30.0))), 1)

        # Weighted calculation
        overall_score = round(
            (resolution_score * 0.30)
            + (response_score * 0.20)
            + (severity_health * 0.25)
            + (pending_age_health * 0.15)
            + (recurrence_health * 0.10),
            1,
        )

        if overall_score >= 80.0:
            rating = "EXCELLENT"
        elif overall_score >= 65.0:
            rating = "GOOD"
        elif overall_score >= 50.0:
            rating = "AVERAGE"
        else:
            rating = "NEEDS_ATTENTION"

        return {
            "overall_score": overall_score,
            "rating": rating,
            "ward": ward,
            "locality": locality,
            "total_issues_analyzed": total_issues,
            "components": {
                "resolution_score": {
                    "score": resolution_score,
                    "weight": 0.30,
                    "description": f"{resolved_count}/{total_issues} issues resolved or closed.",
                },
                "response_score": {
                    "score": response_score,
                    "weight": 0.20,
                    "description": f"{handled_count}/{total_issues} issues acted on (assigned, in progress, resolved or closed).",
                },
                "severity_health": {
                    "score": severity_health,
                    "weight": 0.25,
                    "description": f"{unresolved_critical} critical and {unresolved_high} high priority unresolved issues.",
                },
                "pending_age_health": {
                    "score": pending_age_health,
                    "weight": 0.15,
                    "description": f"{stale_pending} pending issues older than 7 days.",
                },
                "recurrence_health": {
                    "score": recurrence_health,
                    "weight": 0.10,
                    "description": f"{recurring_issue_count}/{total_issues} issues have a recorded recurrence after a recent resolution or closure.",
                    "recurring_issues_count": recurring_issue_count,
                },
            },
            "data_notice": cls.public_data_notice(
                "The Civic Health Index is a project-defined indicator, not an official or independently validated municipal rating."
            ),
        }
