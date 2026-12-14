"""Write and send outreach emails through Gmail SMTP."""

import importlib
import smtplib
import ssl
import time
import unicodedata
from datetime import date
from email.message import EmailMessage
from email.utils import make_msgid

from pypdf import PdfReader

import database
import resume_customizer
from client_config import CANDIDATE_ROLES, CLIENTS
from settings import env, now_text

SMTP_HOST = "smtp.gmail.com"
DELAY_SECONDS = 3


def connect():
    """STARTTLS on 587, falling back to SSL on 465."""
    context = ssl.create_default_context()
    try:
        server = smtplib.SMTP(SMTP_HOST, 587, timeout=30)
        server.starttls(context=context)
    except (OSError, smtplib.SMTPException):
        server = smtplib.SMTP_SSL(SMTP_HOST, 465, context=context, timeout=30)
    server.login(env("GMAIL_EMAIL"), env("GMAIL_APP_PASSWORD").replace(" ", ""))
    return server


def to_ascii(text):
    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("ascii", "ignore").decode()


def build_hook(job_description, role):
    found = resume_customizer.find_keywords(job_description)
    # skip "Spring" when "Spring Boot" is already listed
    skills = [s for s in found
              if not any(other.startswith(f"{s} ") for other in found)][:3]
    if not skills:
        return f"My background lines up well with your {role} opening."
    if len(skills) == 1:
        listed = skills[0]
    else:
        listed = ", ".join(skills[:-1]) + " and " + skills[-1]
    return (f"My hands-on experience with {listed} maps directly to what "
            "you are looking for.")


def resume_text(candidate):
    path = resume_customizer.find_resume(candidate)
    if path.suffix.lower() == ".pdf":
        return "\n".join(page.extract_text() for page in PdfReader(path).pages)
    doc = resume_customizer.Document(str(path))
    return "\n".join(p.text for p in resume_customizer.all_paragraphs(doc))


def candidate_skills_in_jd(candidate, job_description):
    """Only mention JD skills that are really in the candidate's resume."""
    known = set(resume_customizer.find_keywords(resume_text(candidate)))
    return ", ".join(k for k in resume_customizer.find_keywords(job_description)
                     if k in known)


def build_body(candidate, recruiter):
    first_name = recruiter["recruiter_name"].split()[0] \
        if recruiter["recruiter_name"].strip() else "there"
    if first_name == "Recruiter":
        first_name = "there"
    hook = build_hook(
        candidate_skills_in_jd(candidate, recruiter["job_description"]),
        recruiter["role"])

    return f"""Hi {first_name},

I came across your post for a {recruiter['role']} role on C2C. {hook}

Experience: {candidate['experience']}
Location: {candidate['location']} (Relocation: {candidate['relocation']})
Work authorization: {candidate['work_auth']}
Availability: {candidate['availability']}

My resume is attached. Could we connect to discuss the role?

Regards,
{candidate['name']}
{candidate['phone']}
{candidate['linkedin']}
"""


def build_message(candidate, to_address, subject, body, pdf_path, test_mode=False):
    message = EmailMessage()
    message["From"] = env("GMAIL_EMAIL")
    message["To"] = to_address
    message["Subject"] = subject
    message["Message-ID"] = make_msgid()

    # never copy real people on a test email
    if not test_mode:
        copies = [a for a in (candidate["email"], candidate["lead_email"]) if a]
        if copies:
            message["Cc"] = ", ".join(copies)
        if env("ADMIN_EMAIL"):
            message["Bcc"] = env("ADMIN_EMAIL")

    message.set_content(body)
    name = to_ascii(candidate["name"]).replace(" ", "_") or "Candidate"
    message.add_attachment(
        pdf_path.read_bytes(), maintype="application", subtype="pdf",
        filename=f"{name}_Resume_{int(time.time())}.pdf")
    return message


def customize_resume(candidate, job_description):
    """Use the client's own customizer module when one is configured."""
    if candidate.get("customizer"):
        module = importlib.import_module(candidate["customizer"])
        return module.customize(candidate, job_description)
    return resume_customizer.customize_resume(candidate, job_description)


def pending_recruiters(candidate_key):
    candidate = CLIENTS[candidate_key]
    roles = CANDIDATE_ROLES[candidate_key]["search_roles"]
    history = database.load_history()
    pending, seen = [], set()

    for row in database.load_recruiters():
        email = row["recruiter_email"].lower()
        if (row["role"] in roles
                and row["email_sent_status"] != "mismatched_role"
                and email not in seen
                and not database.already_contacted(history, email, candidate["name"])):
            pending.append(row)
            seen.add(email)
    return pending


def sent_today():
    today = date.today().isoformat()
    return sum(1 for r in database.load_history()
               if r["email_sent_status"] == "sent"
               and r["timestamp"].startswith(today))


def record(candidate, recruiter, subject, message_id, status):
    history = database.load_history()
    history.append({
        **{k: recruiter[k] for k in
           ("recruiter_name", "recruiter_email", "role", "post_url")},
        "candidate": candidate["name"],
        "email_sent_status": status,
        "timestamp": now_text(),
        "subject": subject,
        "message_id": message_id,
        "followup_count": "0",
        "last_followup_at": "",
        "replied": "0",
    })
    database.save_history(history)

    rows = database.load_recruiters()
    for row in rows:
        if (row["recruiter_email"] == recruiter["recruiter_email"]
                and row["role"] == recruiter["role"]):
            row["email_sent_status"] = status
    database.save_recruiters(rows)


def send_outreach(candidate_key, limit, test_mode):
    """Send up to `limit` emails and return how many went out.

    In test mode every email goes to your own inbox and nothing is recorded.
    """
    candidate = CLIENTS[candidate_key]
    queue = pending_recruiters(candidate_key)[:max(limit, 0)]
    sent = 0

    for recruiter in queue:
        address = env("GMAIL_EMAIL") if test_mode else recruiter["recruiter_email"]
        subject = f"{recruiter['role']} (C2C) - {candidate['name']}"
        message_id = ""
        try:
            pdf = customize_resume(candidate, recruiter["job_description"])
            message = build_message(candidate, address, subject,
                                    build_body(candidate, recruiter), pdf, test_mode)
            message_id = message["Message-ID"]
            # a fresh connection each time: AI and Word can take long enough
            # for Gmail to drop an idle one
            with connect() as server:
                server.send_message(message)
            status = "sent"
            sent += 1
            print(f"  Sent to {address}")
        except Exception as error:
            status = "failed"
            print(f"  Failed for {address}: {error}")

        if not test_mode:
            record(candidate, recruiter, subject, message_id, status)
        time.sleep(DELAY_SECONDS)
    return sent
