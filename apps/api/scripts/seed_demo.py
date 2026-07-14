"""Seed a few sample documents so the app (and the AI corpus) has content.

Usage: uv run python scripts/seed_demo.py
Idempotent-ish: skips seeding if any documents already exist.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import create_engine, create_session_factory  # noqa: E402
from app.repositories.document import DocumentRepository  # noqa: E402
from app.services.document import DocumentService  # noqa: E402
from app.storage import get_storage_backend  # noqa: E402

SAMPLES: list[tuple[str, str, list[str], str, bytes]] = [
    (
        "Remote Work Policy",
        "How and when staff may work remotely.",
        ["policy", "hr"],
        "remote-work-policy.txt",
        b"Remote Work Policy\n\n"
        b"Staff may work remotely up to 2 days per week. Employees must be present "
        b"in the office on Tuesdays and Thursdays for team collaboration. Requests "
        b"for fully-remote arrangements require manager and HR approval.\n",
    ),
    (
        "Expense Reimbursement Guide",
        "Daily limits and how to submit expenses.",
        ["finance", "guide"],
        "expense-guide.txt",
        b"Expense Reimbursement Guide\n\n"
        b"The daily meal allowance is 50 dollars. Receipts are required for any "
        b"expense over 20 dollars. Submit claims within 30 days through the finance "
        b"portal. Reimbursements are paid with the next payroll run.\n",
    ),
    (
        "Onboarding Checklist",
        "What new hires complete in week one.",
        ["hr", "onboarding"],
        "onboarding.txt",
        b"New Hire Onboarding Checklist\n\n"
        b"Day 1: collect laptop, set up accounts, read the security policy.\n"
        b"Week 1: complete the compliance training, meet your team, set goals.\n"
        b"Probation period is 90 days. Benefits enrollment closes after 30 days.\n",
    ),
]


async def seed() -> None:
    engine = create_engine()
    factory = create_session_factory(engine)
    await get_storage_backend().ensure_bucket()
    try:
        async with factory() as session:
            existing = await DocumentRepository(session).list_active_page(None, 1)
            if existing:
                print("Documents already present — skipping seed.")
                return
            service = DocumentService(session)
            for title, description, tags, file_name, data in SAMPLES:
                doc = await service.create(
                    title=title,
                    description=description,
                    tags=tags,
                    file_name=file_name,
                    content_type="text/plain",
                    data=data,
                )
                print(f"Seeded document: {doc.title}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
    print("Done.")
