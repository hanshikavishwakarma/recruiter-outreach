# Recruitment and Outreach Automation

A command line tool that finds C2C job posts on LinkedIn, tailors a client's
resume to each one, emails the recruiter, follows up and tracks replies.

## Requirements
- Windows with Microsoft Word (used to create the PDF)
- Python 3.10+
- A Gmail account with an App Password

## Setup
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    playwright install chromium
    copy .env.example .env

Fill in `.env`, then run `python main.py`.
Choose option 1 to check the setup and option 2 to log in to LinkedIn.
Try **test** mode first: emails go only to your own inbox.

## Adding a client
1. Add the same key to `CANDIDATE_ROLES` and `CLIENTS` in `client_config.py`.
2. Put the resume in `clients/`.
3. If the resume uses unusual section names, copy `jane_customizer.py`.

The included `Jane Doe` profile and resume are sample data.

## Files
| File | Purpose |
|---|---|
| main.py | Menu and batch run |
| linkedin_login.py | Saves the browser session |
| linkedin_scraper.py | Search and filtering |
| resume_customizer.py | AI tailoring and PDF export |
| gmail_sender.py | Outreach emails |
| followup_sender.py | Threaded follow-ups |
| imap_reply_detector.py | Reply sync |
| analytics.py | HTML report |
| database.py | CSV storage |
| ai_client.py | Gemini, Groq, OpenRouter |

## Design notes
- The resume step only rephrases existing experience. Lines that add a skill
  the candidate does not have are rejected.
- Follow-ups go out exactly `FOLLOWUP_DAYS` after the first email, so run
  option 5 daily.
- LinkedIn's terms do not allow automated scraping and the account can be
  restricted. Use it at low volume with an account you are allowed to use.
- LinkedIn changes its page layout often. If nothing is found, update the
  selectors at the top of `linkedin_scraper.py`.

## Tests
    python -m unittest discover tests
