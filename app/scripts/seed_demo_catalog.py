#!/usr/bin/env python3
"""Seed clearly-labelled demo papers for every subject/year slot.

Scope: all streams/specializations/semesters/subjects in the taxonomy
(app/data/demo_taxonomy.json, mirrored from pyqData.js) x DEMO_YEARS
(2023-2027). See app/services/demo_catalog.py for the honesty rules.

Safety:
- Dry-run by default: prints exact counts, writes nothing.
- Applying or removing requires SEED_DEMO_CATALOG=true in the environment
  AND the explicit --apply / --remove flag. A backend deploy alone never
  seeds the production database (mass data update needs user approval).
- Idempotent: each slot has a stable demo key (checksum + tag); re-running
  creates no duplicates.
- Never overwrites or shadows a genuine/pending/rejected paper: if any
  non-demo paper already occupies a slot+year, that demo is skipped.
- Removable in one operation: --remove deletes only rows tagged
  "demo-catalog" (the legacy Computer Science demo papers are untouched).

Usage:
    python -m app.scripts.seed_demo_catalog              # dry-run counts
    SEED_DEMO_CATALOG=true python -m app.scripts.seed_demo_catalog --apply
    SEED_DEMO_CATALOG=true python -m app.scripts.seed_demo_catalog --update
    SEED_DEMO_CATALOG=true python -m app.scripts.seed_demo_catalog --remove
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import select

from app.services.demo_catalog import (
    DEMO_YEARS,
    UNIVERSITY_LABEL,
    iter_demo_slots,
    taxonomy_counts,
)
from app.services.paper_provenance import DEMO_CATALOG_TAG, is_demo_paper

TENANT_ID = 1


def _slot_identity(stream, specialization, semester, subject, year):
    return (
        str(stream or "").strip().casefold(),
        str(specialization or "").strip().casefold(),
        str(semester or "").strip().casefold(),
        str(subject or "").strip().casefold(),
        int(year or 0),
    )


async def plan_demo_catalog(db, years=DEMO_YEARS) -> dict:
    """Compare generated slots with existing rows. Read-only."""
    from app.models.paper import Paper

    slots = list(iter_demo_slots(years))
    rows = (
        await db.execute(
            select(
                Paper.stream,
                Paper.specialization,
                Paper.semester,
                Paper.subject,
                Paper.year,
                Paper.title,
                Paper.description,
                Paper.tags,
                Paper.file_name,
                Paper.checksum,
            )
        )
    ).all()

    existing_demo_keys = set()
    occupied_by_demo = set()
    occupied_by_real = set()
    for stream, spec, semester, subject, year, title, description, tags, file_name, checksum in rows:
        identity = _slot_identity(stream, spec, semester, subject, year)
        probe = type(
            "Probe",
            (),
            {"title": title, "description": description, "tags": tags, "file_name": file_name},
        )()
        if is_demo_paper(probe):
            occupied_by_demo.add(identity)
            if checksum:
                existing_demo_keys.add(checksum)
            for tag in tags or []:
                if str(tag).startswith("demo-catalog:v1:"):
                    existing_demo_keys.add(str(tag))
        else:
            # Genuine, pending or rejected: never shadow it with a demo.
            occupied_by_real.add(identity)

    to_create, skipped_existing_demo, skipped_real = [], 0, 0
    for slot in slots:
        identity = _slot_identity(
            slot.stream, slot.specialization, slot.semester, slot.subject, slot.year
        )
        if slot.key in existing_demo_keys or slot.checksum in existing_demo_keys or identity in occupied_by_demo:
            skipped_existing_demo += 1
        elif identity in occupied_by_real:
            skipped_real += 1
        else:
            to_create.append(slot)

    return {
        "taxonomy": taxonomy_counts(years),
        "generated": len(slots),
        "to_create": to_create,
        "skipped_existing_demo": skipped_existing_demo,
        "skipped_real_or_pending": skipped_real,
    }


async def seed_demo_catalog(db, *, uploader_id: int, tenant_id: int = TENANT_ID,
                            years=DEMO_YEARS, dry_run: bool = True) -> dict:
    """Create missing demo-catalog papers (or only count them, dry-run)."""
    from app.models.paper import ExamType, Paper, PaperStatus, ProcessingStatus

    plan = await plan_demo_catalog(db, years)
    created = 0
    if not dry_run and plan["to_create"]:
        now = datetime.now(timezone.utc)
        db.add_all(
            Paper(
                title=slot.title,
                description=slot.description,
                subject=slot.subject,
                university=UNIVERSITY_LABEL,
                course=f"{slot.stream} {slot.specialization}",
                stream=slot.stream,
                specialization=slot.specialization,
                year=slot.year,
                semester=slot.semester,
                exam_type=ExamType.OTHER,
                duration_minutes=None,
                max_marks=80,  # OU sample pattern total (exam_pattern.TOTAL_MARKS)
                difficulty_level=None,
                tags=slot.tags,
                file_url=None,  # PDF generated on download; no stored file
                file_name=slot.file_name,
                file_size=None,
                file_type="application/pdf",
                checksum=slot.checksum,
                extracted_text=slot.placeholder_text,
                page_count=1,
                processing_status=ProcessingStatus.COMPLETED,
                status=PaperStatus.APPROVED,
                moderation_notes="Generated sample paper — OU pattern placeholders, not a real paper.",
                tenant_id=tenant_id,
                uploader_id=uploader_id,
                approved_at=now,
            )
            for slot in plan["to_create"]
        )
        await db.commit()
        created = len(plan["to_create"])

    return {
        "taxonomy": plan["taxonomy"],
        "generated": plan["generated"],
        "created": created,
        "would_create": len(plan["to_create"]),
        "skipped_existing_demo": plan["skipped_existing_demo"],
        "skipped_real_or_pending": plan["skipped_real_or_pending"],
        "dry_run": dry_run,
    }


async def update_demo_catalog(db, *, years=DEMO_YEARS, dry_run: bool = True) -> dict:
    """Idempotently refresh existing demo-catalog rows to current format.

    Updates title/description/file_name/extracted_text/university/max_marks
    for rows tagged "demo-catalog" matched to a generated slot (by stable
    key tag, checksum, or slot identity). Dry-run by default: counts only.
    Never touches real/pending/rejected papers or the legacy sample papers
    (those are normalized by seed_demo_papers on backend boot). Applying
    requires SEED_DEMO_CATALOG=true + --update, i.e. separate approval for
    the production data update.
    """
    from app.models.paper import Paper

    slots = list(iter_demo_slots(years))
    by_key = {slot.key: slot for slot in slots}
    by_checksum = {slot.checksum: slot for slot in slots}
    by_identity = {
        _slot_identity(s.stream, s.specialization, s.semester, s.subject, s.year): s
        for s in slots
    }
    rows = (await db.execute(select(Paper))).scalars().all()
    matched = updated = unchanged = 0
    for row in rows:
        tags = [str(tag) for tag in (row.tags or [])]
        if DEMO_CATALOG_TAG not in [t.strip().casefold() for t in tags]:
            continue
        slot = next((by_key[t] for t in tags if t in by_key), None)
        if slot is None:
            slot = by_checksum.get(row.checksum or "")
        if slot is None:
            slot = by_identity.get(
                _slot_identity(row.stream, row.specialization, row.semester,
                               row.subject, row.year)
            )
        if slot is None:
            continue
        matched += 1
        desired = {
            "title": slot.title,
            "description": slot.description,
            "file_name": slot.file_name,
            "extracted_text": slot.placeholder_text,
            "university": UNIVERSITY_LABEL,
            "max_marks": 80,
        }
        if all(getattr(row, field) == value for field, value in desired.items()):
            unchanged += 1
            continue
        updated += 1
        if not dry_run:
            for field, value in desired.items():
                setattr(row, field, value)
    if not dry_run and updated:
        await db.commit()
    return {
        "generated": len(slots),
        "matched_existing": matched,
        "would_update": updated,
        "updated": 0 if dry_run else updated,
        "unchanged": unchanged,
        "dry_run": dry_run,
    }


async def remove_demo_catalog(db, *, dry_run: bool = True) -> dict:
    """One-operation removal of generated demo-catalog rows only."""
    from app.models.paper import Paper

    rows = (await db.execute(select(Paper.id, Paper.tags))).all()
    ids = [
        paper_id
        for paper_id, tags in rows
        if DEMO_CATALOG_TAG in [str(tag).strip().casefold() for tag in (tags or [])]
    ]
    if not dry_run and ids:
        from sqlalchemy import delete

        await db.execute(delete(Paper).where(Paper.id.in_(ids)))
        await db.commit()
    return {"demo_catalog_papers": len(ids), "removed": 0 if dry_run else len(ids),
            "dry_run": dry_run}


async def _admin_id(db):
    from app.models.user import User, UserRole

    admin = (
        await db.execute(
            select(User)
            .filter(User.role.in_([UserRole.ADMIN, UserRole.TENANT_ADMIN, UserRole.SUPER_ADMIN]))
            .order_by(User.id)
            .limit(1)
        )
    ).scalars().first()
    return admin.id if admin else None


async def run(*, apply: bool = False, remove: bool = False, update: bool = False) -> dict:
    """Entry point used by the CLI and (only when opted in) app startup."""
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.utils.bootstrap import ensure_default_tenant

    if settings.MIGRATION_MAINTENANCE_MODE:
        print("[SKIP] Database migration maintenance")
        return {"skipped": "maintenance"}

    opted_in = bool(getattr(settings, "SEED_DEMO_CATALOG", False))
    if (apply or remove or update) and not opted_in:
        print(
            "[REFUSED] SEED_DEMO_CATALOG is not true; demo catalog seeding is "
            "opt-in so a deploy alone never writes thousands of rows. "
            "Re-run with SEED_DEMO_CATALOG=true after approval."
        )
        return {"refused": "SEED_DEMO_CATALOG not enabled"}

    await ensure_default_tenant()
    async with AsyncSessionLocal() as db:
        if update:
            result = await update_demo_catalog(db, dry_run=False)
            print(f"[OK] Updated {result['updated']} demo-catalog paper(s) "
                  f"({result['unchanged']} already current).")
            return result
        if remove:
            result = await remove_demo_catalog(db, dry_run=False)
            print(f"[OK] Removed {result['removed']} demo-catalog paper(s).")
            return result
        if not apply:
            upd = await update_demo_catalog(db, dry_run=True)
            print(f"Dry-run update check: {upd['matched_existing']} existing "
                  f"demo-catalog rows matched, {upd['would_update']} would "
                  f"update to the OU sample pattern, {upd['unchanged']} "
                  "already current.")
        admin_id = await _admin_id(db)
        if admin_id is None:
            print("[SKIP] no admin user found — run seed_demo_user first")
            return {"skipped": "no admin"}
        result = await seed_demo_catalog(
            db, uploader_id=admin_id, dry_run=not apply
        )
        counts = result["taxonomy"]
        print(
            f"Taxonomy: {counts['streams']} streams, "
            f"{counts['specializations']} specializations, "
            f"{counts['subject_slots']} subject slots x years {counts['years']} "
            f"= {result['generated']} demo papers generated."
        )
        for stream, info in counts["per_stream"].items():
            print(f"  {stream}: {info['subject_slots']} slots, {info['demo_papers']} demo papers")
        print(
            f"{'Created' if apply else 'Dry-run, would create'}: "
            f"{result['created'] if apply else result['would_create']}; "
            f"skipped existing demo: {result['skipped_existing_demo']}; "
            f"skipped real/pending slot: {result['skipped_real_or_pending']}."
        )
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true",
                       help="write rows (requires SEED_DEMO_CATALOG=true)")
    group.add_argument("--update", action="store_true",
                       help="refresh existing demo-catalog rows to the current "
                            "OU sample pattern/titles (requires SEED_DEMO_CATALOG=true)")
    group.add_argument("--remove", action="store_true",
                       help="delete demo-catalog rows (requires SEED_DEMO_CATALOG=true)")
    args = parser.parse_args()
    try:
        asyncio.run(run(apply=args.apply, remove=args.remove, update=args.update))
    except Exception:
        import logging

        logging.getLogger(__name__).exception("Demo catalog seed failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
