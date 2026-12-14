"""Mark recruiters as replied by scanning the Gmail inbox."""
import email
import imaplib
from datetime import datetime, timedelta
from email.utils import parseaddr

import database
from settings import env

BATCH_SIZE = 100
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def is_waiting(row):
    return row["email_sent_status"] == "sent" and row["replied"] == "0"


def search_date(history):
    """Date of the oldest unanswered email, or 30 days back."""
    dates = [datetime.strptime(r["timestamp"], "%Y-%m-%d %H:%M:%S")
             for r in history if is_waiting(r)]
    oldest = min(dates) if dates else datetime.now() - timedelta(days=30)
    return f"{oldest.day:02d}-{MONTHS[oldest.month - 1]}-{oldest.year}"


def fetch_senders(since):
    senders = set()
    with imaplib.IMAP4_SSL("imap.gmail.com", 993) as inbox:
        inbox.login(env("GMAIL_EMAIL"), env("GMAIL_APP_PASSWORD").replace(" ", ""))
        inbox.select("INBOX", readonly=True)
        _, data = inbox.search(None, "SINCE", since)
        ids = data[0].split()

        for start in range(0, len(ids), BATCH_SIZE):
            batch = b",".join(ids[start:start + BATCH_SIZE]).decode()
            _, parts = inbox.fetch(batch, "(BODY.PEEK[HEADER.FIELDS (FROM)])")
            for part in parts:
                if isinstance(part, tuple):
                    header = email.message_from_bytes(part[1])
                    address = parseaddr(header.get("From", ""))[1]
                    senders.add(address.lower())
    return senders


def mark_replies(history, senders):
    count = 0
    for row in history:
        if is_waiting(row) and row["recruiter_email"].lower() in senders:
            row["replied"] = "1"
            count += 1
    return count


def check_replies():
    history = database.load_history()
    if not any(is_waiting(r) for r in history):
        print("No unanswered emails to check.")
        return 0

    senders = fetch_senders(search_date(history))
    count = mark_replies(history, senders)
    database.save_history(history)
    print(f"{count} new reply(s) found")
    return count
