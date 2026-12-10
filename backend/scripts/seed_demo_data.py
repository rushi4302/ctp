"""Seed (or audit) the fictional demonstration dataset in civic_db_test (v3).

Usage (from ``backend/``)::

    python scripts/seed_demo_data.py            # read-only audit, changes nothing
    python scripts/seed_demo_data.py --apply    # replace demo records only
    python scripts/seed_demo_data.py --apply --run-ai   # also store real model output

Safety rules
------------
* Connects only to ``civic_db_test`` (refuses anything else).
* Deletes and re-creates ONLY rows flagged ``is_demo_data`` or carrying the
  legacy ``[SYNTHETIC DEMO`` title marker, plus the upload files those rows
  referenced. Real reports, issues, users and files are never touched.
* Idempotent: running ``--apply`` again replaces the demo rows instead of
  duplicating them. Demo accounts are reused (their password is reset).

Every person, complaint, remark and timeline here is fictional. Photographs
come from openly licensed datasets (see ``demo_assets/PROVENANCE.md``) or are
generated illustrations; none shows the incident it is attached to.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.constants import CivicIssueStatus, ReportStatus  # noqa: E402
from app.core.roles import UserRole  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    CivicIssue,
    CivicIssueStatusLog,
    Comment,
    Report,
    ReportMedia,
    ReportStatusLog,
    Upvote,
    User,
)
from app.services.civic_issue_service import CivicIssueService  # noqa: E402
from scripts.legacy_demo_illustrations import render_demo_image  # noqa: E402

ASSET_DIR = Path(__file__).resolve().parents[1] / "demo_assets" / "photos"
FILE_PREFIX = "demo-"
DEMO_DOMAIN = settings.demo_account_email_domain
DEFAULT_PASSWORD = "CivicDemo@2026"  # development-only; override with DEMO_ACCOUNT_PASSWORD

# Approximate public locality centres in Pune (OpenStreetMap). Points are offset
# a few metres from these so markers do not overlap; they are not addresses.
LOCALITIES = {
    "Wagholi": (18.5808, 73.9787),
    "Kharadi": (18.5519, 73.9446),
    "Viman Nagar": (18.5679, 73.9143),
    "Lohegaon": (18.5990, 73.9230),
    "Dhanori": (18.5925, 73.8960),
    "Kothrud": (18.5074, 73.8077),
}

DEPARTMENTS = {
    "Pothole/Road Damage": "Road Maintenance",
    "Garbage": "Solid Waste Management",
    "Flooding / Waterlogging": "Storm Water Drainage",
    "Drainage Problem": "Storm Water Drainage",
    "Streetlight Issue": "Electrical (Street Lighting)",
    "Water Leakage": "Water Supply",
    "Traffic Issue": "Traffic Engineering",
    "Other": "Public Works",
}

PHOTO_POOL = {
    "Pothole/Road Damage": "pothole",
    "Garbage": "garbage",
    "Flooding / Waterlogging": "waterlogging",
    "Drainage Problem": "drainage",
    "Streetlight Issue": "streetlight",
    "Water Leakage": "leakage",
}

CITIZENS = [
    ("citizen", "Aarav Joshi (Demo Citizen)"),
    ("citizen2", "Meera Kulkarni (Demo Citizen)"),
    ("citizen3", "Rohan Patil (Demo Citizen)"),
    ("citizen4", "Sneha Deshpande (Demo Citizen)"),
    ("citizen5", "Kabir Shaikh (Demo Citizen)"),
    ("citizen6", "Ananya Pawar (Demo Citizen)"),
    ("citizen7", "Vikram Jadhav (Demo Citizen)"),
    ("citizen8", "Fatima Inamdar (Demo Citizen)"),
]
STAFF = [
    ("officer", "Demo Municipal Officer", UserRole.MUNICIPALITY),
    ("admin", "Demo Administrator", UserRole.ADMIN),
]


@dataclass
class R:
    """One citizen report. ``dn``/``de`` are metres north/east of the issue anchor."""

    citizen: int
    title: str
    description: str
    hours_after: float = 0.0
    dn: float = 0.0
    de: float = 0.0
    severity: Optional[str] = None
    same_photo_as_first: bool = False


@dataclass
class I:
    """One expected unique civic issue (a group of reports about one problem)."""

    key: str
    locality: str
    landmark: str
    north: float  # metres from locality centre
    east: float
    category: str
    severity: str
    status: str
    days_ago: float
    reports: list
    remarks: dict = field(default_factory=dict)
    note: str = ""


def _issues() -> list[I]:
    P, G, W, D, S, L, T, O = (
        "Pothole/Road Damage", "Garbage", "Flooding / Waterlogging", "Drainage Problem",
        "Streetlight Issue", "Water Leakage", "Traffic Issue", "Other",
    )
    return [
        # ---------------- Wagholi (8 issues) ----------------
        I("W1", "Wagholi", "Kesnand Road junction", 120, -60, P, "HIGH", "IN_PROGRESS", 18, [
            R(0, "Deep pothole at Kesnand Road junction",
              "Deep pothole at the Kesnand Road junction near the bus stop. Two-wheelers are swerving into traffic to avoid it."),
            R(2, "Big pothole near Kesnand Road bus stop",
              "There is a big pothole near the Kesnand Road bus stop, water collects in it and bikes are slipping.", 20, 8, 5, "CRITICAL"),
            R(4, "Kesnand Road pothole getting worse",
              "The pothole at Kesnand Road junction is getting deeper after rain; an auto rickshaw got stuck yesterday.", 52, -6, 9),
            R(6, "Road pe bada gaddha, Kesnand Road",
              "Kesnand Road bus stop ke paas bada pothole hai, raat ko dikhta nahi. Please repair jaldi.", 75, 4, -7),
        ], {"assign": "Inspection scheduled; patching crew allocated for Kesnand Road.",
            "progress": "Cold-mix patching started; barricade placed for safety."}),
        I("W2", "Wagholi", "Kesnand Road junction (opposite side)", 150, -40, G, "MEDIUM", "PENDING", 3, [
            R(1, "Garbage dumped beside Kesnand Road footpath",
              "Household garbage bags have been dumped on the footpath opposite the junction. Stray dogs are spreading the waste."),
        ], note="Control: 35-40 m from pothole W1 but a different category, so it must stay separate."),
        I("W3", "Wagholi", "Bakori Road", -300, 400, W, "HIGH", "RESOLVED", 41, [
            R(3, "Waterlogging on Bakori Road after rain",
              "Knee-deep waterlogging on Bakori Road after every heavy rain; school vans cannot pass."),
            R(5, "Bakori Road flooded again",
              "Bakori Road is flooded and waterlogging stays for hours, the road is not visible.", 30, 10, -12),
        ], {"assign": "Referred to storm water drainage team.",
            "progress": "Silt removed from the roadside chamber; temporary pump deployed.",
            "resolve": "Chamber desilted and a new inlet grating installed; no ponding after the last rain."}),
        I("W4", "Wagholi", "Wagholi market lane", 40, 250, L, "MEDIUM", "ASSIGNED", 9, [
            R(7, "Water pipeline leaking in market lane",
              "Drinking water pipeline is leaking near the market lane; clean water is flowing on the road all day."),
        ], {"assign": "Water supply valve team informed."}),
        I("W5", "Wagholi", "Ubale Nagar", 500, -350, S, "MEDIUM", "CLOSED", 55, [
            R(2, "Streetlight not working in Ubale Nagar lane",
              "Streetlight in the Ubale Nagar internal lane has not worked for two weeks; the lane is completely dark."),
        ], {"assign": "Complaint forwarded to street lighting maintenance.",
            "progress": "Faulty choke identified.",
            "resolve": "Lamp fitting replaced with LED unit.",
            "close": "Citizen confirmed the lane is lit. Closed after 7-day verification."}),
        I("W6", "Wagholi", "Nagar Road service lane", -150, -500, P, "MEDIUM", "RESOLVED", 33, [
            R(5, "Damaged road surface on Nagar Road service lane",
              "The service lane surface has broken up with loose gravel and small potholes over a 20 metre stretch."),
        ], {"assign": "Added to resurfacing list.",
            "progress": "Surface patching in progress.",
            "resolve": "Patch work completed and compacted."}),
        I("W7", "Wagholi", "Awhalwadi Road", 650, 150, D, "HIGH", "PENDING", 12, [
            R(1, "Open drain overflowing on Awhalwadi Road",
              "Roadside drain is blocked with plastic and overflowing onto Awhalwadi Road; strong smell near houses."),
        ]),
        I("W8", "Wagholi", "Wagholi bus depot road", -420, 90, G, "LOW", "IN_PROGRESS", 7, [
            R(3, "Uncollected waste near bus depot road",
              "Waste collection point near the bus depot road was not cleared this week; plastic is blowing onto the road."),
        ], {"assign": "Ward sanitation supervisor informed.", "progress": "Additional pickup scheduled."}),
        # ---------------- Kharadi (7 issues) ----------------
        I("K1", "Kharadi", "Thite Nagar main road", 80, 60, G, "HIGH", "ASSIGNED", 6, [
            R(4, "Garbage heap at Thite Nagar corner",
              "Large garbage heap at the Thite Nagar corner, not collected for five days. Bad smell and flies."),
            R(6, "Waste pile not lifted, Thite Nagar",
              "Mixed waste pile at the Thite Nagar corner is growing; garbage has not been collected since last week.", 18, 6, -4),
            R(0, "Garbage heap still at Thite Nagar corner",
              "Forwarding the same photo: the garbage heap at Thite Nagar corner is still there.", 40, -3, 3, None, True),
        ], {"assign": "Assigned to solid waste team for clearance and fine on dumping."}),
        I("K2", "Kharadi", "Kharadi Bypass Road", -200, 300, P, "CRITICAL", "PENDING", 2, [
            R(7, "Kharadi bypass par bada gaddha",
              "Kharadi bypass road par bada pothole hai, car ka tyre phat gaya. Bahut khatarnak hai."),
            R(3, "Dangerous pothole on Kharadi Bypass",
              "Dangerous pothole on the Kharadi Bypass road; a car tyre burst here this morning.", 9, 7, 6),
        ]),
        I("K3", "Kharadi", "EON IT Park road", 300, -150, S, "MEDIUM", "IN_PROGRESS", 15, [
            R(1, "Streetlights off on EON IT Park road",
              "Three streetlights are off on the EON IT Park road stretch; women employees walking late feel unsafe."),
        ], {"assign": "Electrical maintenance scheduled.", "progress": "Cable fault being traced."}),
        I("K4", "Kharadi", "EON IT Park road (north end)", 420, -150, S, "LOW", "PENDING", 4, [
            R(2, "Flickering streetlight at north end of EON road",
              "One streetlight is flickering continuously at the north end of the road."),
        ], note="Control: same category as K3 but ~120 m away, so it must stay separate."),
        I("K5", "Kharadi", "Chandan Nagar road", -380, -260, D, "MEDIUM", "RESOLVED", 28, [
            R(5, "Blocked storm drain near Chandan Nagar road",
              "Storm water drain grating is choked with silt and plastic; road floods after light rain."),
        ], {"assign": "Drainage gang assigned.", "progress": "Grating lifted for cleaning.",
            "resolve": "Drain line cleaned with jetting machine."}),
        I("K6", "Kharadi", "Kharadi gaothan", 150, 520, T, "MEDIUM", "ASSIGNED", 10, [
            R(6, "Signal not working at Kharadi gaothan chowk",
              "Traffic signal at the gaothan chowk is blinking amber all day causing jams at peak hours."),
        ], {"assign": "Traffic engineering cell informed."}),
        I("K7", "Kharadi", "Riverside walkway", -550, 100, O, "LOW", "CLOSED", 47, [
            R(0, "Broken bench on riverside walkway",
              "A public bench on the riverside walkway is broken with sharp edges exposed."),
        ], {"assign": "Garden department informed.", "progress": "Replacement bench ordered.",
            "resolve": "Bench replaced.", "close": "Verified on site. Closed."}),
        # ---------------- Viman Nagar (7 issues) ----------------
        I("V1", "Viman Nagar", "Datta Mandir Chowk", 60, 40, W, "HIGH", "RESOLVED", 25, [
            R(2, "Waterlogging at Datta Mandir Chowk",
              "Severe waterlogging at Datta Mandir Chowk after rain; vehicles stall in the water."),
            R(7, "Datta Mandir Chowk flooded",
              "Datta Mandir Chowk gets flooded, water logging for 3-4 hours, pedestrians cannot cross.", 6, -9, 7),
            R(4, "Rain water standing at Datta Mandir signal",
              "Rain water standing near Datta Mandir signal for hours, waterlogging blocks the left turn.", 30, 5, -10),
        ], {"assign": "Storm water team to inspect inlets.", "progress": "Additional inlet chamber under construction.",
            "resolve": "New inlet chamber connected to the trunk drain; tested during last rain."}),
        I("V2", "Viman Nagar", "Symbiosis College road", -250, 200, P, "MEDIUM", "IN_PROGRESS", 14, [
            R(1, "Deep pothole near bus stop",
              "Deep pothole near the bus stop; two-wheelers are swerving into traffic to avoid it."),
        ], {"assign": "Added to patching plan.", "progress": "Patching crew on site."},
           note="Control: wording close to W1 but about 6 km away, so it must stay separate."),
        I("V3", "Viman Nagar", "Clover Park lane", 300, -200, G, "LOW", "RESOLVED", 36, [
            R(3, "Litter along Clover Park lane",
              "Plastic bottles and packets littered along the Clover Park lane edge."),
        ], {"assign": "Sweeping staff informed.", "progress": "Cleaning drive planned.",
            "resolve": "Lane swept and litter removed."}),
        I("V4", "Viman Nagar", "Phoenix Marketcity rear road", -100, 520, L, "HIGH", "IN_PROGRESS", 8, [
            R(5, "Main water line leaking on rear road",
              "Main water line is leaking under the road near the mall rear gate; road surface is sinking."),
            R(0, "Water leak on mall rear road",
              "Water leakage from main pipeline on the rear road near the mall, road surface sinking.", 26, 6, 4),
        ], {"assign": "Water supply emergency team assigned.", "progress": "Excavation started to locate the joint."}),
        I("V5", "Viman Nagar", "Sakore Nagar", 520, 120, S, "MEDIUM", "ASSIGNED", 5, [
            R(6, "Streetlight pole damaged in Sakore Nagar",
              "A streetlight pole is leaning after a vehicle hit it; the lamp is not working."),
        ], {"assign": "Pole replacement requested."}),
        I("V6", "Viman Nagar", "Airport Road footpath", -480, -300, O, "MEDIUM", "PENDING", 1, [
            R(7, "Broken footpath slabs on Airport Road",
              "Several footpath slabs are broken and tilted; elderly pedestrians are walking on the road."),
        ]),
        I("V7", "Viman Nagar", "Viman Nagar internal road", 120, -480, D, "LOW", "CLOSED", 58, [
            R(4, "Drain cover missing on internal road",
              "A drain chamber cover is missing on the internal road, creating an open pit."),
        ], {"assign": "Drainage department informed.", "progress": "New cover ordered.",
            "resolve": "Cover replaced.", "close": "Verified. Closed."}),
        # ---------------- Lohegaon (6 issues) ----------------
        I("L1", "Lohegaon", "Porwal Road", 100, 100, P, "HIGH", "RESOLVED", 45, [
            R(0, "Pothole on Porwal Road near temple",
              "A pothole on Porwal Road near the temple is causing two-wheeler accidents."),
        ], {"assign": "Patch crew assigned.", "progress": "Work started.",
            "resolve": "Pothole filled with hot mix and rolled."}),
        I("L2", "Lohegaon", "Porwal Road", 104, 98, P, "HIGH", "PENDING", 6, [
            R(3, "Porwal Road pothole has reopened",
              "The pothole on Porwal Road near the temple has opened up again after the rains."),
        ], note="Recurrence: same spot as L1 after L1 was resolved, so it must be a new issue with a recurrence note."),
        I("L3", "Lohegaon", "Sant Nagar", -250, 300, S, "MEDIUM", "CLOSED", 50, [
            R(4, "Dark stretch in Sant Nagar",
              "Two consecutive streetlights in Sant Nagar are not working; the stretch is dark."),
            R(1, "Sant Nagar streetlights not working",
              "Streetlights not working in Sant Nagar for a week, dark stretch near the park.", 22, 5, 5),
        ], {"assign": "Electrical team assigned.", "progress": "Lamps being replaced.",
            "resolve": "Both lamps replaced.", "close": "Closed after verification."}),
        I("L4", "Lohegaon", "Lohegaon-Wagholi road", 400, -250, G, "MEDIUM", "IN_PROGRESS", 11, [
            R(2, "Construction debris dumped on roadside",
              "Construction debris and garbage dumped on the roadside, blocking half of the lane."),
        ], {"assign": "Solid waste team assigned.", "progress": "Debris lifting started."}),
        I("L5", "Lohegaon", "Kalwad Road", -400, -350, W, "MEDIUM", "ASSIGNED", 13, [
            R(5, "Water logging on Kalwad Road",
              "Rain water accumulates on Kalwad Road because there is no outlet; mosquitoes breeding."),
        ], {"assign": "Storm water drainage team to survey outlet."}),
        I("L6", "Lohegaon", "Airport Road junction", 150, 520, T, "HIGH", "RESOLVED", 30, [
            R(6, "Faded zebra crossing at junction",
              "Zebra crossing and stop line at the junction have faded completely; vehicles do not stop."),
        ], {"assign": "Road marking work order issued.", "progress": "Marking scheduled.",
            "resolve": "Thermoplastic markings repainted."}),
        # ---------------- Dhanori (6 issues) ----------------
        I("D1", "Dhanori", "Munjaba Vasti road", 80, -80, D, "CRITICAL", "PENDING", 4, [
            R(7, "Sewage overflowing on Munjaba Vasti road",
              "Sewage drain is overflowing onto Munjaba Vasti road, dirty water entering houses."),
            R(5, "Drain overflow Munjaba Vasti",
              "Drain overflow on Munjaba Vasti road, sewage water on the road since morning.", 5, -6, 8),
        ]),
        I("D2", "Dhanori", "Dhanori-Lohegaon road", -150, 200, P, "MEDIUM", "ASSIGNED", 9, [
            R(2, "Uneven road with potholes",
              "Series of small potholes along the Dhanori-Lohegaon road near the school gate."),
        ], {"assign": "Road maintenance to inspect."}),
        I("D3", "Dhanori", "Dhanori Jakat Naka", 300, 250, G, "MEDIUM", "RESOLVED", 22, [
            R(0, "Overflowing community bin at Jakat Naka",
              "The community bin at Jakat Naka is overflowing and waste is spread on the road."),
        ], {"assign": "Collection vehicle diverted.", "progress": "Bin being cleared.",
            "resolve": "Bin emptied and area cleaned; pickup frequency increased."}),
        I("D4", "Dhanori", "Tingre Nagar edge", -350, -200, L, "LOW", "PENDING", 0.5, [
            R(3, "Small leak at public tap",
              "Public tap connection is leaking continuously and the area around it is muddy."),
        ]),
        I("D5", "Dhanori", "Kalas Road", 450, -300, S, "MEDIUM", "IN_PROGRESS", 16, [
            R(6, "Streetlight timer fault on Kalas Road",
              "Streetlights on Kalas Road switch on late at night and switch off early evening."),
        ], {"assign": "Timer panel inspection.", "progress": "Panel being reprogrammed."}),
        I("D6", "Dhanori", "Dhanori main road", 0, 450, W, "HIGH", "IN_PROGRESS", 19, [
            R(1, "Waterlogging under Dhanori main road",
              "Water logging at the low point of Dhanori main road; buses splash pedestrians."),
        ], {"assign": "Storm water team assigned.", "progress": "Cross drain being laid."}),
        # ---------------- Kothrud (3 issues; below the CHI minimum on purpose) ----------------
        I("KO1", "Kothrud", "Paud Road", 0, 0, P, "MEDIUM", "PENDING", 3, [
            R(4, "Pothole on Paud Road service lane",
              "Pothole on the Paud Road service lane near the bus stop."),
        ]),
        I("KO2", "Kothrud", "Karve Road", 200, 300, G, "LOW", "ASSIGNED", 8, [
            R(7, "Garbage near Karve Road bus stop",
              "Garbage bags left near the Karve Road bus stop."),
        ], {"assign": "Sanitation team informed."}),
        I("KO3", "Kothrud", "Mayur Colony", -250, -150, S, "LOW", "RESOLVED", 20, [
            R(3, "Streetlight out in Mayur Colony",
              "Streetlight outside the colony gate has stopped working."),
        ], {"assign": "Electrical team assigned.", "progress": "Lamp replaced.",
            "resolve": "Lamp replaced and tested."}),
    ]


ISSUES = _issues()
LIFECYCLE = ["PENDING", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "CLOSED"]
REPORT_STATUS = {
    "PENDING": ReportStatus.SUBMITTED.value,
    "ASSIGNED": ReportStatus.VERIFIED.value,
    "IN_PROGRESS": ReportStatus.IN_PROGRESS.value,
    "RESOLVED": ReportStatus.RESOLVED.value,
    "CLOSED": ReportStatus.RESOLVED.value,
}


def offset(lat: float, lon: float, north_m: float, east_m: float) -> tuple[float, float]:
    dlat = north_m / 111_320.0
    dlon = east_m / (111_320.0 * math.cos(math.radians(lat)))
    return round(lat + dlat, 6), round(lon + dlon, 6)


def issue_anchor(issue: I) -> tuple[float, float]:
    lat, lon = LOCALITIES[issue.locality]
    return offset(lat, lon, issue.north, issue.east)


def status_events(issue: I, created: datetime, last_report: datetime, now: datetime) -> list[tuple[str, datetime]]:
    """Ordered (status, time) transitions ending at the issue's final status."""
    final_index = LIFECYCLE.index(issue.status)
    if final_index == 0:
        return []
    span = max(now - last_report, timedelta(hours=final_index * 2))
    events = []
    # First municipal action within ~1.5 days (bounded by the available span);
    # later steps are spread over the remaining time before "now".
    first = min(timedelta(hours=10 + 6 * (len(issue.key) + final_index)), span * (1 / (final_index + 1)))
    for step in range(1, final_index + 1):
        # Transitions happen after the last linked report and before "now".
        if step == 1:
            moment = last_report + first
        else:
            moment = last_report + first + (span - first) * ((step - 1) / final_index)
        if moment <= created:
            moment = created + timedelta(hours=step)
        events.append((LIFECYCLE[step], moment))
    return events


