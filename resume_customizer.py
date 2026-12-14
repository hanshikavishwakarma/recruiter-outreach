"""Tailor a Word/PDF resume to a job description without losing its styling.

The AI only rephrases what is already in the resume. Any line that brings in a
technology the candidate never listed is thrown away.
"""

import json
import re
import subprocess
import time
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

import ai_client
from client_config import JD_KEYWORDS
from lock_util import word_lock
from settings import BASE_DIR, SCRATCH_DIR

HEADINGS = {
    "summary": ["professional summary", "summary", "profile summary", "profile"],
    "projects": ["projects", "project experience", "professional experience",
                 "work experience", "experience"],
    "skills": ["technical skills", "skills", "core skills", "technologies"],
    "other": ["education", "certifications", "achievements", "awards",
              "languages known", "personal details", "declaration"],
}


def find_keywords(text):
    found = []
    for word in JD_KEYWORDS:
        pattern = rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9+#])"
        if re.search(pattern, text, re.IGNORECASE):
            found.append(word)
    return found


def all_paragraphs(doc):
    """Body and table paragraphs in the order they appear in the document."""
    return [Paragraph(element, doc._body)
            for element in doc.element.body.iter(qn("w:p"))]


def heading_type(text, headings):
    clean = text.strip().rstrip(":").strip().lower()
    for section, names in headings.items():
        if clean in names:
            return section
    return None


def extract_sections(doc, headings=HEADINGS):
    sections = {"summary": [], "projects": [], "skills": []}
    current = None
    for paragraph in all_paragraphs(doc):
        found = heading_type(paragraph.text, headings)
        if found:
            current = found
        elif current in sections and paragraph.text.strip():
            # lines with links are left alone so the link is not broken
            if not paragraph._p.findall(qn("w:hyperlink")):
                sections[current].append(paragraph)
    return sections


def replace_text(paragraph, new_text):
    """Change paragraph text run by run so fonts, bold and colours stay."""
    runs = paragraph.runs
    if not runs:
        return
    position = 0
    index = 0
    # keep leading runs that did not change, such as a bold "Languages: " label
    while index < len(runs) - 1 and new_text.startswith(runs[index].text, position):
        position += len(runs[index].text)
        index += 1
    runs[index].text = new_text[position:]
    for run in runs[index + 1:]:
        run.text = ""


def parse_json(reply):
    start, end = reply.index("{"), reply.rindex("}")
    data = json.loads(reply[start:end + 1])
    keys = ["rewritten_summary", "rewritten_paragraphs", "rewritten_skills"]
    if not all(isinstance(data.get(key), list) for key in keys):
        raise ValueError("AI reply is missing required lists")
    return data


def build_prompt(sections, job_description, allowed):
    resume = {name: [p.text for p in items] for name, items in sections.items()}
    return f"""Tailor this resume to the job description.

Rules:
- Return only JSON with the keys rewritten_summary, rewritten_paragraphs
  (for "projects") and rewritten_skills.
- Each list must have the same number of items, in the same order, as the input.
- Keep company names, dates, job titles and numbers exactly as they are.
- Where truthful, mention these technologies 2-3 times per project: {", ".join(allowed)}
- Do not add any skill, tool or achievement that is not already in the resume.

RESUME:
{json.dumps(resume, indent=1)}

JOB DESCRIPTION:
{job_description[:4000]}"""


def apply_changes(sections, data, known_skills):
    pairs = [("summary", "rewritten_summary"),
             ("projects", "rewritten_paragraphs"),
             ("skills", "rewritten_skills")]
    for section, key in pairs:
        originals, rewritten = sections[section], data[key]
        if len(originals) != len(rewritten):
            print(f"  Skipping {section}: AI changed the number of lines")
            continue
        for paragraph, text in zip(originals, rewritten):
            if set(find_keywords(str(text))) - known_skills:
                continue  # AI added a skill the candidate does not have
            replace_text(paragraph, str(text))


def clean_layout(doc):
    for section in list(doc.sections)[1:]:
        section.start_type = WD_SECTION.CONTINUOUS

    previous_blank = False
    for paragraph in list(doc.paragraphs):
        element = paragraph._p
        has_content = paragraph.text.strip() or element.xpath(
            ".//w:drawing | .//w:br | .//w:sectPr | .//w:pict")
        if not has_content and previous_blank:
            element.getparent().remove(element)
        previous_blank = not has_content


def pdf_to_docx(source, target):
    from pdf2docx import Converter
    converter = Converter(str(source))
    converter.convert(str(target))
    converter.close()


def docx_to_pdf(source, target):
    from docx2pdf import convert
    with word_lock():
        try:
            convert(str(source), str(target))
        except Exception:
            # Word sometimes hangs in the background; close it and retry once
            subprocess.run(["taskkill", "/f", "/im", "winword.exe"],
                           capture_output=True, check=False)
            time.sleep(2)
            convert(str(source), str(target))


def find_resume(candidate):
    for path in candidate["resume_candidates"]:
        full_path = BASE_DIR / path
        if full_path.exists():
            return full_path
    raise FileNotFoundError(f"No resume found for {candidate['name']}")


def customize_resume(candidate, job_description, headings=HEADINGS):
    """Return the path of a tailored PDF. An empty job_description means no AI."""
    SCRATCH_DIR.mkdir(exist_ok=True)
    source = find_resume(candidate)
    stem = re.sub(r"[^A-Za-z0-9]+", "_", candidate["name"]).strip("_")
    base = SCRATCH_DIR / f"{stem}_{int(time.time())}"

    if source.suffix.lower() == ".pdf":
        if not job_description:
            return source
        converted = Path(f"{base}_source.docx")
        pdf_to_docx(source, converted)
        source = converted

    doc = Document(str(source))
    if job_description:
        sections = extract_sections(doc, headings)
        known_skills = set(find_keywords(
            "\n".join(p.text for p in all_paragraphs(doc))))
        allowed = [k for k in find_keywords(job_description) if k in known_skills]
        data = ai_client.generate(
            build_prompt(sections, job_description, allowed), parse_json)
        if data:
            apply_changes(sections, data, known_skills)
            clean_layout(doc)
        else:
            print("  AI unavailable, sending the original resume")

    docx_path, pdf_path = Path(f"{base}.docx"), Path(f"{base}.pdf")
    doc.save(str(docx_path))
    docx_to_pdf(docx_path, pdf_path)
    return pdf_path
