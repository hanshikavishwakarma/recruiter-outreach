"""Paths and environment settings shared by all modules."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SESSION_FILE = BASE_DIR / "session.json"
RECRUITERS_CSV = BASE_DIR / "recruiters.csv"
HISTORY_CSV = BASE_DIR / "email_sent_history.csv"
SCRATCH_DIR = BASE_DIR / "scratch"
REPORT_FILE = BASE_DIR / "analytics_report.html"


def env(name, default=""):
    return os.getenv(name, default).strip()


def now_text():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