def _photo_for(category: str, counters: Counter) -> Optional[Path]:
    pool = PHOTO_POOL.get(category)
    if not pool:
        return None
    files = sorted(ASSET_DIR.glob(f"{pool}_*.jpg"))
    if not files:
        return None
    chosen = files[counters[pool] % len(files)]
    counters[pool] += 1
    return chosen


def _store_bytes(data: bytes, key: str) -> tuple[str, str]:
    upload_dir = Path(settings.upload_dir).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    name = f"{FILE_PREFIX}{key.lower()}-{hashlib.sha1(data).hexdigest()[:10]}.jpg"
    (upload_dir / name).write_bytes(data)
    return name, f"/uploads/{name}"


def _illustration(issue: I, index: int, *, resolution: bool) -> bytes:
    case = SimpleNamespace(category=issue.category, index=index, locality=issue.locality,
                           title=f"] {issue.reports[0].title}")
    return render_demo_image(case, resolution=resolution)


def _demo_rows(db: Session):
    reports = db.query(Report).filter(
        (Report.is_demo_data.is_(True)) | (Report.title.like("[SYNTHETIC DEMO%"))
    ).all()
    issues = db.query(CivicIssue).filter(
        (CivicIssue.is_demo_data.is_(True)) | (CivicIssue.title.like("[SYNTHETIC DEMO%"))
    ).all()
    return reports, issues


