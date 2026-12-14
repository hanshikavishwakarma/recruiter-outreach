"""Example hook for a client whose resume uses its own section names.

To use it set "customizer": "jane_customizer" in client_config.CLIENTS.
"""

import resume_customizer

HEADINGS = {
    **resume_customizer.HEADINGS,
    "summary": ["about me", "professional summary", "summary"],
    "projects": ["key assignments", "projects", "professional experience"],
}


def customize(candidate, job_description):
    return resume_customizer.customize_resume(candidate, job_description, HEADINGS)
