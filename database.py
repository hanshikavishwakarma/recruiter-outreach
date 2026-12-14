"""Small CSV storage layer."""

import csv
import os

from settings import HISTORY_CSV, RECRUITERS_CSV

RECRUITER_FIELDS = [
    "recruiter_name", "recruiter_email", "role", "post_url",
    "job_description", "email_sent_status", "timestamp",
]

HISTORY_FIELDS = [
    "recruiter_name", "recruiter_email", "role", "post_url", "candidate",
    "email_sent_status", "timestamp", "subject", "message_id",
    "followup_count", "last_followup_at", "replied",
]

DEFAULTS = {"followup_count": "0", "replied": "0"}


def load(path, fields):
    """Read a CSV file. Missing columns are added so old files keep working."""
    if not os.path.exists(path):
        return []

    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        header = reader.fieldnames or []
        rows = [
            {name: row.get(name) or DEFAULTS.get(name, "") for name in fields}
            for row in reader
        ]

    if header != fields:
        save(path, fields, rows)
    return rows


def save(path, fields, rows):
    # write to a temp file first so a crash cannot leave half a database
    temp_path = f"{path}.tmp"
    with open(temp_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp_path, path)


def load_recruiters():
    return load(RECRUITERS_CSV, RECRUITER_FIELDS)


def save_recruiters(rows):
    save(RECRUITERS_CSV, RECRUITER_FIELDS, rows)


def load_history():
    return load(HISTORY_CSV, HISTORY_FIELDS)


def save_history(rows):
    save(HISTORY_CSV, HISTORY_FIELDS, rows)


def add_recruiters(new_rows):
    """Append scraped recruiters, skipping the ones already stored."""
    rows = load_recruiters()
    seen = {(r["recruiter_email"].lower(), r["role"].lower()) for r in rows}
    added = 0

    for row in new_rows:
        key = (row["recruiter_email"].lower(), row["role"].lower())
        if key not in seen:
            rows.append(row)
            seen.add(key)
            added += 1

    save_recruiters(rows)
    return added


def already_contacted(history, email, candidate):
    return any(
        r["recruiter_email"].lower() == email.lower()
        and r["candidate"] == candidate
        and r["email_sent_status"] == "sent"
        for r in history
    )
