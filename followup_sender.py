"""Send one threaded follow-up to recruiters who have not replied."""

import time
from datetime import date, datetime

import ai_client
import database
import gmail_sender
from client_config import CLIENTS
from settings import env, now_text

FALLBACK_PITCH = ("I am still very interested and believe my experience is a "
                  "good fit for this role.")


def is_due(row, days, today=None):
    if (row["email_sent_status"] != "sent" or row["replied"] != "0"
            or row["followup_count"] != "0" or not row["message_id"]):
        return False
    sent_on = datetime.strptime(row["timestamp"], "%Y-%m-%d %H:%M:%S").date()
    return ((today or date.today()) - sent_on).days == days


def value_proposition(skills, job_description):
    if not skills:
        return FALLBACK_PITCH
    prompt = (
        "Write 1-2 plain sentences for a follow-up email, saying how these "
        f"skills help with the job. Use only these skills: {skills}. "
        f"No greeting.\n\nJob:\n{job_description[:2000]}")
    # OpenRouter first for this short text, the others are backups
    providers = sorted(ai_client.PROVIDERS,
                       key=lambda item: item[0] != "OPENROUTER_API_KEY")
    return ai_client.generate(prompt, providers=providers) or FALLBACK_PITCH


def find_job_description(row):
    for recruiter in database.load_recruiters():
        if (recruiter["recruiter_email"] == row["recruiter_email"]
                and recruiter["role"] == row["role"]):
            return recruiter["job_description"]
    return ""


def build_followup(candidate, row, pdf_path):
    job = find_job_description(row)
    skills = gmail_sender.candidate_skills_in_jd(candidate, job)
    body = f"""Hi,

I am following up on my note about the {row['role']} role.
{value_proposition(skills, job)}

I have attached my resume again for convenience.

Regards,
{candidate['name']}
{candidate['phone']}
"""
    message = gmail_sender.build_message(
        candidate, row["recruiter_email"], f"Re: {row['subject']}", body, pdf_path)
    message["In-Reply-To"] = row["message_id"]
    message["References"] = row["message_id"]
    return message


def send_followups(days=None):
    days = days if days is not None else int(env("FOLLOWUP_DAYS", "7"))
    by_name = {c["name"]: c for c in CLIENTS.values()}
    history = database.load_history()
    due = [r for r in history if is_due(r, days) and r["candidate"] in by_name]
    print(f"{len(due)} follow-up(s) due")

    for row in due:
        candidate = by_name[row["candidate"]]
        try:
            pdf = gmail_sender.customize_resume(candidate, "")
            message = build_followup(candidate, row, pdf)
            with gmail_sender.connect() as server:
                server.send_message(message)
            row["followup_count"] = "1"
            row["last_followup_at"] = now_text()
            database.save_history(history)
            print(f"  Followed up with {row['recruiter_email']}")
        except Exception as error:
            print(f"  Failed for {row['recruiter_email']}: {error}")
        time.sleep(gmail_sender.DELAY_SECONDS)
