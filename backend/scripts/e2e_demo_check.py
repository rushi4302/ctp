"""End-to-end API check of the demo workflow against a running local backend.

Run after ``seed_demo_data.py --apply`` with the API on http://127.0.0.1:8000::

    python scripts/e2e_demo_check.py [--base http://127.0.0.1:8000]

Uses only the fictional demo accounts, so every record it creates is flagged
as demonstration data (re-run the seed to reset). Prints PASS/FAIL per check
and exits non-zero on any failure. It never prints passwords or tokens.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PHOTOS = ROOT / "demo_assets" / "photos"
PASSWORD = os.environ.get("DEMO_ACCOUNT_PASSWORD")
DOMAIN = "demo.example.com"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  -- {detail}" if detail else ""), flush=True)
    return bool(ok)


def photo(name: str) -> bytes:
    path = PHOTOS / name
    if path.is_file():
        return path.read_bytes()
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), (90, 90, 90)).save(buffer, format="JPEG")
    return buffer.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    if not PASSWORD:
        parser.error("Set DEMO_ACCOUNT_PASSWORD in the local environment before running the demo E2E check.")
    api = httpx.Client(base_url=args.base + "/api/v1", timeout=180)

    def login(local: str, password: str = PASSWORD):
        return api.post("/login", json={"email": f"{local}@{DOMAIN}", "password": password})

    # --- Authentication -------------------------------------------------
    bad = login("citizen", "wrong-password")
    check("invalid login rejected", bad.status_code == 401, str(bad.status_code))
    tokens = {}
    for local in ("citizen", "citizen2", "officer", "admin"):
        response = login(local)
        ok = check(f"login {local}", response.status_code == 200, str(response.status_code))
        if ok:
            tokens[local] = {"Authorization": f"Bearer {response.json()['access_token']}"}
    if len(tokens) < 4:
        return 1
    me = api.get("/me", headers=tokens["officer"]).json()
    check("officer role is municipality", str(me.get("role", "")).lower() == "municipality", str(me.get("role")))

    stats_before = api.get("/transparency/stats").json()
    check("public stats reachable without login", "total_unique_civic_issues" in stats_before)

    # --- AI analysis ----------------------------------------------------
    pothole = photo("pothole_05.jpg")
    analysis = api.post(
        "/reports/analyze-ai", headers=tokens["citizen"],
        data={"text": "Large pothole near Kesnand Road bus stop"},
        files={"image": ("pothole.jpg", pothole, "image/jpeg")},
    )
    body = analysis.json() if analysis.status_code == 200 else {}
    models = body.get("available_models", {})
    check("AI analysis returns 200", analysis.status_code == 200, str(analysis.status_code))
    check("AI analysis reports per-model status", bool(models), str(models))
    check("AI suggestion is a supported category or withheld",
          body.get("suggested_category") in (None, "Pothole/Road Damage", "Garbage", "Flooding / Waterlogging",
                                             "Drainage Problem", "Streetlight Issue", "Water Leakage", "Other"),
          f"{body.get('suggested_category')} ({body.get('model_agreement')})")
    bad_image = api.post("/reports/analyze-ai", headers=tokens["citizen"],
                         files={"image": ("fake.jpg", b"not an image", "image/jpeg")})
    check("invalid image rejected by AI analysis", bad_image.status_code == 422, str(bad_image.status_code))

    # --- Citizen submission that duplicates seeded issue W1 -------------
    issues = api.get("/civic-issues", headers=tokens["officer"], params={"limit": 200}).json()
    w1 = next((i for i in issues if "Kesnand Road junction" in i["title"] and i["category"] == "Pothole/Road Damage"), None)
    check("seeded Kesnand Road pothole issue exists", w1 is not None)
    if w1 is None:
        return 1
    count_before = w1["report_count"]
    form = {
        "title": "Kesnand Road pothole still dangerous",
        "description": "Pothole at Kesnand Road junction near the bus stop is still open and very deep.",
        "category": "Pothole/Road Damage", "severity": "HIGH",
        "latitude": str(w1["latitude"] + 0.00005), "longitude": str(w1["longitude"] + 0.00004),
        "locality": "Wagholi", "city": "Pune", "address": "Near Kesnand Road junction, Wagholi, Pune",
    }
    created = api.post("/reports", headers=tokens["citizen2"], data=form,
                       files={"image": ("pothole.jpg", pothole, "image/jpeg")})
    check("citizen report with photo created", created.status_code == 201, created.text[:200] if created.status_code != 201 else "")
    report = created.json() if created.status_code == 201 else {}
    dup = report.get("duplicate_detection") or {}
    check("new report linked to existing issue (duplicate)", dup.get("linked_to_existing_issue") is True and report.get("civic_issue_id") == w1["id"],
          dup.get("explanation", ""))
    check("report count incremented", report.get("related_report_count") == count_before + 1,
          f"{count_before} -> {report.get('related_report_count')}")
    check("photo stored and served", bool(report.get("media")) and
          httpx.get(args.base + report["media"][0]["file_url"]).status_code == 200)

    # --- Separate, unrelated report creates a new issue -----------------
    form2 = dict(form, title="Garbage dumped opposite school gate", category="Garbage",
                 description="Garbage bags dumped opposite the school gate on Bakori Road.",
                 latitude="18.5760", longitude="73.9850", severity="MEDIUM")
    created2 = api.post("/reports", headers=tokens["citizen"], data=form2,
                        files={"image": ("garbage.jpg", photo("garbage_09.jpg"), "image/jpeg")})
    report2 = created2.json() if created2.status_code == 201 else {}
    check("unrelated report creates a new civic issue",
          created2.status_code == 201 and (report2.get("duplicate_detection") or {}).get("linked_to_existing_issue") is False)
    new_issue_id = report2.get("civic_issue_id")

    missing = api.post("/reports", headers=tokens["citizen"], data={"title": "x", "category": "Garbage"})
    check("missing description/location rejected", missing.status_code == 422, str(missing.status_code))

    # --- Permissions ----------------------------------------------------
    forbidden = api.patch(f"/civic-issues/{new_issue_id}/status", headers=tokens["citizen"],
                          json={"status": "IN_PROGRESS"})
    check("citizen cannot change issue status", forbidden.status_code == 403, str(forbidden.status_code))
    forbidden_assign = api.patch(f"/civic-issues/{new_issue_id}/assign", headers=tokens["citizen"],
                                 json={"department_id": "Solid Waste Management"})
    check("citizen cannot assign department", forbidden_assign.status_code == 403, str(forbidden_assign.status_code))
    anon = api.patch(f"/civic-issues/{new_issue_id}/status", json={"status": "IN_PROGRESS"})
    check("anonymous status change rejected", anon.status_code in (401, 403), str(anon.status_code))

    # --- Officer workflow -----------------------------------------------
    assign = api.patch(f"/civic-issues/{new_issue_id}/assign", headers=tokens["officer"],
                       json={"department_id": "Solid Waste Management", "notes": "Clear within 24 hours."})
    check("officer assigns department", assign.status_code == 200 and assign.json()["status"] == "ASSIGNED",
          str(assign.status_code))
    invalid = api.patch(f"/civic-issues/{new_issue_id}/status", headers=tokens["officer"], json={"status": "PENDING"})
    check("invalid transition ASSIGNED -> PENDING rejected", invalid.status_code == 409, str(invalid.status_code))
    progress = api.patch(f"/civic-issues/{new_issue_id}/status", headers=tokens["officer"],
                         json={"status": "IN_PROGRESS", "comment": "Sanitation crew dispatched."})
    check("officer moves issue to IN_PROGRESS", progress.status_code == 200, str(progress.status_code))
    far = api.post(f"/civic-issues/{new_issue_id}/resolve", headers=tokens["officer"],
                   data={"resolution_notes": "Area cleared and bags removed.", "resolution_latitude": "18.60",
                         "resolution_longitude": "73.99"},
                   files={"evidence_image": ("after.jpg", photo("garbage_10.jpg"), "image/jpeg")})
    resolved = far.json() if far.status_code == 200 else {}
    check("officer resolves with evidence photo (far GPS flagged, no crash)",
          far.status_code == 200 and resolved.get("resolution_location_status") == "MISMATCH",
          f"{far.status_code} {resolved.get('resolution_location_status')}")
    check("evidence photo served", bool(resolved.get("resolution_evidence_url")) and
          httpx.get(args.base + resolved["resolution_evidence_url"]).status_code == 200)

    # --- Citizen tracking -----------------------------------------------
    detail = api.get(f"/reports/{report2.get('id')}", headers=tokens["citizen"]).json()
    statuses = [log["new_status"] for log in detail.get("status_logs", [])]
    check("citizen sees RESOLVED with full history", detail.get("status") == "RESOLVED"
          and statuses[:1] == ["SUBMITTED"] and "RESOLVED" in statuses, " -> ".join(statuses))
    issue_detail = api.get(f"/civic-issues/{w1['id']}", headers=tokens["citizen2"])
    logs = issue_detail.json().get("status_logs", []) if issue_detail.status_code == 200 else []
    check("issue timeline records duplicate evidence", any("Evidence:" in (log.get("comment") or "") for log in logs))

    # --- Transparency reflects changes ----------------------------------
    stats_after = api.get("/transparency/stats").json()
    check("public report count increased by 2",
          stats_after["total_valid_reports"] == stats_before["total_valid_reports"] + 2,
          f"{stats_before['total_valid_reports']} -> {stats_after['total_valid_reports']}")
    check("unique issue count increased by 1 (duplicate not double-counted)",
          stats_after["total_unique_civic_issues"] == stats_before["total_unique_civic_issues"] + 1,
          f"{stats_before['total_unique_civic_issues']} -> {stats_after['total_unique_civic_issues']}")
    check("resolved count increased by 1",
          stats_after["resolved_issues"] == stats_before["resolved_issues"] + 1,
          f"{stats_before['resolved_issues']} -> {stats_after['resolved_issues']}")
    check("demo-data notice present", stats_after.get("includes_demo_data") is True
          and "DEMONSTRATION" in stats_after.get("data_notice", ""))
    kothrud = api.get("/transparency/health-score", params={"locality": "Kothrud"}).json()
    check("CHI withheld for locality with < 5 issues", kothrud.get("overall_score") is None
          and kothrud.get("rating") == "INSUFFICIENT_DATA", f"{kothrud.get('total_issues_analyzed')} issues")
    wagholi = api.get("/transparency/health-score", params={"locality": "Wagholi"}).json()
    weights = sum(c["weight"] for c in wagholi.get("components", {}).values())
    recomputed = round(sum(c["score"] * c["weight"] for c in wagholi.get("components", {}).values()), 1)
    check("CHI computed for Wagholi and equals weighted components",
          wagholi.get("overall_score") is not None and abs(weights - 1.0) < 1e-9
          and abs(recomputed - wagholi["overall_score"]) <= 0.1, f"{wagholi.get('overall_score')} ({wagholi.get('rating')})")
    points = api.get("/transparency/map").json()
    check("public map exposes no reporter identity", points and all("reporter_id" not in p and "email" not in p for p in points))

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