def audit(db: Session) -> dict:
    reports, issues = _demo_rows(db)
    return {
        "database": db.execute(text("select current_database()")).scalar_one(),
        "reports_total": db.query(Report).count(),
        "issues_total": db.query(CivicIssue).count(),
        "demo_reports": len(reports),
        "demo_issues": len(issues),
        "non_demo_reports_preserved": db.query(Report).count() - len(reports),
        "non_demo_issues_preserved": db.query(CivicIssue).count() - len(issues),
        "demo_issue_status": dict(Counter(issue.status for issue in issues)),
        "planned_reports": sum(len(i.reports) for i in ISSUES),
        "planned_issues": len(ISSUES),
    }


def _ensure_users(db: Session, password: str) -> tuple[list[User], dict[str, User]]:
    hashed = hash_password(password)

    def upsert(local: str, name: str, role: UserRole) -> User:
        email = f"{local}@{DEMO_DOMAIN}"
        user = db.query(User).filter(User.email == email).one_or_none()
        if user is None:
            user = User(email=email, full_name=name, role=role, hashed_password=hashed, is_active=True)
            db.add(user)
        else:
            user.full_name, user.role, user.hashed_password, user.is_active = name, role, hashed, True
        db.flush()
        return user

    citizens = [upsert(local, name, UserRole.CITIZEN) for local, name in CITIZENS]
    staff = {local: upsert(local, name, role) for local, name, role in STAFF}
    return citizens, staff


