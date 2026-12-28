"""Checks for the imported Winter 2027 pages: nothing private, nothing broken, nothing out of date.

Run: .venv/bin/python -m unittest discover -s tests

The leak checks compare the published files with the course folders ($TEACH_DIR, default ~/workspace/teach): by file
name, by SHA-256 of every instructor-only file (also inside zip files), and by the words of every solution, answer key,
quiz, rubric and note. Without the course folders those checks are skipped and say so; run them where the folders are.
"""
from collections import defaultdict
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import csv
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import tomllib
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FILES = json.loads((ROOT / "imports/winter2027.json").read_text(encoding="utf-8"))["files"]
VENDOR = json.loads((ROOT / "provenance.json").read_text(encoding="utf-8"))["vendor"]["files"]
PAGES = sorted(n for n, r in FILES.items() if r["kind"] == "page")             # pages made from this repo's templates
HTML = sorted(n for n in FILES if n.endswith(".html"))                         # the same, and pages copied from the courses
SITES = ("csi3610/2027-winter", "csi4130-5130/2027-winter")
TEACH = Path(os.environ.get("TEACH_DIR") or Path.home() / "workspace" / "teach")
WITH_COURSES = unittest.skipUnless((TEACH / "3610").is_dir() and (TEACH / "ai").is_dir(),
                                   f"course folders not found in {TEACH}: leak and date checks NOT run (set TEACH_DIR)")

# ---- what must never be published. Kept apart from FORBIDDEN in the importer on purpose: two lists, two chances.
PRIVATE_DIRS = ("ta_only", "instructor_only", "03_Quizzes", "_grading", "06_Grading", "grading", "grades", "quizzes", "quiz",
                "lecture-notes", "support", "internal", "ta", "messages", "feedback", ".src", "hidden", "hidden_tests")
# Announcements written for the students themselves; the project page quotes one.
FOR_STUDENTS = "/project-presentations/messages/"
PRIVATE_NAME = re.compile(r"solution|answer[_-]?key|answers?\.|rubric|questions_aiken|aiken|hidden.?test|\.sheet\.png$|^(notes|brief|script|narration|"
                          r"AGENTS|STATE|PLAN|CLAUDE|HANDOFF|TA_GUIDE)\.|_key\.", re.I)
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "_site", "_out"}
# Answers and questions that students must not see before the due date. Compared with everything on the site, minus the
# text that the student files of assignments and exams contain themselves (the questions).
ANSWERS = re.compile(r"solution|answer[_-]?key|questions_aiken|rubric|/ta_only/|/03_Quizzes/|/quizzes/|/instructor_only/|/_grading/|/\.src/|/04_Exams/[^/]+/source/", re.I)
STUDENT_TEXT = re.compile(r"/02_Assignments/[^/]+/student/|/04_Exams/[^/]+/student/|/ai/assignments/[^/]+/[^/]+\.(ipynb|py|pdf)$|/05_OptionalProject/|/ai/project/")
TEXT = {".md", ".txt", ".html", ".py", ".java", ".ipynb", ".tsv", ".csv", ".out", ".in", ".sh", ".json", ".diff", ".before", ".docx", ".pdf", ".pptx",
        ".js", ".css", ".vtt", ".srt", ".toml", ".svg"}
WORDS = 12                                                                     # a run of this many equal words counts as copied

PATTERNS = {
    "e-mail address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "meeting link": re.compile(r"(zoom\.us|teams\.microsoft\.com|meet\.google\.com|webex\.com)", re.I),
    "meeting passcode": re.compile(r"\bpasscode\s*[:=]|\bmeeting id\s*[:=]", re.I),
    "classroom": re.compile(r"\b(MSC|SFH|EC|DH|HHB|EH|OC|VBH|WH|ODH)[ -]?\d{3}\b"),
    "enrollment code": re.compile(r"\b[A-Z]{3,}CSI\d{4}[A-Za-z0-9]*\b"),
    "local path": re.compile(r"/Users/|/private/(tmp|var)|~/(workspace|projects|tools|ml)\b|/mnt/(home|scratch)|file:///(?!\.\.\.)"),
    "internal file": re.compile(r"\b(STATE|AGENTS|HANDOFF)\.md\b|\bta_only\b|\binstructor_only\b"),
}
# Reserved names for examples (RFC 2606): never a real person or machine.
RESERVED = re.compile(r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)*(?:example(?:\.(?:com|org|net|edu))?|test|invalid)\b", re.I)
BASE64 = re.compile(r"[A-Za-z0-9+/=_-]{240,}")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_private(path: str) -> bool:
    parts = path.split("/")
    return bool(set(parts[:-1]) & set(PRIVATE_DIRS)) or bool(PRIVATE_NAME.search(parts[-1])) or bool(re.search(r"/04_Exams/[^/]+/source/|/04_Exams/source/", "/" + path))


