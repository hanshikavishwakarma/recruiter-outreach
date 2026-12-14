"""Outreach statistics and a dark themed HTML report."""

from html import escape

import pandas as pd

import database
from settings import REPORT_FILE, now_text

STYLE = """
body{background:#0f1117;color:#e6e6e6;font-family:Segoe UI,Arial,sans-serif;
margin:0;padding:32px;max-width:900px;margin:auto}
h1{margin-bottom:4px} .muted{color:#8b90a0}
.cards{display:flex;gap:16px;flex-wrap:wrap;margin:24px 0}
.card{background:#1a1d27;border-radius:12px;padding:18px 24px;min-width:130px}
.card b{display:block;font-size:30px;color:#7aa2ff}
table{width:100%;border-collapse:collapse;background:#1a1d27;margin-bottom:28px}
th,td{padding:10px 14px;border-bottom:1px solid #2a2e3b;text-align:left}
th{color:#8b90a0}
"""


def summarize(history):
    frame = pd.DataFrame(history, columns=database.HISTORY_FIELDS)
    sent = frame[frame["email_sent_status"] == "sent"]
    replies = int((sent["replied"] == "1").sum())
    totals = {
        "Emails sent": len(sent),
        "Failed": int((frame["email_sent_status"] == "failed").sum()),
        "Follow-ups": int(sent["followup_count"].astype(int).sum()),
        "Replies": replies,
        "Reply rate": f"{replies / len(sent):.0%}" if len(sent) else "0%",
    }

    per_candidate = []
    for name, group in sent.groupby("candidate"):
        replied = int((group["replied"] == "1").sum())
        per_candidate.append([name, len(group), replied,
                              f"{replied / len(group):.0%}"])

    per_day = sent.groupby(sent["timestamp"].str[:10]).size()
    daily = [[day, int(count)] for day, count in per_day.tail(14).items()]
    return totals, per_candidate, daily


def table(title, headers, rows):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>"
        for row in rows)
    return f"<h2>{title}</h2><table><tr>{head}</tr>{body}</table>"


def generate_report():
    totals, per_candidate, daily = summarize(database.load_history())
    cards = "".join(f"<div class='card'>{label}<b>{value}</b></div>"
                    for label, value in totals.items())
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Outreach Report</title><style>{STYLE}</style></head><body>
<h1>Outreach Report</h1><div class="muted">Generated {now_text()}</div>
<div class="cards">{cards}</div>
{table("By candidate", ["Candidate", "Sent", "Replies", "Reply rate"], per_candidate)}
{table("Last 14 sending days", ["Date", "Emails"], daily)}
</body></html>"""
    REPORT_FILE.write_text(html, encoding="utf-8")

    for label, value in totals.items():
        print(f"{label}: {value}")
    print(f"Report saved to {REPORT_FILE.name}")