def _delete_demo_rows(db: Session) -> int:
    reports, issues = _demo_rows(db)
    files = {m.file_name for r in reports for m in r.media}
    files |= {(i.resolution_evidence_url or "").rsplit("/", 1)[-1] for i in issues if i.resolution_evidence_url}
    demo_report_ids = {r.id for r in reports}
    for report in reports:
        db.delete(report)
    db.flush()
    for issue in issues:
        # Never delete an issue that still has a non-demo report attached.
        remaining = db.query(Report).filter(Report.civic_issue_id == issue.id).count()
        if remaining == 0:
            db.delete(issue)
    db.flush()
    upload_dir = Path(settings.upload_dir).resolve()
    removed = 0
    for name in files:
        if name and (name.startswith(FILE_PREFIX) or name.startswith("synthetic-demo-")):
            path = (upload_dir / name).resolve()
            if str(path).startswith(str(upload_dir)) and path.is_file():
                path.unlink()
                removed += 1
    return len(demo_report_ids)


def apply(db: Session, *, run_ai: bool, password: str) -> dict:
    deleted = _delete_demo_rows(db)
    citizens, staff = _ensure_users(db, password)
    officer = staff["officer"]
    now = datetime.now(timezone.utc).replace(microsecond=0)
    counters: Counter = Counter()

    if run_ai:
        from app.services.ai_service import AIService
    # Build a chronological event stream across all issues so the real matcher
    # sees exactly the issues that would have been active at each submission.
    events = []
    for order, issue in enumerate(ISSUES):
        created = now - timedelta(days=issue.days_ago)
        anchor = issue_anchor(issue)
        times = []
        for index, report in enumerate(issue.reports):
            at = created + timedelta(hours=report.hours_after)
            times.append(at)
            events.append((at, 0, order, index, "report"))
        for status, at in status_events(issue, created, max(times), now):
            events.append((at, 1, order, status, "status"))
    events.sort(key=lambda event: (event[0], event[1], event[2]))

    issue_of_key: dict[str, CivicIssue] = {}
    report_rows: dict[tuple[int, int], Report] = {}
    first_photo: dict[str, bytes] = {}
    linkage = []

    for at, _kind_order, order, payload, kind in events:
        spec = ISSUES[order]
        if kind == "report":
            index = payload
            rspec = spec.reports[index]
            anchor = issue_anchor(spec)
            lat, lon = offset(anchor[0], anchor[1], rspec.dn, rspec.de)
            reporter = citizens[rspec.citizen]
            photo_path = None if rspec.same_photo_as_first else _photo_for(spec.category, counters)
            if rspec.same_photo_as_first and spec.key in first_photo:
                image_bytes = first_photo[spec.key]
                provenance = "forwarded copy of the first report's photo"
            elif photo_path is not None:
                image_bytes = photo_path.read_bytes()
                provenance = photo_path.name
            else:
                image_bytes = _illustration(spec, order * 10 + index, resolution=False)
                provenance = "generated illustration"
            first_photo.setdefault(spec.key, image_bytes)

            ai_category = ai_confidence = None
            if run_ai:
                result = AIService.analyze_report(text=f"{rspec.title}. {rspec.description}", image_source=image_bytes)
                ai_category, ai_confidence = result.get("suggested_category"), result.get("suggested_confidence")

            report = Report(
                is_demo_data=True,
                title=rspec.title,
                description=rspec.description,
                category=spec.category,
                status=ReportStatus.SUBMITTED.value,
                severity=rspec.severity or spec.severity,
                latitude=lat,
                longitude=lon,
                location_accuracy=12.0,
                address=f"Near {spec.landmark}, {spec.locality}, Pune",
                locality=spec.locality,
                city="Pune",
                district="Pune",
                state="Maharashtra",
                reporter_id=reporter.id,
                ai_category=ai_category,
                ai_confidence=ai_confidence,
                location_validation_status="MISSING_METADATA",
                created_at=at,
                updated_at=at,
            )
            db.add(report)
            db.flush()
            name, url = _store_bytes(image_bytes, f"{spec.key}-r{index + 1}")
            db.add(ReportMedia(report_id=report.id, file_url=url, file_name=name, file_type="image/jpeg",
                               file_size=len(image_bytes), created_at=at))
            db.add(ReportStatusLog(report_id=report.id, changed_by_id=reporter.id, previous_status="NONE",
                                   new_status=ReportStatus.SUBMITTED.value,
                                   comment="Issue report submitted by citizen.", created_at=at))
            db.flush()
            db.refresh(report)

            evaluation = CivicIssueService.evaluate_duplicates(
                db, lat, lon, spec.category, rspec.description,
                image_bytes=image_bytes, is_demo_data=True,
            )
            match = evaluation["match"]
            if match is not None:
                reasons = "; ".join(evaluation["best"]["reasons"])
                report.civic_issue_id = match.id
                match.report_count += 1
                match.updated_at = at
                if {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}[report.severity] > {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}[match.severity]:
                    match.severity = report.severity
                db.add(CivicIssueStatusLog(
                    civic_issue_id=match.id, changed_by_id=reporter.id, previous_status=match.status,
                    new_status=match.status, created_at=at,
                    comment=(f"New citizen submission (Report #{report.id}) linked as duplicate/related issue. "
                             f"Evidence: {reasons}; {evaluation['best']['distance_m']:.0f} m from the issue."),
                ))
                # Linked reports inherit the issue's current workflow state.
                if match.status != "PENDING":
                    db.add(ReportStatusLog(report_id=report.id, changed_by_id=officer.id,
                                           previous_status=ReportStatus.SUBMITTED.value,
                                           new_status=REPORT_STATUS[match.status], created_at=at + timedelta(minutes=5),
                                           comment="Linked to an issue already being handled by the municipality."))
                    report.status = REPORT_STATUS[match.status]
                    report.assigned_department_id = match.assigned_department_id
                linked_issue = match
            else:
                recurrence = CivicIssueService.find_recent_resolved_issue(db, report)
                note = ""
                if recurrence:
                    note = (f" Possible recurrence: issue #{recurrence[0].id} in the same category was "
                            f"{recurrence[0].status.lower()} {recurrence[1]:.0f} m away; a new issue was opened for review.")
                linked_issue = CivicIssue(
                    is_demo_data=True, title=rspec.title, description=rspec.description, category=spec.category,
                    status="PENDING", severity=report.severity, latitude=lat, longitude=lon,
                    address=report.address, locality=spec.locality, city="Pune", district="Pune",
                    state="Maharashtra", report_count=1, ai_category=ai_category, ai_confidence=ai_confidence,
                    created_at=at, updated_at=at,
                )
                db.add(linked_issue)
                db.flush()
                report.civic_issue_id = linked_issue.id
                db.add(CivicIssueStatusLog(
                    civic_issue_id=linked_issue.id, changed_by_id=reporter.id, previous_status="NONE",
                    new_status="PENDING", created_at=at,
                    comment=f"Civic Issue created from initial citizen Report #{report.id}.{note}",
                ))
            db.flush()
            issue_of_key.setdefault(spec.key, linked_issue)
            report_rows[(order, index)] = report
            linkage.append({"expected_issue": spec.key, "report_id": report.id, "issue_id": linked_issue.id,
                            "linked": match is not None, "method": evaluation["method"], "photo": provenance})
            continue

        # Status transition on the issue created for this spec.
        issue = issue_of_key[spec.key]
        new_status, previous = payload, issue.status
        remark_key = {"ASSIGNED": "assign", "IN_PROGRESS": "progress", "RESOLVED": "resolve", "CLOSED": "close"}[new_status]
        remark = spec.remarks.get(remark_key) or f"Status updated to {new_status.replace('_', ' ').title()}."
        department = DEPARTMENTS[spec.category]
        if new_status == "ASSIGNED":
            issue.assigned_department_id = department
            comment = f"Assigned to department {department}. Notes: {remark}"
        elif new_status == "RESOLVED":
            evidence = _illustration(spec, order, resolution=True)
            _name, evidence_url = _store_bytes(evidence, f"{spec.key}-resolution")
            issue.resolution_notes = remark
            issue.resolution_evidence_url = evidence_url
            issue.resolution_timestamp = at
            issue.resolution_location_status = "NO_LOCATION"
            issue.resolved_at = at
            comment = f"Issue resolved. Evidence/Notes: {remark}"
        elif new_status == "CLOSED":
            issue.closed_at = at
            comment = remark
        else:
            comment = remark
        issue.status = new_status
        issue.updated_at = at
        db.add(CivicIssueStatusLog(civic_issue_id=issue.id, changed_by_id=officer.id, previous_status=previous,
                                   new_status=new_status, comment=comment, created_at=at))
        for report in db.query(Report).filter(Report.civic_issue_id == issue.id).all():
            if new_status == "ASSIGNED":
                report.assigned_department_id = department
            target = REPORT_STATUS[new_status]
            if report.status != target:
                db.add(ReportStatusLog(report_id=report.id, changed_by_id=officer.id, previous_status=report.status,
                                       new_status=target, comment=comment, created_at=at))
                report.status = target
                report.updated_at = at
        db.flush()

    # A few community interactions (fictional).
    for (order, index), report in list(report_rows.items())[::4]:
        commenter = citizens[(index + order + 1) % len(citizens)]
        db.add(Comment(report_id=report.id, user_id=commenter.id, created_at=report.created_at + timedelta(hours=6),
                       content="Same problem here, please prioritise this. (demo comment)"))
        for voter in citizens[:3]:
            if voter.id != report.reporter_id:
                db.add(Upvote(report_id=report.id, user_id=voter.id, created_at=report.created_at + timedelta(hours=8)))
    db.commit()

    # Verify the matcher grouped reports exactly as the scenario expects.
    by_expected = defaultdict(set)
    for row in linkage:
        by_expected[row["expected_issue"]].add(row["issue_id"])
    mismatches = [key for key, ids in by_expected.items() if len(ids) != 1]
    issue_ids = [next(iter(ids)) for ids in by_expected.values() if len(ids) == 1]
    if len(set(issue_ids)) != len(issue_ids):
        mismatches.append("two scenario issues were merged into one civic issue")
    return {"deleted_demo_reports": deleted, "reports": len(linkage), "issues": len(set(r["issue_id"] for r in linkage)),
            "linked_duplicates": sum(1 for r in linkage if r["linked"]), "grouping_mismatches": mismatches,
            "method": Counter(r["method"] for r in linkage), "linkage": linkage}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="replace demo rows (otherwise audit only)")
    parser.add_argument("--run-ai", action="store_true", help="store real model output on demo reports")
    parser.add_argument("--report", type=Path, help="write the linkage verification JSON here")
    args = parser.parse_args()

    if settings.app_env.strip().lower() == "production":
        raise SystemExit("Refusing to run in production.")
    with SessionLocal() as db:
        database = db.execute(text("select current_database()")).scalar_one()
        if database != "civic_db_test":
            raise SystemExit(f"Refusing to run against {database!r}; only civic_db_test is allowed.")
        print("Audit before:", json.dumps(audit(db), indent=1))
        if not args.apply:
            print("Read-only audit complete. Re-run with --apply to replace demo rows.")
            return
        password = os.environ.get("DEMO_ACCOUNT_PASSWORD", DEFAULT_PASSWORD)
        result = apply(db, run_ai=args.run_ai, password=password)
        summary = {k: v for k, v in result.items() if k != "linkage"}
        print("Seed result:", json.dumps(summary, indent=1, default=str))
        if args.report:
            args.report.write_text(json.dumps(result, indent=1, default=str))
        print("Audit after:", json.dumps(audit(db), indent=1))
        print(f"Demo accounts: {', '.join(f'{c}@{DEMO_DOMAIN}' for c, _ in CITIZENS[:1] + [(s[0], '') for s in STAFF])}"
              " (password from DEMO_ACCOUNT_PASSWORD or the documented development default)")
        if result["grouping_mismatches"]:
            print("WARNING: matcher grouping differs from scenario:", result["grouping_mismatches"])


if __name__ == "__main__":
    main()