def pdf_text(data: bytes) -> str:
    tool = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
    if not Path(tool).exists(): raise unittest.SkipTest("pdftotext not installed (brew install poppler): PDF text NOT checked")
    return subprocess.run([tool, "-q", "-", "-"], input=data, capture_output=True, timeout=60, check=True).stdout.decode("utf-8", "replace")


def text_of(name: str, data: bytes) -> str:
    """The readable text of a file: tags and base64 removed, notebooks, PDF and Office files unpacked."""
    kind = Path(name).suffix.lower()
    if kind == ".pdf": return pdf_text(data)
    if kind in {".docx", ".pptx"}:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return " ".join(html.unescape(re.sub(r"<[^>]+>", " " if kind == ".pptx" else "", re.sub(r"</(w|a):p>", " ", z.read(n).decode("utf-8", "replace"))))
                            for n in z.namelist() if n.endswith(".xml") and re.search(r"slides/|notesSlides/|word/|docProps/", n))
    text = data.decode("utf-8", "replace")
    if kind == ".ipynb":
        cells = json.loads(text)["cells"]
        text = "\n".join("".join(c["source"]) for c in cells) + "\n" + "\n".join("".join(o.get("text", "")) for c in cells for o in c.get("outputs", []))
    text = BASE64.sub(" ", text)
    if kind in {".html", ".js", ".json", ".svg"}:
        text = text.replace("\\u003c", "<").replace("\\u003e", ">").replace("\\/", "/").replace('\\"', '"').replace("\\n", " ").replace("\\t", " ")
        text = html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>|<!--|-->", " ", text))
    return text


