"""Command line menu for the outreach pipeline."""

import platform

from rich.console import Console
from rich.table import Table

import analytics
import followup_sender
import gmail_sender
import imap_reply_detector
import linkedin_login
import linkedin_scraper
from client_config import CANDIDATE_ROLES, CLIENTS
from resume_customizer import find_resume
from settings import SESSION_FILE, env

console = Console()

MENU = """
[bold]Recruitment Outreach Automation[/bold]
 1. Check setup
 2. Set up LinkedIn login session
 3. Scrape recruiter posts
 4. Send outreach emails
 5. Send follow-ups
 6. Check replies
 7. Analytics report
 8. Full pipeline for all candidates
 0. Exit
"""


def candidate_problems(key):
    problems = []
    if key not in CANDIDATE_ROLES:
        problems.append("no entry in CANDIDATE_ROLES")
    try:
        find_resume(CLIENTS[key])
    except FileNotFoundError as error:
        problems.append(str(error))
    return problems


def check_setup():
    problems = [f"{name} missing in .env"
                for name in ("GMAIL_EMAIL", "GMAIL_APP_PASSWORD") if not env(name)]
    if not any(env(n) for n in
               ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY")):
        problems.append("No AI key set, resumes will not be customized")
    if not SESSION_FILE.exists():
        problems.append("LinkedIn session not created (option 2)")
    if platform.system() != "Windows":
        problems.append("PDF conversion needs Windows with Microsoft Word")
    for key in CLIENTS:
        problems += [f"{key}: {p}" for p in candidate_problems(key)]

    for problem in problems:
        console.print(f"[yellow]- {problem}[/yellow]")
    if not problems:
        console.print("[green]Setup looks good[/green]")


def choose_candidate():
    keys = list(CLIENTS)
    for number, key in enumerate(keys, 1):
        console.print(f" {number}. {CLIENTS[key]['name']}")
    choice = input("Candidate number: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(keys):
        return keys[int(choice) - 1]
    console.print("[red]Invalid choice[/red]")
    return None


def ask_send_settings():
    """Return (test_mode, daily_limit). Anything but 'live' means test."""
    test_mode = input("Mode (test/live) [test]: ").strip().lower() != "live"
    limit = input("Daily email limit [20]: ").strip()
    return test_mode, int(limit) if limit.isdigit() else 20


def show_pending(rows):
    table = Table("Recruiter", "Email", "Role")
    for row in rows:
        table.add_row(row["recruiter_name"], row["recruiter_email"], row["role"])
    console.print(table)


def confirmed():
    return input('Type "SEND" to start sending: ').strip() == "SEND"


def remaining(limit, test_mode):
    return limit if test_mode else limit - gmail_sender.sent_today()


def scrape():
    key = choose_candidate()
    if key:
        with linkedin_scraper.linkedin_page() as page:
            linkedin_scraper.scrape_candidate(page, key)


def send():
    key = choose_candidate()
    if not key:
        return
    pending = gmail_sender.pending_recruiters(key)
    if not pending:
        console.print("Nothing pending for this candidate.")
        return
    show_pending(pending)
    test_mode, limit = ask_send_settings()
    if confirmed():
        count = gmail_sender.send_outreach(key, remaining(limit, test_mode), test_mode)
        console.print(f"{count} email(s) sent")


def run_batch():
    test_mode, limit = ask_send_settings()
    console.print("Every candidate will be scraped and emailed.")
    if not confirmed():
        return

    left = remaining(limit, test_mode)
    with linkedin_scraper.linkedin_page() as page:
        for key in CLIENTS:
            console.rule(CLIENTS[key]["name"])
            problems = candidate_problems(key)
            if problems:
                console.print(f"Skipped: {', '.join(problems)}")
                continue
            try:
                linkedin_scraper.scrape_candidate(page, key)
                pending = gmail_sender.pending_recruiters(key)
                console.print(f"{len(pending)} pending")
                # keep the browser work in this loop, sending needs no page
                left -= gmail_sender.send_outreach(key, left, test_mode)
            except Exception as error:
                console.print(f"[red]{key} failed: {error}[/red]")


def follow_up():
    # check the inbox first so people who replied are not chased
    imap_reply_detector.check_replies()
    if input('Type "SEND" to send due follow-ups: ').strip() == "SEND":
        followup_sender.send_followups()


ACTIONS = {
    "1": check_setup,
    "2": linkedin_login.login,
    "3": scrape,
    "4": send,
    "5": follow_up,
    "6": imap_reply_detector.check_replies,
    "7": analytics.generate_report,
    "8": run_batch,
}


def main():
    while True:
        console.print(MENU)
        choice = input("Choose: ").strip()
        if choice == "0":
            break
        action = ACTIONS.get(choice)
        if not action:
            console.print("[red]Unknown option[/red]")
            continue
        try:
            action()
        except KeyboardInterrupt:
            console.print("\nCancelled")
        except Exception as error:
            console.print(f"[red]Error: {error}[/red]")


if __name__ == "__main__":
    main()
