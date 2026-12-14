"""File based lock so only one process drives MS Word at a time."""

import os
import time
from contextlib import contextmanager

from settings import SCRATCH_DIR

LOCK_FILE = SCRATCH_DIR / "word.lock"
STALE_SECONDS = 300


@contextmanager
def word_lock(timeout=180):
    SCRATCH_DIR.mkdir(exist_ok=True)
    deadline = time.time() + timeout

    while True:
        try:
            handle = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            # remove a lock left behind by a crashed run
            try:
                if time.time() - os.path.getmtime(LOCK_FILE) > STALE_SECONDS:
                    os.remove(LOCK_FILE)
                    continue
            except FileNotFoundError:
                continue
            if time.time() > deadline:
                raise TimeoutError("Timed out waiting for the Word lock")
            time.sleep(1)

    try:
        yield
    finally:
        os.close(handle)
        os.remove(LOCK_FILE)