def shingles(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = set()
    for i in range(len(words) - WORDS + 1):
        run = words[i:i + WORDS]
        if len(set(run)) >= 7 and sum(w.isalpha() and len(w) > 2 for w in run) >= 5: out.add(" ".join(run))
    return out


@cache
def published() -> dict[str, bytes]:
    """Every imported file, and every file inside an imported zip ("a.zip!name")."""
    out = {}
    for name in FILES:
        data = out[name] = (DOCS / name).read_bytes()
        if name.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                out.update({f"{name}!{i.filename}": z.read(i) for i in z.infolist() if not i.is_dir()})
    return out


@cache
def published_text() -> dict[str, str]:
    return {n: text_of(n.split("!")[-1], d) for n, d in published().items() if Path(n).suffix.lower() in TEXT}


@cache
def course_files() -> tuple[list[str], list[str]]:
    """(instructor-only files, other files) of both courses, as paths relative to the course folders."""
    private, other = [], []
    for course in ("3610", "ai"):
        for path in (TEACH / course).rglob("*"):
            rel = path.relative_to(TEACH).as_posix()
            if path.is_file() and not SKIP_DIRS & set(rel.split("/")): (private if is_private(rel) else other).append(rel)
    return sorted(private), sorted(other)


def words_of(names) -> dict[str, set[str]]:
    return {n: shingles(text_of(n, (TEACH / n).read_bytes())) for n in names if Path(n).suffix.lower() in TEXT and (TEACH / n).stat().st_size < 6_000_000}


def kind_of(name: str) -> str:
    for kind, pattern in (("quiz", r"quiz|aiken"), ("exam", r"04_Exams"), ("assignment", r"assignments/"), ("state file", r"STATE\.md"), ("notes", "")):
        if re.search(pattern, name, re.I): return kind


def unexpected(found: dict[str, dict[str, int]]) -> list[tuple]:
    """Copied runs of words beyond the ones in REVIEWED."""
    out = []
    for name, owners in found.items():
        counts = defaultdict(int)
        for owner, n in owners.items(): counts[kind_of(owner)] += n
        for kind, n in counts.items():
            limit = max((m for (place, k), m in REVIEWED.items() if place in name and k == kind), default=0)
            if n > limit: out.append((name, kind, n, sorted(o for o in owners if kind_of(o) == kind)))
    return out


def copied(secret: dict[str, set[str]], allowed: set[str], site: dict[str, str]) -> dict[str, dict[str, int]]:
    """{published file: {secret file: runs}} for every run of words that only the secret file should have."""
    owner = {}
    for name, runs in secret.items():
        for run in runs - allowed: owner.setdefault(run, name)
    found = defaultdict(lambda: defaultdict(int))
    for name, text in site.items():
        for run in shingles(text) & owner.keys(): found[name][owner[run]] += 1
    return found


class Page(HTMLParser):
    def __init__(self, text: str):
        super().__init__(); self.links, self.loads, self.ids, self.h1 = [], [], set(), 0
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.h1 += tag == "h1"
        for key in ("id", "name"):
            if a.get(key): self.ids.add(a[key])
        if a.get("href"): (self.loads if tag == "link" else self.links).append(a["href"])
        for key in ("src", "poster", "data-src", "data-video", "srcset"):
            if a.get(key): self.loads.append(a[key])


@cache
def page(name: str) -> Page:
    return Page((DOCS / name).read_text(encoding="utf-8"))


class LeakTests(unittest.TestCase):
    """Never on the site: solutions, keys, rubrics, hidden tests, quizzes, instructor exams, notes, grades, names, rooms, links, paths."""

    def test_no_instructor_file_names(self):
        names = [n.replace("!", "/") for n in published()]
        self.assertEqual([n for n in names if is_private(n)], [])
        self.assertEqual([(n, r["from"]) for n, r in FILES.items() if is_private(r["from"]) and r["from"] != "tools/lib/presentation_tools.js"], [])

    def test_no_contact_details_rooms_links_or_paths(self):
        for name, text in published_text().items():
            raw = published()[name].decode("latin-1") if Path(name).suffix in {".html", ".js", ".css", ".ipynb"} else ""
            for label, pattern in PATTERNS.items():
                body = RESERVED.sub("", BASE64.sub(" ", raw or text))
                hits = {m.group(0) for m in pattern.finditer(body)} - ALLOWED.get(label, set())
                with self.subTest(file=name, what=label): self.assertEqual(sorted(hits)[:3], [])

    def test_no_local_paths_inside_binary_files(self):
        for name, data in published().items():
            with self.subTest(file=name): self.assertIsNone(re.search(rb"/Users/[a-z]+/|/private/tmp/|/mnt/home/", data))

    @WITH_COURSES
    def test_no_instructor_file_by_hash(self):
        private, _ = course_files()
        self.assertGreater(len(private), 500)
        hashes = {sha((TEACH / n).read_bytes()): n for n in private if (TEACH / n).stat().st_size > 40}
        self.assertEqual({n: hashes[sha(d)] for n, d in published().items() if sha(d) in hashes}, {})

    @WITH_COURSES
    def test_no_answers_by_content(self):
        private, other = course_files()
        answers = words_of(n for n in private if ANSWERS.search("/" + n))
        self.assertGreater(len(answers), 80)
        students = words_of(n for n in other if STUDENT_TEXT.search("/" + n))
        self.assertEqual(unexpected(copied(answers, set().union(*students.values()), published_text())), [])

    @WITH_COURSES
    def test_no_notes_or_internal_files_by_content(self):
        private, _ = course_files()
        notes = words_of(n for n in private if not ANSWERS.search("/" + n) and FOR_STUDENTS not in n)
        sources = {r["from"] for r in FILES.values()}
        student = [n for s in sources if (TEACH / s).exists()
                   for n in ([s] if (TEACH / s).is_file() else [p.relative_to(TEACH).as_posix() for p in (TEACH / s).rglob("*") if p.is_file()]) if not is_private(n)]
        self.assertEqual(unexpected(copied(notes, set().union(*words_of(student).values()), published_text())), [])

    @WITH_COURSES
    def test_no_staff_or_student_names(self):
        site = {n: " ".join(re.findall(r"[\w.@'-]+", t)).lower() for n, t in published_text().items()}
        private = set()
        for path in (TEACH / "3610/00_Syllabus/offering.toml", TEACH / "ai/editions/oakland/syllabus/offering.toml"):
            facts = path.read_text(encoding="utf-8")
            private |= set(re.findall(r"[\w.+-]+@[\w.-]+", facts))
            for key, value in re.findall(r'^\s*(\w*(?:ta|tas|assistant|room|zoom|link)\w*)\s*=\s*"([^"]+)"', facts, re.M | re.I):
                if re.fullmatch(r"(ta|tas|ta_name\w*|assistant\w*|room\w*)", key, re.I): private.add(value)
        students = set()
        for path in [*TEACH.glob("*/grades/**/*.csv"), *TEACH.glob("*/06_Grading/**/*.csv")]:
            for row in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig", errors="replace"))):
                keys = {k.lower().strip(): (v or "").strip() for k, v in row.items() if k and isinstance(v, str)}
                first, last = keys.get("first name", ""), keys.get("last name", keys.get("surname", ""))
                if first and last: students |= {f"{first} {last}", f"{last} {first}"}
                students |= {v for k, v in keys.items() if k in {"name", "student", "email", "email address", "username"} and len(v) > 5}
        self.assertTrue(private, "no staff names, e-mails or rooms found in offering.toml: check this test")
        needles = [(" ".join(re.findall(r"[\w.@'-]+", n)).lower(), kind) for kind, names in (("staff or room", private), ("student", students)) for n in names]
        # The message names the file and the kind only, never the person.
        found = sorted({(name, kind) for needle, kind in needles if len(needle) > 4 and "moodle" not in needle
                        for name, text in site.items() if re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", text)})
        self.assertEqual(found, [])

    @WITH_COURSES
    def test_these_checks_catch_a_planted_leak(self):
        private, other = course_files()
        for sample in ("A05_Huffman_Solutions.pdf", "x/ta_only/run.py", "a/notes.md", "03_Quizzes/q.txt", "a/x_solution.ipynb", "a/questions_aiken.txt",
                       "04_Exams/final/source/exam.py", "x/student/answer_key.html", "deck.sheet.png"):
            self.assertTrue(is_private(sample), sample)
        for sample in ("me@oakland.edu", "https://oakland.zoom.us/j/12", "EC 550", "/Users/me/x"):
            self.assertTrue(any(p.search(RESERVED.sub("", sample)) for p in PATTERNS.values()), sample)
        students = set().union(*words_of(n for n in other if STUDENT_TEXT.search("/" + n)).values())
        for suffix in ("_solution.ipynb", "questions_aiken.txt", "answer_key.html", "_Solutions.html"):
            name = next(n for n in private if n.endswith(suffix) and "archive" not in n)
            text = text_of(name, (TEACH / name).read_bytes())
            middle = " ".join(text.split()[len(text.split()) // 4: len(text.split()) // 4 * 3])
            with self.subTest(planted=suffix):
                self.assertTrue(unexpected(copied(words_of([name]), students, {"lectures/L17/slides.html": "Hello " + middle})), name)


class PracticeExamTests(unittest.TestCase):
    """The practice exams of CSI 3610 go online one week before each exam, not earlier (the owner, 2026-12-27)."""
    @WITH_COURSES
    def test_practice_exams_wait_for_their_day(self):
        text = (DOCS / SITES[0] / "study/index.html").read_text(encoding="utf-8")
        for key, exam in (("midterm", dt.date(2027, 2, 24)), ("final", dt.date(2027, 4, 26))):
            self.assertIn(f"{exam:%A, %B} {exam.day}", text, f"the {key} has moved: change this test and look at practice_from()")
            if dt.date.today() >= exam - dt.timedelta(days=7):
                continue
            papers = [p for p in (TEACH / "3610/04_Exams" / key / "student").glob("*") if "practice" in p.name.lower() and p.is_file()]
            self.assertTrue(papers)
            digests = {hashlib.sha256(p.read_bytes()).hexdigest() for p in papers}
            for path in DOCS.rglob("*"):
                if path.is_file():
                    self.assertFalse(f"{key}-practice" in path.name, f"{path} is online too early")
                    self.assertFalse(path.suffix in (".pdf", ".html") and hashlib.sha256(path.read_bytes()).hexdigest() in digests, f"{path} is online too early")


class SiteTests(unittest.TestCase):
    def test_every_imported_file_is_unchanged(self):
        on_disk = {p.relative_to(DOCS).as_posix() for s in SITES for p in (DOCS / s).rglob("*") if p.is_file()}
        self.assertEqual(on_disk, set(FILES), "run tools/import_winter2027.py")
        self.assertEqual([n for n, r in FILES.items() if sha((DOCS / n).read_bytes()) != r["sha256"]], [])

    def test_pages_are_noindex_and_have_one_title(self):
        for name in HTML:
            text = (DOCS / name).read_text(encoding="utf-8")
            with self.subTest(page=name):
                self.assertRegex(text, r'<meta name="robots" content="noindex')
                self.assertRegex(text, r"<title>[^<]+</title>")
                self.assertRegex(text, r'<meta name="viewport"')
                if name in PAGES: self.assertEqual(page(name).h1, 1)

    def test_links_work_from_the_web_and_from_a_folder(self):
        for name in HTML:
            for href in page(name).links + page(name).loads:
                parts = urlsplit(href)
                if parts.scheme in {"https", "http", "mailto", "data"}: continue             # plain links; loads: next test
                with self.subTest(page=name, href=href):
                    self.assertEqual((parts.scheme, parts.netloc), ("", ""))
                    self.assertFalse(parts.path.startswith("/"), "absolute path: fails without a server")
                    self.assertFalse(parts.path.endswith("/"), "a folder: opens a file list without a server")
                    target = Path(os.path.normpath((DOCS / name).parent / unquote(parts.path))) if parts.path else DOCS / name
                    self.assertTrue(target.is_file(), target)
                    self.assertTrue(target.is_relative_to(DOCS))
                    if parts.fragment and target.suffix == ".html" and name in PAGES:
                        self.assertIn(parts.fragment, page(target.relative_to(DOCS).as_posix()).ids)

    def test_nothing_loads_from_another_host(self):
        for name in HTML:
            text = BASE64.sub(" ", (DOCS / name).read_text(encoding="utf-8"))
            for call in ENGINE_CALLS: text = text.replace(call, "")
            with self.subTest(page=name):
                self.assertEqual([u for u in page(name).loads if re.match(r"(?i)\s*(https?:)?//", u)], [])
                self.assertIsNone(re.search(r"""url\(\s*["']?(?:https?:)?//|@import\s+["'](?:https?:)?//|\b(?:fetch|importScripts)\(|XMLHttpRequest\(|new WebSocket|sendBeacon\(|(?<![\w.])import\(\s*["']https?:""", text))
                self.assertIsNone(re.search(r"cdn\.|cdnjs|unpkg\.com|googleapis\.com|gstatic\.com", re.sub(r"<a\b[^>]*>", "", text) if name in PAGES else "".join(page(name).loads)))

    def test_vendored_libraries_are_the_recorded_ones(self):
        have = {p.relative_to(DOCS).as_posix() for p in (DOCS / "vendor").rglob("*") if p.is_file()}
        self.assertEqual(have, set(VENDOR))
        self.assertEqual([n for n, h in VENDOR.items() if sha((DOCS / n).read_bytes()) != h["published_sha256"]], [])

    def test_every_page_is_reached_from_its_course_home(self):
        for site in SITES:
            seen, queue = set(), [f"{site}/index.html"]
            while queue:
                name = queue.pop()
                if name in seen or name not in FILES: continue
                seen.add(name)
                if name.endswith(".html"):
                    queue += [os.path.normpath(Path(name).parent / unquote(urlsplit(h).path)) for h in page(name).links + page(name).loads if urlsplit(h).path]
            with self.subTest(site=site): self.assertEqual({n for n in FILES if n.startswith(site)} - seen, set())

    def test_every_film_and_picture_is_offered_on_a_slide(self):
        for site in SITES:
            root = DOCS / site
            pictures = {p.name for p in (root / "pictures").glob("*.html")} - {"index.html"}
            films = {p.name for p in (root / "videos").glob("*.html")} - {"index.html"}
            on_pages, on_slides = set(), {"Y": set(), "V": set()}
            for name in root.glob("lectures/*/index.html"): on_pages |= set(re.findall(r'href="[./]*/pictures/([\w-]+\.html)" data-stage', name.read_text(encoding="utf-8")))
            for name in root.glob("lectures/*/slides.html"):
                if m := re.search(r'data-tries="([^"]*)"', name.read_text(encoding="utf-8")):
                    for number, href, _, letter in json.loads(html.unescape(m[1])):
                        self.assertTrue((name.parent / href.split("?")[0]).resolve().is_file(), href)
                        on_slides[letter].add(href.split("?")[0].split("/")[-1])
            self.assertEqual(on_pages, pictures)
            self.assertEqual(on_slides["Y"], pictures, "every picture is offered on a slide")
            self.assertEqual(on_slides["V"], films, "every film is offered on a slide")

    def test_the_keys_of_films_and_pictures_are_free(self):
        """V switches captions of the read-aloud function in the AI viewer; Winter 2027 has no read-aloud slides."""
        for name in DOCS.glob("*/2027-winter/lectures/*/slides.html"):
            text = name.read_text(encoding="utf-8")
            if keymap := re.search(r"v\.keymap = \{(.*?)\};", text, re.S):
                used = set(re.findall(r"(?:^|[\s,])'?([a-z])'?: '", keymap[1]))
                self.assertIn("i", used)
            else:
                used = set(re.findall(r"case '([a-z])'", text))
                self.assertIn("g", used)
            self.assertFalse(used & {"y", "q"}, name)

    def test_size_limits_of_github_pages(self):
        sizes = {p: p.stat().st_size for p in DOCS.rglob("*") if p.is_file()}
        self.assertLess(sum(sizes.values()), 900_000_000)
        self.assertEqual([str(p) for p, n in sizes.items() if n > 50_000_000], [])


@WITH_COURSES
class ScheduleTests(unittest.TestCase):
    """The dates on the site against the Moodle date lists, which each course makes with its own program."""

    @staticmethod
    def rows(site: str, name="index.html") -> dict[str, str]:
        return {d: html.unescape(re.sub(r"<[^>]+>", " ", body)) for d, body in
                re.findall(r'<tr data-date="(\d{4}-\d\d-\d\d)">(.*?)</tr>', (DOCS / site / name).read_text(encoding="utf-8"), re.S)}

    @staticmethod
    def day(text: str) -> str:
        return dt.datetime.strptime(text.strip() + " 2027", "%a %b %d %Y").date().isoformat()

    def table(self, path: Path, first: str) -> list[list[str]]:
        rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("|")]
        return [r for r in rows if re.fullmatch(first, r[0])]

    def test_meeting_days_follow_the_calendar(self):
        for folder, site in (("3610/00_Syllabus", SITES[0]), ("ai/editions/oakland/syllabus", SITES[1])):
            facts = tomllib.loads((TEACH / folder / "offering.toml").read_text(encoding="utf-8"))
            off = [(b["from"], b["to"]) for b in facts["no_classes"]]
            day, expected = facts["first_day"], []
            while day <= facts["last_day"]:
                if day.strftime("%a") in facts["meeting_days"] and not any(a <= day <= b for a, b in off): expected.append(day.isoformat())
                day += dt.timedelta(1)
            exam = facts.get("final_date", facts.get("final_exam_date")).isoformat()
            self.assertEqual(list(self.rows(site))[-1], exam)
            dates = list(self.rows(site))[:-1]
            with self.subTest(site=site):
                self.assertEqual([d for d in dates if d in expected], dates, "a class on a day without class")
                self.assertGreaterEqual(len(dates), len(expected) - 1)            # the last day may belong to another day of the week
                self.assertEqual(dates, re.findall(r'<article data-date="(\d{4}-\d\d-\d\d)"', (DOCS / site / "index.html").read_text(encoding="utf-8"))[: len(dates)])
                plan = html.unescape((DOCS / site / "schedule/index.html").read_text(encoding="utf-8"))
                table = {self.day(d) for d in re.findall(r"\b(?:Mon|Tue|Wed|Thu) [A-Z][a-z][a-z] \d+\b", re.search(r"<tbody>.*?</tbody>", plan, re.S)[0])}
                self.assertEqual(set(dates) - table, set(), "a class is missing in the schedule page")

    def test_assignment_dates(self):
        for folder, site in (("3610/00_Syllabus/moodle_dates.md", SITES[0]), ("ai/editions/oakland/moodle/dates.md", SITES[1])):
            table, rows = self.table(TEACH / folder, r"A\d+"), self.rows(site)
            self.assertGreaterEqual(len(table), 7)
            pages = {re.search(r"<h1>Assignment (\d+)", t)[1]: html.unescape(re.sub(r"<[^>]+>", " ", t))
                     for n in PAGES if re.fullmatch(rf"{site}/assignments/[^/]+/index.html", n) for t in [(DOCS / n).read_text(encoding="utf-8")] if "<h1>Assignment" in t}
            self.assertEqual({k[1:] for k, *_ in table}, set(pages))
            for key, out, due, _ in table:
                number = key[1:]
                text = pages[number]
                with self.subTest(site=site, assignment=key):
                    for word, date in (("Out", out), ("Due", due)):
                        d = dt.date.fromisoformat(self.day(date))
                        self.assertRegex(text, rf"{word}\s+{d:%A}, {d:%B} {d.day}\b")
                        if d.isoformat() in rows: self.assertRegex(rows[d.isoformat()], rf"{word}:.*Assignment {number}\b")

    def test_quiz_days(self):
        for _, date, *_ in self.table(TEACH / "ai/editions/oakland/moodle/dates.md", r"quiz\d+"):
            with self.subTest(date=date): self.assertIn("Quiz", self.rows(SITES[1])[self.day(re.sub(r"\(.*", "", date))])


# Harmless matches, each looked at by hand on 2026-12-27. A larger number of equal runs fails again.
ALLOWED: dict[str, set[str]] = {}
REVIEWED = {
    # (part of the published path, what it resembles): largest number of equal runs of words
    ("lectures/adversarial-search/", "assignment"): 16,      # the lecture's own minimax and tic-tac-toe lines
    ("lectures/adversarial-search/", "notes"): 2,            # the first line of the lecture's MCTS function
    ("lectures/L07/knapsack_demo", "assignment"): 1,         # a CSS line
    ("lectures/L11/kruskal_demo", "assignment"): 6,          # the textbook union-find
    ("lectures/L17/reading_practice", "quiz"): 8,            # the definition of a reduction
    ("lectures/L17/", "exam"): 5,                            # the definitions of P, NP and the travelling salesman problem
    ("lectures/L18/worked_examples", "exam"): 2,             # the textbook 3-CNF to clique reduction
    ("lectures/probabilistic-reasoning/", "quiz"): 2,        # the numbers of the medical-test example
    ("lectures/agent-evaluation-safety/", "quiz"): 1,        # the definition of pass@k
    ("lectures/building-llms/", "quiz"): 1,                  # an example prompt
    ("schedule/index.html", "state file"): 2,                # the dates of the last week
    ("syllabus/index.html", "state file"): 2,
}
# Calls inside the slides engine: files next to the deck (captions, live reload, export), never another host.
ENGINE_CALLS = ("(vttCache[u] ||= fetch(u)", "const r = await fetch(S.srcUrl, ", "const r = await fetch(v.resolve(p))", "const r = await fetch(c, {")

if __name__ == "__main__":
    unittest.main()
