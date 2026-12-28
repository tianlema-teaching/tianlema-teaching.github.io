"""Build the Winter 2027 course pages (CSI 3610 and CSI 4130/5130) from the course folders.

    .venv/bin/python tools/import_winter2027.py && .venv/bin/python tools/build.py

Everything under docs/csi3610/2027-winter/ and docs/csi4130-5130/2027-winter/ is made by this script and must not be
edited by hand: correct the course folder (its schedule, slides, assignments, videos) and run the two commands again.
Meetings and dates come from the two offering.toml files and the courses' own schedule code, never from here.
The course folders are only read. Their place is $TEACH_DIR, by default workspace/teach in the home folder.

What must never be published is listed in FORBIDDEN (instructor-only names) and checked again, by content, in
tests/test_winter2027.py. imports/winter2027.json records every imported file, its source and its SHA-256.
"""
from dataclasses import dataclass, field
from pathlib import Path
import ast
import datetime as dt
import hashlib
import html
import importlib.util
import io
import json
import os
import posixpath
import re
import sys
import tomllib
import zipfile

from markdown_it import MarkdownIt

sys.dont_write_bytecode = True          # the course folders stay as they are
ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MANIFEST = ROOT / "imports" / "winter2027.json"
TEACH = Path(os.environ.get("TEACH_DIR") or Path.home() / "workspace" / "teach")
TERM, TERM_NAME = "2027-winter", "Winter 2027"
PPTX_LIMIT_MB = 10                      # a deck's PowerPoint file is offered up to this size

# Instructor-only by name: never copied. Paths are relative to the teach folder.
FORBIDDEN = re.compile(
    r"(^|/)(ta_only|instructor_only|03_Quizzes|_grading|06_Grading|grading|grades|quizzes|lecture-notes|support|internal|ta"
    r"|moodle|upload|messages|feedback|\.src|_site|build|tools)(/|$)"
    r"|(^|/)04_Exams/[^/]+/source(/|$)"
    r"|solution|answer[_-]?key|questions_aiken|rubric|\.sheet\.png$"
    r"|(^|/)(notes|brief|AGENTS|STATE|PLAN|CLAUDE|HANDOFF|README)\.md$", re.I)
ALLOWED_TOOLS = {"tools/lib/presentation_tools.js"}      # the one shared script that the student pages use

EMAIL = re.compile(r",? ?\(?[\w.+-]+@[\w.-]+\w\)?")
MD = MarkdownIt("commonmark", {"html": False}).enable("table")
esc = html.escape

VENDOR = {"mathjax": "vendor/mathjax-3.2.2/tex-svg.js", "autorender": "vendor/katex-auto-render-0.16.11/auto-render.min.js",
          "hljs": "vendor/highlightjs-11.9.0/highlight.min.js", "hljscss": "vendor/highlightjs-11.9.0/github.min.css",
          "tw3": "vendor/tailwind-3.4.17/tailwind.js", "tw4": "vendor/tailwind-browser-4.3.5/browser.js",
          "fa": "vendor/fontawesome-6.4.0/css/all.min.css"}


def stop(message):
    raise SystemExit(f"import stopped: {message}")


def need(ok, message):
    if not ok:
        stop(message)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TODAY = dt.date.fromisoformat(os.environ.get("SITE_DATE") or dt.date.today().isoformat())  # SITE_DATE=2027-02-17 tries a later day


def day(d: dt.date) -> str:
    return f"{d:%a %b} {d.day}"


def long_day(d: dt.date) -> str:
    return f"{d:%A, %B} {d.day}"


def inline(text: str) -> str:
    return MD.renderInline(text)


def markdown(text: str, down: int = 0) -> str:
    """Markdown to HTML; headings go `down` levels; wide tables scroll inside their own box; headings get anchors."""
    out = MD.render(text)
    out = re.sub(r"<(/?)h([1-5])>", lambda m: f"<{m[1]}h{int(m[2]) + down}>", out)
    out = re.sub(r"<h([23])>(.*?)</h\1>", lambda m: f'<h{m[1]} id="{slug(m[2])}">{m[2]}</h{m[1]}>', out)
    return out.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>|&\w+;", "", text).lower()).strip("-")


def split_front(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    need(m, "a Markdown file has no title block")
    meta = {k.strip(): v.strip().strip('"') for k, _, v in (line.partition(":") for line in m[1].splitlines())}
    return meta, text[m.end():]


def table_rows(text: str, first: str) -> list[list[str]]:
    """The cells of the Markdown table whose header starts with `first`."""
    lines = text.splitlines()
    at = next((i for i, l in enumerate(lines) if l.startswith(f"| {first} |")), None)
    need(at is not None, f"no table that starts with '{first}'")
    rows = []
    for line in lines[at + 2:]:
        if not line.startswith("|"):
            break
        rows.append([c.strip() for c in line.rstrip().split("|")[1:-1]])
    return rows


# ---------------------------------------------------------------- the files of the site

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{title} | {code}, {term}</title>
<link rel="icon" href="^/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="^/style.css">
<link rel="stylesheet" href="^/course.css">
{head}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site">
<a class="brand" href="~/index.html">{code}</a>
<span class="term">{term}</span>
<nav aria-label="Course">{nav}</nav>
</header>
<main id="main">
{crumb}<h1>{title}</h1>
{body}
</main>
<footer class="site">
<p>Draft course material. The instructor's own site, not an official Oakland University site. Enrolled students: Moodle is authoritative. <a href="^/index.html">All courses</a></p>
</footer>
<script src="^/course.js"></script>
</body>
</html>
"""

BACKBAR = ('<nav class="course-back" aria-label="Course"><style>.course-back{{max-width:900px;margin:0 auto;padding:10px 4px;font:16px/1.4 system-ui,sans-serif;'
           'text-align:left}}.course-back a{{color:#9a3412;font-weight:600}}@media print{{.course-back{{display:none}}}}</style>'
           '<a href="{href}" data-back>&lsaquo; {label}</a></nav>')


# Small slips in the course folder that only this copy corrects; an entry does nothing once the course file is corrected.
FIXES = {"3610/01_Lectures/L03/binary_search_invariant.html":      # a resize in the first 50 ms finds no pointers yet
         ("window.addEventListener('resize', updateVisuals);", "setTimeout(() => window.addEventListener('resize', updateVisuals), 60);")}


class Site:
    """Collects every file in memory; nothing is written until all checks have passed."""

    def __init__(self):
        self.files, self.records = {}, {}

    def put(self, name: str, data: bytes | str, source: str, kind: str):
        need(name not in self.files, f"{name} made twice")
        data = data.encode("utf-8") if isinstance(data, str) else data
        self.files[name] = data
        self.records[name] = {"kind": kind, "from": source, "sha256": sha(data)}

    @staticmethod
    def source(path: Path) -> str:
        rel = path.relative_to(TEACH).as_posix()
        need(rel in ALLOWED_TOOLS or not FORBIDDEN.search(rel), f"{rel} is instructor-only")
        need(path.is_file(), f"{rel} is missing")
        return rel

    def file(self, name: str, path: Path):
        self.put(name, path.read_bytes(), self.source(path), "file")

    def copy(self, name: str, path: Path, back: str = "", label: str = "", deck: str = "", tries=(), edit=lambda t: t):
        """A page of the course folder: local libraries, a way back, and otherwise unchanged."""
        source = self.source(path)
        up = "../" * name.count("/")
        text = localize(edit(path.read_text(encoding="utf-8").replace(*FIXES.get(source, ("\0", "")))), up, source)
        if label:
            text, n = re.subn(r"(<body[^>]*>)", lambda m: m[1] + BACKBAR.format(href=back, label=esc(label)), text, count=1)
            need(n == 1, f"{source}: no <body>")
        script = f'<script src="{up}course-page.js" data-back="{back or "index.html"}"' + (f' data-deck="{deck}"' if deck else "") + (f' data-tries="{html.escape(json.dumps(tries, ensure_ascii=False))}"' if tries else "") + "></script>\n"
        at = text.lower().rfind("</body>")
        need(at > 0, f"{source}: no </body>")
        self.put(name, text[:at] + script + text[at:], source, "copy")


def add_back(data: bytes, more: bytes = b"") -> bytes:
    """A film or picture: no search engines, and the key Q goes back. The rest of the file stays as it was built."""
    if b'name="robots"' not in data:
        data = re.sub(rb"(<head[^>]*>)", rb'\1<meta name="robots" content="noindex, nofollow">', data, count=1)
    at = data.rfind(b"</body>")
    need(at > 0, "a film or picture without </body>")
    return data[:at] + b'<script src="../../../course-page.js" data-back="index.html"' + more + b"></script>\n" + data[at:]


def localize(text: str, up: str, source: str) -> str:
    """Every library from this site instead of another host; no search engines."""
    swaps = [(r"https://cdn\.jsdelivr\.net/npm/mathjax@3/es5/tex-(?:mml-chtml|chtml|svg)\.js", "mathjax"),
             (r"https://cdn\.tailwindcss\.com(?=[\"'])", "tw3"), (r"https://cdn\.jsdelivr\.net/npm/@tailwindcss/browser@4(?=[\"'])", "tw4"),
             (r"https://cdnjs\.cloudflare\.com/ajax/libs/font-awesome/6\.4\.0/css/all\.min\.css", "fa")]
    for pattern, lib in swaps:
        text = re.sub(pattern, up + VENDOR[lib], text)
    text = re.sub(r"[ \t]*<link[^>]+https://fonts\.(?:googleapis|gstatic)\.com[^>]*>\n?", "", text)      # system fonts instead
    text = re.sub(r"@import\s+url\(\s*['\"]?https://fonts\.googleapis\.com[^)]*\)\s*;?", "", text)
    text = text.replace("https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/", up + "katex/")                # the AI decks
    text = text.replace("../../../tools/lib/presentation_tools.js", "../../assets/presentation_tools.js")
    if 'name="robots"' not in text:
        text, n = re.subn(r"(<head[^>]*>)", r'\1<meta name="robots" content="noindex, nofollow">', text, count=1, flags=re.I)
        need(n == 1, f"{source}: no <head>")
    if 'name="viewport"' not in text:                       # without it a phone shows the page tiny
        text = re.sub(r"(<head[^>]*>)", r'\1<meta name="viewport" content="width=device-width, initial-scale=1">', text, count=1, flags=re.I)
    left = re.search(r"""<(?:script|link|img|iframe)[^>]+(?:src|href)=["'](?:https?:)?//(?!www\.youtube|player\.vimeo)[^"']+""", text)
    need(not left, f"{source}: still loads {left and left[0][:120]}")
    return text


# ---------------------------------------------------------------- course model

@dataclass
class Video:
    key: str
    title: str
    summary: str
    seconds: int
    page: str                # file name under videos/
    poster: str
    captions: str = ""
    slides: list = field(default_factory=list)           # titles of the slides that offer it


@dataclass
class Picture:               # an interactive picture
    title: str
    summary: str
    page: str                # file name under pictures/
    poster: str
    slides: list             # titles of the slides that offer it
    home: bool = True        # False in a second lecture that offers it too


@dataclass
class Work:                  # one assignment
    id: str                  # A5, as in the schedule
    folder: str              # a05 -> assignments/a05/
    name: str
    out: dt.date | None = None
    due: dt.date | None = None
    lessons: list = field(default_factory=list)          # keys

    @property
    def label(self):
        return f"Assignment {self.id[1:]}" if re.fullmatch(r"A\d+", self.id) else self.name

    @property
    def href(self):
        return f"~/assignments/{self.folder}/index.html"


@dataclass
class Lesson:                # one lecture (3610) or module (AI)
    key: str                 # folder name; also the key of its videos
    title: str
    label: str = ""          # "Lecture 5"
    note: str = ""           # "optional reading", "extra lecture"
    meetings: list = field(default_factory=list)
    pages: list = field(default_factory=list)            # (href, label) of the study pages, in order
    demos: list = field(default_factory=list)            # (href, label)
    handout: str = ""
    files: list = field(default_factory=list)            # (href, label, size)
    count: int = 0           # slides

    @property
    def home(self):
        return f"~/lectures/{self.key}/index.html"

    @property
    def deck(self):
        return f"~/lectures/{self.key}/slides.html"


@dataclass
class Meeting:
    n: int
    date: dt.date
    topic: str               # HTML
    lesson: Lesson | None = None
    part: str = ""
    reading: str = ""
    out: list = field(default_factory=list)              # HTML
    due: list = field(default_factory=list)              # HTML
    notes: list = field(default_factory=list)            # HTML
    main: tuple | None = None                            # (href, label) when the meeting has no slides
    links: list = field(default_factory=list)            # (href, label)
    optional: list = field(default_factory=list)         # lessons


class Course:
    def __init__(self, site, folder, code, name, src, nav):
        self.site, self.folder, self.code, self.name, self.src, self.nav = site, folder, code, name, src, nav
        self.root = f"{folder}/{TERM}"
        self.lessons, self.works, self.meetings, self.breaks, self.last_cards = {}, {}, [], [], []
        self.videos, self.pictures = {}, {}
        self.banned = set()                              # room, addresses, names that must not appear

    # -------- pages
    def page(self, name, title, body, source, active="", crumb="", head=""):
        nav = "".join(f'<a href="~/{href}"{" aria-current=\"page\"" if href == active else ""}>{label}</a>' for href, label in self.nav)
        text = PAGE.format(title=title, code=self.code, term=TERM_NAME, nav=nav, body=body, head=head,
                           crumb=f'<p class="crumb">{crumb}</p>\n' if crumb else "")
        full = f"{self.root}/{name}"
        up = "../" * full.count("/")
        home = "../" * name.count("/")
        text = text.replace('"^/', '"' + up).replace('"~/', '"' + home)
        flat = re.sub(r"<[^>]+>|\s+", " ", html.unescape(text))
        for word in self.banned:
            need(word.lower() not in flat.lower(), f"{full} contains a room, name or address that stays on Moodle")
        need("{{" not in text and not re.search(r"\w@\w+\.\w", flat), f"{full} has an open value or an e-mail address")
        self.site.put(full, text, source, "page")

    def start(self, lesson, big=False, text="Start slides"):
        name = esc((lesson.label + ": " if lesson.label else "") + lesson.title)
        return f'<a class="btn primary{" big" if big else ""}" href="{lesson.deck}" data-stage="full" data-name="{name}">{text}</a>'

    def resume(self, lesson, big=False):
        return f'<a class="btn quiet{" big" if big else ""}" href="{lesson.deck}" data-stage="full" data-resume="{self.folder}/{lesson.key}" hidden>Continue</a>'

    def study_links(self, lesson):
        links = [(lesson.home, "Lecture page")]
        if self.videos.get(lesson.key):
            n = len(self.videos[lesson.key])
            links.append((lesson.home + "#videos", f"{n} video{'s' if n > 1 else ''}"))
        if self.pictures.get(lesson.key):
            links.append(self.picture_link(lesson))
        return links + lesson.pages

    def picture_link(self, lesson):
        n = len(self.pictures[lesson.key])
        return lesson.home + "#pictures", f"{n} interactive picture{'s' if n > 1 else ''}"

    # -------- the page he opens in class
    def home(self, title, sub, source):
        cards = []
        time = re.search(r"\d.*$", self.off["meetings"])[0]
        for m in self.meetings:
            if m.lesson:
                buttons = self.start(m.lesson, big=True) + " " + self.resume(m.lesson, big=True)
                links = self.study_links(m.lesson)
            else:
                buttons = f'<a class="btn primary big" href="{m.main[0]}">{m.main[1]}</a>'
                links = []
            links = links + m.links
            head = f"{m.lesson.label}. " if m.lesson and m.lesson.label else ""
            lines = [f'<p class="when"><strong>Class {m.n}</strong> {long_day(m.date)}, {time}</p>', f"<h2>{head}{m.topic}</h2>"]
            if m.part:
                lines.append(f'<p class="sub">{m.part}</p>')
            lines.append(f'<p class="row">{buttons}</p>')
            if links:
                lines.append('<p class="links">' + " &middot; ".join(f'<a href="{h}">{l}</a>' for h, l in links) + "</p>")
            if m.due:
                lines.append(f'<p class="due"><span class="due-word">Due at 11:59 pm:</span> {"; ".join(m.due)}</p>')
            if m.out:
                lines.append(f'<p class="due"><span class="due-word">Out today:</span> {"; ".join(m.out)}</p>')
            if m.notes:
                lines.append(f'<p class="due">{"; ".join(m.notes)}</p>')
            cards.append((m.date.isoformat(), "\n".join(lines)))
        cards += self.last_cards
        shown = "\n".join(f'<article data-date="{d}"{"" if i == 0 else " hidden"}>\n{c}\n</article>' for i, (d, c) in enumerate(cards))
        body = (f'<p class="sub">{sub}</p>\n<section class="next" id="next" aria-label="Next class">\n{shown}\n'
                '<p class="steps row" hidden><button type="button" class="btn quiet">&lsaquo; Earlier class</button> '
                '<button type="button" class="btn quiet">Later class &rsaquo;</button></p>\n</section>\n'
                f'<h2 id="all">All classes</h2>\n{self.schedule_table()}')
        self.page("index.html", title, body, source, active="index.html")

    def schedule_table(self):
        videos = any(self.videos.values()) or any(self.pictures.values())
        rows, prev = [], None
        for m in self.meetings:
            for r in self.off["no_classes"]:
                if prev and prev < r["from"] <= m.date:
                    span = day(r["from"]) if r["from"] == r["to"] else f"{day(r['from'])} &ndash; {day(r['to'])}"
                    rows.append(f'<tr class="break"><td class="n"></td><td class="d">{span}</td><td colspan="{5 if videos else 4}">No class: {esc(r["name"])}</td></tr>')
            topic = (f"{m.lesson.label}. " if m.lesson and m.lesson.label else "") + m.topic
            if m.part:
                topic += f' <span class="part">{m.part}</span>'
            if m.optional:
                topic += ' <span class="part">Optional reading: ' + ", ".join(f'<a href="{o.home}">{esc(o.title)}</a>' for o in m.optional) + "</span>"
            slides = self.start(m.lesson, text="Slides") if m.lesson else ""
            links = ([(m.lesson.home, "Lecture page")] + m.lesson.pages if m.lesson else [m.main]) + m.links
            films = self.videos.get(m.lesson.key, []) if m.lesson else []
            cell = f'<a href="{m.lesson.home}#videos">{len(films)} video{"s" if len(films) > 1 else ""}</a>' if films else ""
            if m.lesson and self.pictures.get(m.lesson.key):
                n = len(self.pictures[m.lesson.key])
                cell += ("<br>" if cell else "") + f'<a href="{m.lesson.home}#pictures">{n} picture{"s" if n > 1 else ""}</a>'
            todo = ([f'<div><span class="due-word">Due:</span> {x}</div>' for x in m.due] + [f"<div>Out: {x}</div>" for x in m.out]
                    + [f"<div>{x}</div>" for x in m.notes])
            rows.append(f'<tr data-date="{m.date.isoformat()}"><td class="n">{m.n}</td><td class="d">{day(m.date)}</td><td class="t">{topic}</td><td>{slides}</td>'
                        + (f"<td class=\"v\">{cell}</td>" if videos else "")
                        + f'<td class="l">{" &middot; ".join(f"<a href=\"{h}\">{l}</a>" for h, l in links)}</td><td class="o">{"".join(todo)}</td></tr>')
            prev = m.date
        for d, topic, links in self.end_rows:
            rows.append(f'<tr data-date="{d.isoformat()}"><td class="n"></td><td class="d">{day(d)}</td><td class="t">{topic}</td><td></td>'
                        + ("<td></td>" if videos else "") + f'<td class="l">{" &middot; ".join(f"<a href=\"{h}\">{l}</a>" for h, l in links)}</td><td class="o"></td></tr>')
        return ('<div class="table-wrap"><table class="schedule"><thead><tr><th>#</th><th>Date</th><th>Topic</th><th>Slides</th>'
                + ("<th>Watch and try</th>" if videos else "") + "<th>Pages</th><th>Out and due</th></tr></thead><tbody>\n" + "\n".join(rows) + "\n</tbody></table></div>")

    # -------- lectures
    def lesson_pages(self, order, source):
        for i, lesson in enumerate(order):
            when = [f"{day(m.date)}: {m.topic}" + (f" ({m.part})" if m.part and m.part not in FIRST_SECOND else "") for m in lesson.meetings]
            facts = []
            if when:
                facts.append(("Class" if len(when) == 1 else "Classes", "<br>".join(when)))
            if lesson.note:
                facts.append(("Kind", lesson.note))
            reading = [m.reading for m in lesson.meetings if m.reading]
            if reading:
                facts.append(("Reading", self.reading_text(reading)))
            works = [w for w in self.works.values() if lesson.key in w.lessons]
            if works:
                facts.append(("Assignment" if len(works) == 1 else "Assignments", "<br>".join(f'<a href="{w.href}">{w.label}: {w.name}</a>'
                                                                                              + (f", due {day(w.due)}" if w.due else ", not graded") for w in works)))
            body = '<dl class="facts">' + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in facts) + "</dl>\n" if facts else ""
            buttons = [self.start(lesson, big=True), self.resume(lesson, big=True)]
            if lesson.handout:
                buttons.append(f'<a class="btn" href="{lesson.handout}">{self.handout_label}</a>')
            body += f'<p class="row">{" ".join(buttons)}</p>\n<p class="small">{lesson.count} slides. In the slides, press <strong>Q</strong> to come back to this page and <strong>F</strong> for full screen.</p>\n'
            if self.videos.get(lesson.key):
                body += f'<h2 id="videos">Short videos</h2>\n{self.video_list(lesson.key)}\n'
            if self.pictures.get(lesson.key):
                body += ('<h2 id="pictures">Interactive pictures</h2>\n<p>Step through them, use your own numbers, and guess before you look. Press <strong>Q</strong> to come back.</p>\n'
                         f'{self.picture_list(lesson.key)}\n')
            if lesson.demos:
                body += f"<h2>{'More demos' if self.pictures.get(lesson.key) else 'Interactive demos'}</h2>\n<ul>" + "".join(f'<li><a href="{h}" data-stage="full">{esc(l)}</a></li>' for h, l in lesson.demos) + "</ul>\n"
            if lesson.pages:
                body += "<h2>Practice</h2>\n<ul>" + "".join(f'<li><a href="{h}">{l}</a>{": " + self.about[l] if l in self.about else ""}</li>' for h, l in lesson.pages) + "</ul>\n"
            if lesson.files:
                body += "<h2>Files</h2>\n<ul>" + "".join(f'<li><a href="{h}" download>{l}</a> ({size})</li>' for h, l, size in lesson.files) + "</ul>\n"
            before = f'<a href="{order[i - 1].home}">&lsaquo; {self.short_name(order[i - 1])}</a>' if i else "<span></span>"
            after = f'<a href="{order[i + 1].home}">{self.short_name(order[i + 1])} &rsaquo;</a>' if i + 1 < len(order) else "<span></span>"
            body += f'<nav class="pager" aria-label="Lectures">{before}{after}</nav>'
            title = esc((lesson.label + ": " if lesson.label else "") + lesson.title)
            self.page(f"lectures/{lesson.key}/index.html", title, body, source, active="lectures/index.html",
                      crumb='<a href="~/index.html">All classes</a> &rsaquo; <a href="~/lectures/index.html">Lectures</a>')

    def short_name(self, lesson):
        return esc((lesson.label + ": " if lesson.label else "") + lesson.title)

    def lesson_index(self, groups, source, intro):
        body = f"<p>{intro}</p>\n"
        for heading, lessons in groups:
            if heading:
                body += f"<h2>{heading}</h2>\n"
            body += '<div class="table-wrap"><table class="schedule"><thead><tr><th>Lecture</th><th>Class</th><th>Slides</th><th>Pages</th></tr></thead><tbody>\n'
            for x in lessons:
                dates = ", ".join(day(m.date) for m in x.meetings)
                links = [(h, l) for h, l in self.study_links(x)[1:]] + ([(x.handout, self.handout_label)] if x.handout else [])
                if x.demos:
                    links.append((x.home, f"{len(x.demos)} demo{'s' if len(x.demos) > 1 else ''}"))
                body += (f'<tr><td class="t"><a href="{x.home}">{self.short_name(x)}</a></td><td class="d">{dates}</td><td>{self.start(x, text="Slides")}</td>'
                         f'<td class="l">{" &middot; ".join(f"<a href=\"{h}\">{l}</a>" for h, l in links)}</td></tr>\n')
            body += "</tbody></table></div>\n"
        self.page("lectures/index.html", "Lectures", body, source, active="lectures/index.html")

    # -------- videos
    def load_videos(self, course_key):
        base = TEACH / "videos" / "_out"
        if not (base / "index.json").is_file():
            return
        for v in json.loads((base / "index.json").read_text(encoding="utf-8")):
            if v["course"] != course_key:
                continue
            stem = slug(v["slug"])
            stem = stem if stem.startswith(slug(v["key"])) else f"{slug(v['key'])}-{stem}"
            out = f"{self.root}/videos/"
            for kind in ("html", "poster", "captions"):
                if kind == "captions" and not v.get("captions"):
                    continue
                path = (base / v[kind]).resolve()
                need(path.is_relative_to(base.resolve()) and path.is_file(), f"video {v['slug']}: {kind} file is missing")
                data = path.read_bytes()
                if kind == "html":
                    data = add_back(data, b' data-only="stage"')
                self.site.put(out + stem + path.suffix.lower(), data, f"videos/_out/{v[kind]}", "video")
            self.videos.setdefault(v["key"], []).append(Video(v["key"], v["title"], v.get("summary", ""), round(v["seconds"]), stem + ".html",
                                                              stem + Path(v["poster"]).suffix.lower(),
                                                              stem + Path(v["captions"]).suffix.lower() if v.get("captions") else "", v.get("slides", [])))

    def video_list(self, key, level=3, captions=False):
        items = []
        for v in self.videos[key]:
            time = f"{v.seconds // 60}:{v.seconds % 60:02d}"
            items.append(f'<li><div class="video-frame"><button type="button" data-video="~/videos/{v.page}?embed&amp;autoplay" data-name="{esc(v.title)}" aria-label="Play the video: {esc(v.title)}">'
                         f'<img src="~/videos/{v.poster}" alt="" loading="lazy" width="1280" height="720"><span class="play"></span></button></div>'
                         f'<h{level}><a href="~/videos/{v.page}">{esc(v.title)}</a></h{level}><p>{time}{" &middot; " + esc(v.summary) if v.summary else ""}'
                         + (f' &middot; <a href="~/videos/{v.captions}" download>Captions as text</a>' if captions and v.captions else "") + "</p></li>")
        return f'<ul class="videos">{"".join(items)}</ul>'

    # -------- interactive pictures: made with the videos, opened over the page or over the slides
    def load_pictures(self, course_key):
        base = TEACH / "videos" / "_out"
        if not (base / "pictures.json").is_file():
            return
        for v in json.loads((base / "pictures.json").read_text(encoding="utf-8")):
            if v["course"] != course_key:
                continue
            stem = slug(v["slug"])
            stem = stem if stem.startswith(slug(v["key"])) else f"{slug(v['key'])}-{stem}"
            for kind in ("html", "poster"):
                path = (base / v[kind]).resolve()
                need(path.is_relative_to(base.resolve()) and path.is_file(), f"picture {v['slug']}: {kind} file is missing")
                data = path.read_bytes()
                if kind == "html":
                    data = add_back(data)
                self.site.put(f"{self.root}/pictures/{stem}{path.suffix.lower()}", data, f"videos/_out/{v[kind]}", "picture")
            for key, slides in [(v["key"], v.get("slides", [])), *v.get("also", {}).items()]:
                self.pictures.setdefault(key, []).append(Picture(v["title"], v["summary"], stem + ".html", stem + ".webp", slides, key == v["key"]))

    def on_slides(self, key, titles):
        """Which slide offers which film or picture: [slide number, address from the slides, title, I or V]. "Title @2" is the second slide with that title, "Title ?seed=5" opens a picture with these settings."""
        out = []
        for x, address, letter in ([(v, f"../../videos/{v.page}?embed&autoplay&stage", "V") for v in self.videos.get(key, [])]
                                   + [(p, f"../../pictures/{p.page}", "Y") for p in self.pictures.get(key, [])]):
            for want in x.slides:
                want, _, settings = want.partition(" ?")
                title, _, nth = want.partition(" @")
                found = [i for i, t in enumerate(titles, 1) if t.strip() == title]
                need(found and (nth or len(found) == 1) and int(nth or 1) <= len(found), f"{x.page}: {len(found)} slides called '{title}' in {key}")
                out.append([found[int(nth or 1) - 1], address + ("?" + settings if settings else ""), x.title, letter])
        return sorted(out)

    def picture_list(self, key, level=3, home_only=False):
        return '<ul class="videos pictures">' + "".join(
            f'<li><a class="video-frame" href="~/pictures/{x.page}" data-stage="full" data-name="{esc(x.title)}" aria-hidden="true" tabindex="-1"><img src="~/pictures/{x.poster}" alt="" loading="lazy" width="960" height="540"><span class="try">Try it</span></a>'
            f'<h{level}><a href="~/pictures/{x.page}" data-stage="full">{esc(x.title)}</a></h{level}><p>{esc(x.summary)}</p></li>' for x in self.pictures[key] if x.home or not home_only) + "</ul>"

    def picture_page(self, order):
        unknown = (set(self.pictures) | set(self.videos)) - set(self.lessons)
        need(not unknown, f"films or pictures for unknown lectures: {sorted(unknown)}")
        total = sum(p.home for x in self.pictures.values() for p in x)
        body = (f"<p>{total} pictures that you change yourself: step forward and back, type your own numbers, drag and click, and guess what happens next. "
                "“Copy link” in a picture gives an address that opens it exactly as you see it.</p>\n")
        for x in order:
            if any(p.home for p in self.pictures.get(x.key, [])):
                body += f'<h2><a href="{x.home}">{self.short_name(x)}</a></h2>\n{self.picture_list(x.key, home_only=True)}\n'
        self.page("pictures/index.html", "Interactive pictures", body, "videos/_out/pictures.json", active="pictures/index.html")

    def video_page(self, order):
        total = sum(len(v) for v in self.videos.values())
        if total:
            body = f"<p>{total} short video{'s' if total > 1 else ''}, a few minutes each. Each one explains one idea, with captions.</p>\n"
            for x in order:
                if self.videos.get(x.key):
                    body += f'<h2><a href="{x.home}">{self.short_name(x)}</a></h2>\n{self.video_list(x.key, captions=True)}\n'
        else:
            body = "<p>The short videos are being made. They will appear here and on the lecture pages.</p>"
        self.page("videos/index.html", "Videos", body, "videos/_out/index.json" if total else "(no videos yet)", active="videos/index.html")

    def folder_list(self, items):
        return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>\n"


def size_text(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(1, round(n / 1000))} KB"


def facts_list(facts):
    return '<dl class="facts">' + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in facts) + "</dl>\n"


def link_works(works, ids):
    return [f'<a href="{works[a].href}">{works[a].label}</a> ({works[a].name})' for a in ids]


# ---------------------------------------------------------------- CSI 3610

# Which lectures an assignment belongs to (from the "Topics" line of each assignment).
LECTURES_3610 = {"A1": "L01 L02 L03", "A2": "L04 L05", "A3": "L06", "A4": "L07", "A5": "L08", "A6": "L09 L10", "A7": "L11 L12",
                 "A8": "L14 L15", "A9": "L16 L17 L18", "A10": "L19", "P": "L14 L15"}
PAGES_3610 = [("worked_examples.html", "Worked examples"), ("reading_practice.html", "Reading practice")]


def chapters(items) -> str:
    """["3", "3–4", "6"] -> "chapters 3–4, 6"; ["21.1–21.2", "21.2"] -> "sections 21.1–21.2"."""
    spans = []
    for item in {x.strip() for x in items}:
        first, _, last = item.partition("–")
        spans.append([tuple(map(int, first.split("."))), tuple(map(int, (last or first).split(".")))])
    merged = []
    for low, high in sorted(spans):
        if merged and low <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], high)
        else:
            merged.append([low, high])
    text = [".".join(map(str, a)) + ("–" + ".".join(map(str, b)) if b != a else "") for a, b in merged]
    word = "section" if all(len(a) > 1 for a, _ in merged) else "chapter" if all(len(a) == 1 for a, _ in merged) else "chapters and section"
    return f"{word}{'s' if len(text) > 1 or '–' in text[0] else ''} {', '.join(text)}"


def csi3610(site: Site) -> Course:
    src = TEACH / "3610"
    c = Course(site, "csi3610", "CSI 3610", "Design and Analysis of Algorithms", src,
               [("index.html", "All classes"), ("schedule/index.html", "Schedule"), ("lectures/index.html", "Lectures"), ("assignments/index.html", "Assignments"),
                ("project/index.html", "Project"), ("study/index.html", "Exams and study"), ("videos/index.html", "Videos"), ("pictures/index.html", "Interactive"), ("syllabus/index.html", "Syllabus")])
    c.handout_label, c.about = "Handout to print", {"Worked examples": "problems solved step by step", "Reading practice": "a short text and questions with answers"}
    c.reading_text = lambda r: "Textbook " + chapters([x for y in r for x in y.split(",")])
    build = load(src / "00_Syllabus" / "build.py", "syllabus3610")
    off = c.off = tomllib.loads((src / "00_Syllabus" / "offering.toml").read_text(encoding="utf-8"))
    table, dates, midterm, due_on = build.schedule(off)
    need(not build.errors, f"3610 schedule: {build.errors}")
    out_on = {a: d for d, m in zip(dates, off["meeting"]) for a in m.get("out", [])}
    c.banned = banned_words(off)

    # lectures
    c.load_videos("3610")
    c.load_pictures("3610")
    site.file(f"{c.root}/assets/presentation_tools.js", TEACH / "tools" / "lib" / "presentation_tools.js")
    for folder in sorted((src / "01_Lectures").glob("L[0-9][0-9]")):
        key = folder.name
        data = json.loads((folder / "slides_content.json").read_text(encoding="utf-8"))
        lesson = c.lessons[key] = Lesson(key, data["title"], f"Lecture {int(key[1:])}", count=len(data["slides"]))
        out = f"{c.root}/lectures/{key}/"
        site.copy(out + "slides.html", folder / "SlideViewer.html", deck=f"{c.folder}/{key}", tries=c.on_slides(key, [s.get("title", "") for s in data["slides"]]),
                  edit=lambda t, d=data: embed_slides(t, d))
        back = f"{lesson.label}: {lesson.title}"
        names = dict(PAGES_3610) | {"handout.html": ""}
        for path in sorted(folder.iterdir()):
            if path.suffix == ".html" and path.name in names:
                site.copy(out + path.name, path, "index.html", back)
            elif path.suffix == ".html" and path.name != "SlideViewer.html":
                site.copy(out + path.name, path)
                title = html.unescape(re.search(r"<title>(.*?)</title>", path.read_text(encoding="utf-8"), re.S)[1]).strip()
                lesson.demos.append((f"~/lectures/{key}/{path.name}", title))
            elif path.suffix == ".js":
                site.file(out + path.name, path)
        lesson.pages = [(f"~/lectures/{key}/{f}", label) for f, label in PAGES_3610 if (folder / f).is_file()]
        lesson.handout = f"~/lectures/{key}/handout.html" if (folder / "handout.html").is_file() else ""

    # assignments
    for folder in sorted((src / "02_Assignments").glob("*/student")):
        m = re.match(r"A(\d\d)_", folder.parent.name)
        a = f"A{int(m[1])}" if m else "P"
        text = (folder / "assignment.html").read_text(encoding="utf-8")
        title = html.unescape(re.search(r"<h1>(.*?)</h1>", text)[1])
        w = c.works[a] = Work(a, f"a{m[1]}" if m else "practice-dp", title.split(": ", 1)[1] if m else title, out_on.get(a), due_on.get(a), LECTURES_3610[a].split())
        need(all(k in c.lessons for k in w.lessons), f"{a}: unknown lecture")
        assignment_3610(c, w, folder, text, title)
    need(set(out_on) == set(c.works) - {"P"}, "3610: schedule and assignment folders differ")
    rows = "".join(f'<tr><td class="t"><a href="{w.href}">{w.label if w.id != "P" else "Practice"}: {esc(w.name.replace("Practice: ", ""))}</a></td><td class="d">{day(w.out) if w.out else ""}</td>'
                   f'<td class="d">{"<strong>" + day(w.due) + "</strong>" if w.due else "not graded"}</td><td>{", ".join(f"<a href=\"{c.lessons[k].home}\">{int(k[1:])}</a>" for k in w.lessons)}</td></tr>'
                   for w in sorted(c.works.values(), key=lambda w: (w.id == "P", int(w.id[1:] or 0))))
    c.page("assignments/index.html", "Assignments",
           "<p>Each assignment is worth 100 points and is due at 11:59 pm. Hand it in on Moodle. Late work and the use of AI tools: see the "
           '<a href="~/syllabus/index.html#grading">syllabus</a>.</p>\n<div class="table-wrap"><table class="schedule"><thead><tr><th>Assignment</th><th>Out</th><th>Due</th><th>Lectures</th></tr></thead>'
           f'<tbody>{rows}</tbody></table></div>\n<p>There is also an <a href="~/project/index.html">optional project</a> for extra credit.</p>', "3610/02_Assignments", active="assignments/index.html")

    # meetings
    study = "~/study/index.html"
    for i, (d, row) in enumerate(zip(dates, off["meeting"]), 1):
        m = Meeting(i, d, "", reading=row.get("read", ""), out=link_works(c.works, row.get("out", [])), due=link_works(c.works, row.get("due", [])))
        if t := re.match(r"L(\d\d) (.*)", row["topic"]):
            m.lesson, m.topic = c.lessons["L" + t[1]], inline(t[2])
        elif row.get("exam"):
            m.topic, m.main = inline(row["topic"].replace("**", "")), (study + "#midterm", "Study guide and practice exams")
        elif row["topic"].startswith("Workshop"):
            words = {w for w in re.findall(r"[a-z]{5,}", row["topic"].lower())} - {"workshop"}
            m.lesson = max((x for x in c.lessons.values() if "Workshop" in x.title), key=lambda x: sum(w in json.dumps(deck_title(src, x.key)).lower() for w in words))
            m.topic = inline(row["topic"])
        else:
            need("project" in row["topic"].lower(), f"3610 meeting {i}: no lecture for '{row['topic']}'")
            m.topic, m.main = inline(row["topic"]), ("~/project/index.html", "Project page")
            m.links = [("~/lectures/L24/index.html", "Practice: final review"), ("~/lectures/L23/index.html", "Extra lecture: randomized algorithms")]
        if d == off["project_due"]:
            m.due.append('<a href="~/project/index.html">Optional project</a> (repository and video)')
        if m.lesson:
            m.lesson.meetings.append(m)
        c.meetings.append(m)
    two_parts(c)
    for x in c.lessons.values():
        if not x.meetings:
            x.note = "extra lecture for self-study, not on the schedule"
    final = off["final_date"]
    c.end_rows = [(final, f"<strong>Final exam</strong> (cumulative), in person, {esc(off['final_starts'])}, 90 minutes", [(study + "#final", "Study guide and practice exams")])]
    c.last_cards = [(final.isoformat(), f'<p class="when"><strong>Final exam</strong> {long_day(final)}, {esc(off["final_starts"])}</p><h2>Final exam</h2><p>Cumulative, in person, closed book, 90 minutes. Room: see Moodle.</p>'
                     f'<p class="row"><a class="btn primary big" href="{study}#final">Study guide and practice exams</a></p>'), term_over(c)]

    main_order = [x for x in c.lessons.values() if x.meetings]
    extra = [x for x in c.lessons.values() if not x.meetings]
    c.home("CSI 3610: Design and Analysis of Algorithms", f'{TERM_NAME}. {esc(off["meetings"])}. The room, the link to join online and the office hours are on Moodle.', "3610/00_Syllabus/offering.toml")
    c.lesson_pages(list(c.lessons.values()), "3610/01_Lectures")
    c.lesson_index([("", main_order), ("Extra lectures", extra)], "3610/01_Lectures", "Open a lecture for its slides, handout, demos and practice pages.")

    # schedule, syllabus, project, study
    note = "Reading: sections of <em>Introduction to Algorithms</em>, 4th edition. Assignments are due at 11:59 pm on the date shown. Changes are announced on Moodle."
    c.page("schedule/index.html", "Schedule", f'<p class="sub">{TERM_NAME}. {esc(off["meetings"])}.</p>\n' + markdown(table) + f"<p>{note}</p>", "3610/00_Syllabus/offering.toml", active="schedule/index.html")
    syllabus_3610(c, build, table, midterm)
    project_3610(c)
    study_3610(c, midterm)
    c.video_page(list(c.lessons.values()))
    c.picture_page(list(c.lessons.values()))
    return c


def deck_title(src, key):
    return [s.get("title", "") for s in json.loads((src / "01_Lectures" / key / "slides_content.json").read_text(encoding="utf-8"))["slides"][:2]]


FIRST_SECOND = ("first of two classes with these slides", "second of two classes with these slides")


def two_parts(c):
    """Say which half of the slides a meeting covers when a deck spans two meetings."""
    for x in c.lessons.values():
        if len(x.meetings) == 2:
            for m, word in zip(x.meetings, FIRST_SECOND):
                m.part = m.part or word


def term_over(c):
    return ("9999-12-31", '<h2>The term is over</h2><p>The pages stay here. All slides are in the table below.</p>')


def banned_words(off):
    """Room, staff names and addresses of the course: they stay on Moodle."""
    words = {off["room"], off["email"], *re.findall(r"\b[A-Z]{2,}\)? \d{3}\b", off["room"])}
    words |= set(re.findall(r"[\w.+-]+@[\w.-]+\w", off["ta"]))
    name = off["ta"].split(",")[0].strip()
    return {w for w in words | {name, name.split()[-1]} if len(w) > 3}


def embed_slides(text: str, data: dict) -> str:
    """The slide viewer without fetch(): the slides are part of the page, and its libraries come from this site."""
    old = re.compile(r"const response = await fetch\(inputUrl, \{.*?const data = await response\.json\(\);", re.S)
    text, n = old.subn("state.basePath = document.baseURI.replace(/[?#].*$/, '').replace(/[^/]*$/, '');\n                const data = window.COURSE_SLIDES;", text)
    need(n == 1, "slide viewer: the loading code changed; adapt embed_slides()")
    up = "../../../../"
    for old_url, new in {"cdn + 'katex@0.16.9/dist/katex.min.css'": up + "katex/katex.min.css", "cdn + 'katex@0.16.9/dist/katex.min.js'": up + "katex/katex.min.js",
                         "cdn + 'katex@0.16.9/dist/contrib/auto-render.min.js'": up + VENDOR["autorender"],
                         "cdn + '@highlightjs/cdn-assets@11.9.0/styles/github.min.css'": up + VENDOR["hljscss"],
                         "cdn + '@highlightjs/cdn-assets@11.9.0/highlight.min.js'": up + VENDOR["hljs"]}.items():
        need(text.count(old_url) == 1, f"slide viewer: {old_url} changed; adapt embed_slides()")
        text = text.replace(old_url, f"'{new}'")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\!--")
    need("mermaid" not in {s.get("type") for s in data["slides"]} and '"type":"video"' not in blob, "slide viewer: a slide type that needs another host")
    return text.replace("</head>", f"<script>window.COURSE_SLIDES = {blob};</script>\n</head>", 1)


def student_zip(folder: Path, name: str, replace: dict) -> tuple[bytes, list[str]]:
    """The student folder as a zip with fixed times, so that the same files give the same bytes."""
    buffer, members = io.BytesIO(), []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(p for p in folder.rglob("*") if p.is_file() and not p.name.startswith(".")):
            if FORBIDDEN.search(path.relative_to(TEACH).as_posix()):
                continue
            rel = path.relative_to(folder).as_posix()
            info = zipfile.ZipInfo(f"{name}/{rel}", (2027, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, replace.get(rel, path.read_bytes()))
            members.append(rel)
    return buffer.getvalue(), members


def assignment_3610(c, w, folder, text, title):
    source = c.site.source(folder / "assignment.html")
    edited = text.replace("the answers are in <code>answer_key.html</code>", "the answers are on Moodle").replace("with the answer key, cell", "with the answers on Moodle, cell")
    need("answer_key" not in edited, f"{source}: names the answer key")
    line = re.search(r"<header>.*?<p>(.*?)</p>", edited, re.S)[1]
    kind, *topics = line.split("<br>")
    topics = " ".join(topics)
    body = re.search(r"</header>(.*)</body>", edited, re.S)[1].strip()
    body = re.sub(r"<table\b", '<div class="table-wrap"><table', body).replace("</table>", "</table></div>")
    zip_name = folder.parent.name
    data, members = student_zip(folder, zip_name, {"assignment.html": edited.encode("utf-8")})
    need(not any(FORBIDDEN.search(m) for m in members), f"{source}: instructor-only file in the zip")
    c.site.put(f"{c.root}/assignments/{w.folder}/{zip_name}.zip", data, f"3610/02_Assignments/{zip_name}/student", "zip")
    facts = ([("Due", f"<strong>{long_day(w.due)}, 11:59 pm</strong>, on Moodle"), ("Out", long_day(w.out))] if w.due else []) + [("Work", kind)]
    if topics and "See the due date" not in topics:
        facts.append(("Topics", re.sub(r"^Topics?: ", "", topics)))
    facts.append(("Lectures", ", ".join(f'<a href="{c.lessons[k].home}">{c.short_name(c.lessons[k])}</a>' for k in w.lessons)))
    if w.due:
        facts.append(("AI tools", f'see the <a href="~/syllabus/index.html#use-of-generative-ai">rules for homework</a>'))
    count = len(members) - 1
    inside = "this page" + (f", the starter code and the sample tests ({count} files)" if count else "")
    facts.append(("Download", f'<a href="~/assignments/{w.folder}/{zip_name}.zip" download>{zip_name}.zip</a> ({size_text(len(data))}): {inside}'))
    head = ""
    need("\\(" not in body or "mathjax" in edited.lower(), f"{source}: formulas but no MathJax")
    if "mathjax" in edited.lower():
        config = re.search(r"<script>\s*(?:window\.)?MathJax\s*=.*?</script>", edited, re.S)
        head = (config[0] if config else "") + f'\n<script src="^/{VENDOR["mathjax"]}" defer></script>\n'
    c.page(f"assignments/{w.folder}/index.html", esc(title), facts_list(facts) + f'<div class="sheet">\n{body}\n</div>', source, active="assignments/index.html",
           crumb='<a href="~/assignments/index.html">Assignments</a>', head=head)


def syllabus_3610(c, build, table, midterm):
    off = c.off
    values = {k: v for k, v in off.items() if isinstance(v, str)}
    first, last = off["first_day"], off["last_day"]
    breaks = [f"{r['name']} ({r['from']:%B} {r['from'].day}" + (")" if r["from"] == r["to"] else f" – {r['to']:%B} {r['to'].day})") for r in off["no_classes"]]
    values.update(room="room on Moodle", email="e-mail address on Moodle", ta="Name and e-mail address on Moodle", schedule=table,
                  midterm_date=build.long(midterm), final_date=build.long(off["final_date"]), project_due=build.long(off["project_due"]),
                  project_defense=build.long(off["project_defense"]),
                  term_dates=f"{first:%B} {first.day} – {last:%B} {last.day}, {last.year}; no class on " + " and during ".join(breaks))
    path = c.src / "00_Syllabus" / "syllabus.md"
    _, text = split_front(path.read_text(encoding="utf-8"))
    text = re.sub(r"<!--.*?-->\n*", "", text, flags=re.S)
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], text)
    body = markdown(EMAIL.sub("", text), down=1)
    c.page("syllabus/index.html", "Syllabus", f'<p class="sub">CSI 3610 Design and Analysis of Algorithms, {TERM_NAME}. Names, addresses, rooms and links are on Moodle.</p>\n' + toc(body) + body,
           "3610/00_Syllabus/syllabus.md", active="syllabus/index.html")


def toc(body):
    heads = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
    return '<nav class="toc" aria-label="On this page"><ul>' + "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in heads) + "</ul></nav>\n"


def project_3610(c):
    path = c.src / "05_OptionalProject" / "3610.md"
    text = re.sub(r"\A# .*\n+## .*\n", "", path.read_text(encoding="utf-8"))
    text = re.sub(r"^---\n", "", text, flags=re.M)
    facts = [("Credit", "optional, up to 10 % extra credit"), ("Due", f"<strong>{long_day(c.off['project_due'])}, 11:59 pm</strong>: repository and video, on Moodle (no late work)"),
             ("Questions", f"{long_day(c.off['project_defense'])}, during class: a short question-and-answer session with the teaching assistant (sign up on Moodle)")]
    body = re.sub(r"<(/?)h4", r"<\1h3", markdown(text, down=0))
    c.page("project/index.html", "Optional project", facts_list(facts) + body, c.site.source(path), active="project/index.html")


def practice_from(exam: dt.date) -> dt.date:
    """The practice exams of an exam go online one week before it. Until then they are nowhere in this public repository."""
    return exam - dt.timedelta(days=7)


def study_3610(c, midterm):
    exams = c.src / "04_Exams"
    body = '<nav class="toc" aria-label="On this page"><ul><li><a href="#midterm">Midterm</a></li><li><a href="#final">Final exam</a></li><li><a href="#reference">Reference pages</a></li><li><a href="#visual">Algorithm visualizations</a></li></ul></nav>\n'
    for key, name, date, when in (("midterm", "Midterm", midterm, f"{long_day(midterm)}, during class"),
                                  ("final", "Final exam", c.off["final_date"], f"{long_day(c.off['final_date'])}, {c.off['final_starts']}")):
        items, waiting = [], []
        for path in sorted((exams / key / "student").glob("*.html"), key=lambda p: ("Study_Guide" not in p.name, p.name)):
            if FORBIDDEN.search(path.relative_to(TEACH).as_posix()):
                continue
            label = re.sub(r"^CSI3610_(Midterm|Final)_", "", path.stem).replace("_", " ")
            label = label[0] + label[1:].lower()
            stem = f"{key}-{slug(label)}"
            if "practice" in stem and TODAY < practice_from(date):
                waiting.append(label)
                continue
            c.site.copy(f"{c.root}/study/{stem}.html", path, "index.html", "Exams and study")
            c.site.file(f"{c.root}/study/{stem}.pdf", path.with_suffix(".pdf"))
            items.append(f'<a href="~/study/{stem}.html">{label}</a> (<a href="~/study/{stem}.pdf">PDF</a>)')
        need(len(items) + len(waiting) == 3 and len(waiting) in (0, 2), f"3610 {key}: expected a study guide and two practice exams")
        body += (f'<h2 id="{key}">{name}</h2>\n<p>{when}. In person, closed book, on paper, 90 minutes. The room is on Moodle.</p>\n' + c.folder_list(items)
                 + (f"<p>Two practice exams appear here on {long_day(practice_from(date))}, one week before the exam.</p>\n" if waiting
                    else "<p>Try the practice exams first. The solutions appear on Moodle.</p>\n"))
    items = []
    for file, stem, label in (("java_quickstart.html", "java-quickstart", "Java quick start: what you need for the programming assignments"),
                              ("notation_reference.html", "notation", "Notation sheet: the symbols of this course")):
        c.site.copy(f"{c.root}/study/{stem}.html", c.src / "00_Syllabus" / file, "index.html", "Exams and study")
        items.append(f'<a href="~/study/{stem}.html">{label}</a>')
    items.append(f'<a href="{c.works["P"].href}">Practice: dynamic programming by hand</a> (not graded)')
    body += f'<h2 id="reference">Reference pages</h2>\n{c.folder_list(items)}'
    body += ('<h2 id="visual">Algorithm visualizations</h2>\n<p><a class="btn" href="^/visualizations/algorithms/index.html">Open the visualizations</a></p>\n'
             "<p>Step-by-step pages for sorting, heaps, graphs, greedy algorithms and dynamic programming. The lecture pages have more demos.</p>")
    c.page("study/index.html", "Exams and study material", body, "3610/04_Exams", active="study/index.html")


# ---------------------------------------------------------------- CSI 4130/5130

FOLDERS_AI = {"A1": "search-and-games", "A2": "decisions-under-uncertainty", "A3": "nanogpt-pretraining", "A4": "mdps-and-rl", "A5": "policy-gradients",
              "A6": "llm-agent", "A7": "four-core-skills"}      # checked against the course's own Moodle list below
MODULES_AI = {"A1": "search constraint-satisfaction adversarial-search", "A2": "probabilistic-reasoning decisions", "A3": "neural-networks-training attention-transformer",
              "A4": "mdps", "A5": "policy-gradients", "A6": "llm-agents agent-context agent-evaluation-safety",
              "A7": "search adversarial-search learning-from-data probabilistic-reasoning decisions mdps policy-gradients"}


def ai(site: Site) -> Course:
    src = TEACH / "ai"
    oak = src / "editions" / "oakland"
    c = Course(site, "csi4130-5130", "CSI 4130/5130", "Artificial Intelligence", src,
               [("index.html", "All classes"), ("schedule/index.html", "Schedule"), ("lectures/index.html", "Lectures"), ("assignments/index.html", "Assignments"),
                ("project/index.html", "Project"), ("videos/index.html", "Videos"), ("pictures/index.html", "Interactive"), ("syllabus/index.html", "Syllabus")])
    c.load_videos("ai")
    c.load_pictures("ai")
    c.handout_label, c.about = "All slides on one page", {}
    c.reading_text = reading_ai
    build = load(oak / "syllabus" / "build.py", "syllabusai")
    off = c.off = tomllib.loads((oak / "syllabus" / "offering.toml").read_text(encoding="utf-8"))
    c.banned = banned_words(off)
    dates, computed = build.term_values(off)
    schedule = (oak / "syllabus" / "schedule.md").read_text(encoding="utf-8")
    weeks = [r for r in table_rows(build.select(schedule, {"5130"}), "Week") if r[0].isdigit()]
    need(len(weeks) * 2 == len(dates) and not build.errors, f"AI schedule: {len(weeks)} weeks, {len(dates)} meetings {build.errors}")
    year = off["first_day"].year

    def parse(text):
        m = re.match(r"\w{3} (\w{3} \d+)", text)
        return dt.datetime.strptime(f"{m[1]} {year}", "%b %d %Y").date()

    # dates of assignments: the generated Moodle table, checked against the weekly schedule
    moodle = (oak / "moodle" / "dates.md").read_text(encoding="utf-8")
    when = {r[0]: (parse(r[1]), parse(r[2])) for r in table_rows(moodle, "Assignment")}
    names = {m[1]: m[2] for m in re.finditer(r"\| `Assignment(\d): [^`]*` \| `([^`]+)` \|", (oak / "moodle" / "README.md").read_text(encoding="utf-8"))}
    need({a[1:]: f for a, f in FOLDERS_AI.items()} == names and set(when) == set(FOLDERS_AI), "AI: the assignments of this term changed; update FOLDERS_AI")
    for w, row in enumerate(weeks):
        for a, what in re.findall(r"\b(A\d) (out|due)\b", row[3]):
            need(when[a][what == "due"] == dates[2 * w + (what == "due")], f"AI: {a} {what} differs between schedule.md and moodle/dates.md")
    milestones = [(r[0], r[1]) for r in table_rows(moodle, "Date")]
    quiz_days = {parse(r[1]) for r in table_rows(moodle, "Quiz")}

    # modules: the table of editions/oakland/lectures.md
    plan, optional = {}, {}
    for week, meeting, topic, module, *_ in table_rows((oak / "lectures.md").read_text(encoding="utf-8"), "Week"):
        m = re.match(r"`([\w-]+)` \((\w+)[^)]*\)(?:, (.*))?", module)
        need(m or module == "none", f"AI lectures.md: cannot read '{module}'")
        first = 2 * int(week) - 2
        spots = [first, first + 1] if "–" in meeting else [first + int(meeting[0]) - 1]
        if not m:
            continue
        key = m[1]
        if key not in c.lessons:
            c.lessons[key] = module_ai(c, src / "lectures" / key, m[2])
        if "self-study" in meeting:
            optional.setdefault(spots[0], []).append(c.lessons[key])
            c.lessons[key].note = f"optional reading after the class of {day(dates[spots[0]])}; not on the exam or quiz list"
        else:
            for s in spots:
                plan[s] = (c.lessons[key], (m[3] or "").strip())

    # assignments
    levels = {r[0].split()[0]: r for r in table_rows(build.select((oak / "syllabus" / "syllabus.md").read_text(encoding="utf-8"), {"4130"}), "Assignment")}
    for a, folder in FOLDERS_AI.items():
        name = re.match(r"A\d (.*?) \(Weeks", levels[a][0])[1]
        w = c.works[a] = Work(a, folder, inline(name), *when[a], MODULES_AI[a].split())
        need(all(k in c.lessons for k in w.lessons), f"{a}: unknown module")
        assignment_ai(c, w, src / "assignments" / folder, levels[a][2])
    rows = "".join(f'<tr><td class="t"><a href="{w.href}">{w.label}: {w.name}</a></td><td class="d">{day(w.out)}</td><td class="d"><strong>{day(w.due)}</strong></td><td>{levels[a][2]}</td></tr>' for a, w in c.works.items())
    c.page("assignments/index.html", "Assignments",
           "<p>Each assignment is a Jupyter notebook, worth 100 points and due at 11:59 pm. Hand it in on Moodle with all outputs. Late work and the AI levels: see the "
           '<a href="~/syllabus/index.html#assessments">syllabus</a>.</p>\n<p>Assignments 1 to 6 end with an Extension part. It is required for CSI 5130 and optional for CSI 4130.</p>\n'
           '<div class="table-wrap"><table class="schedule"><thead><tr><th>Assignment</th><th>Out</th><th>Due</th><th>AI level</th></tr></thead>'
           f"<tbody>{rows}</tbody></table></div>\n<p>See also the <a href=\"~/project/index.html\">project</a>.</p>", "ai/assignments", active="assignments/index.html")

    # meetings
    due = {}
    for text, what in milestones:
        if "due" in what or "posted" in what or "chosen" in what:
            anchor = "paper-study" if what.startswith("Paper study") else "dates"
            label = re.sub(r"^Paper study:", "CSI 5130 paper study:", what)
            due.setdefault(parse(text), []).append(f'<a href="~/project/index.html#{anchor}">{esc(re.sub(r" due\b", "", label))}</a>')
    for i, d in enumerate(dates):
        cell = weeks[i // 2][1 + i % 2]
        reading = re.search(r" \(((?:AIMA|S&B)[^)]*)\)$", cell)
        m = Meeting(i + 1, d, inline(cell[:reading.start()] if reading else cell), reading=esc(reading[1]) if reading else "",
                    out=link_works(c.works, [a for a in c.works if c.works[a].out == d]), due=link_works(c.works, [a for a in c.works if c.works[a].due == d]) + due.pop(d, []),
                    optional=optional.get(i, []))
        if d in quiz_days:
            m.notes.append("Quiz at the start of class")
        if i in plan:
            m.lesson, m.part = plan[i]
            m.part = f"slides: {m.part}" if m.part else ""
            m.lesson.meetings.append(m)
        else:
            need("project" in cell.lower(), f"AI meeting {i + 1}: no deck for '{cell}'")
            m.main = ("~/project/index.html" + ("#presentations" if "presentation" in cell.lower() else ""), "Project page")
        c.meetings.append(m)
    need(not due, f"AI: milestones on days without class: {sorted(due)}")
    two_parts(c)
    final, final_time = off["final_exam_date"], off["final_exam_time"]
    c.end_rows = [(final, f"Final-exam slot, {esc(final_time)}: project presentations, if needed. <span class=\"due-word\">Due at the start of the slot:</span> project report and repository", [("~/project/index.html", "Project page")])]
    c.last_cards = [(final.isoformat(), f'<p class="when"><strong>Final-exam slot</strong> {long_day(final)}, {esc(final_time)}</p><h2>Project presentations, if needed</h2><p class="due"><span class="due-word">Due at the start of the slot:</span> final report, repository, video link and contribution statements. There is no written final exam.</p>'
                     '<p class="row"><a class="btn primary big" href="~/project/index.html">Project page</a></p>'), term_over(c)]

    order = list(c.lessons.values())
    c.home("CSI 4130/5130: Artificial Intelligence", f'{TERM_NAME}. {esc(off["meetings"])}. The room and the office hours are on Moodle.', "ai/editions/oakland/syllabus/offering.toml")
    c.lesson_pages(order, "ai/lectures")
    c.lesson_index([("", [x for x in order if x.meetings]), ("Optional reading", [x for x in order if not x.meetings])], "ai/lectures", "Open a lecture for its slides, files and demos.")
    schedule_ai(c, build, schedule, dates, milestones)
    syllabus_ai(c, build, schedule, dates, computed, oak)
    project_ai(c, build, milestones, oak)
    c.video_page(order)
    c.picture_page(order)
    return c


def reading_ai(readings):
    """Chapters of all classes of a lecture, once each, and the full title of each book that is used."""
    used = {}
    for part in "; ".join(html.unescape(r) for r in readings).split("; "):
        book, _, rest = part.partition(" ")
        used.setdefault(book, []).extend(rest.split(", "))
    titles = {"AIMA": "<em>Artificial Intelligence: A Modern Approach</em>, 4th edition",
              "S&B": '<a href="http://incompleteideas.net/book/the-book-2nd.html"><em>Reinforcement Learning: An Introduction</em></a>, 2nd edition'}
    need(set(used) <= set(titles), f"AI: unknown book in {readings}")
    return "<br>".join(f"{titles[b]}: {chapters(ch)}" for b, ch in used.items())


def module_ai(c, folder, deck):
    md = (folder / f"{deck}.md").read_text(encoding="utf-8")
    key = folder.name
    x = Lesson(key, re.search(r"^@title (.*)$", md, re.M)[1].strip())
    out = f"{c.root}/lectures/{key}/"
    path = folder / f"{deck}.html"
    titles = re.findall(r"^# (.*)$", re.sub(r"^```.*?^```", "", md, flags=re.M | re.S), re.M)
    c.site.copy(out + "slides.html", path, deck=f"{c.folder}/{key}", tries=c.on_slides(key, titles))
    x.count = len(titles)
    x.handout = f"~/lectures/{key}/slides.html?handout"
    for path in sorted((folder / "demos").glob("*.html")) if (folder / "demos").is_dir() else []:
        c.site.copy(out + "demos/" + path.name, path, "../index.html")
        title = html.unescape(re.search(r"<title>(.*?)</title>", path.read_text(encoding="utf-8"), re.S)[1]).strip()
        x.demos.append((f"~/lectures/{key}/demos/{path.name}", title))
    for path in sorted(folder.glob("*.pptx")) + sorted(folder.glob("*.ipynb")):
        need(path.suffix != ".pptx" or path.stem == deck, f"{key}: unexpected {path.name}")
        if path.suffix == ".pptx" and path.stat().st_size > PPTX_LIMIT_MB * 1e6:
            continue
        c.site.file(out + path.name, path)
        x.files.append((f"~/lectures/{key}/{path.name}", "PowerPoint slides" if path.suffix == ".pptx" else "Notebook with the code of this lecture", size_text(path.stat().st_size)))
    return x


def assignment_ai(c, w, folder, level):
    readme = folder / "README.md"                    # the assignment description that students get as a PDF
    meta, text = split_front(readme.read_text(encoding="utf-8"))
    need(meta.get("subtitle") == "Assignment description", f"{w.id}: README.md is not the assignment description")
    total = re.search(r"\*\*Total\*\* \| \*\*(\d+)\*\*", text)
    need(total and total[1] == "100", f"{w.id}: the points do not add to 100")
    out = f"{c.root}/assignments/{w.folder}/"
    books = [p for p in folder.glob("*.ipynb") if not FORBIDDEN.search(p.name)]
    need(len(books) == 1, f"{w.id}: expected one student notebook, found {[p.name for p in books]}")
    pdf = folder / f"{folder.name}.pdf"
    c.site.file(out + books[0].name, books[0])
    c.site.file(out + pdf.name, pdf)
    extension = "" if w.id == "A7" else "; the Extension part is required for CSI 5130 (25 % of the grade) and optional, not graded, for CSI 4130"
    facts = [("Due", f"<strong>{long_day(w.due)}, 11:59 pm</strong>, on Moodle"), ("Out", long_day(w.out)), ("Points", total[1] + extension),
             ("AI level", f'{esc(level)} (<a href="~/syllabus/index.html#generative-ai">what this means</a>)'),
             ("Lectures", ", ".join(f'<a href="{c.lessons[k].home}">{c.short_name(c.lessons[k])}</a>' for k in w.lessons)),
             ("Download", f'<a href="~/assignments/{w.folder}/{books[0].name}" download>{books[0].name}</a> ({size_text(books[0].stat().st_size)}): the notebook you complete<br>'
                          f'<a href="~/assignments/{w.folder}/{pdf.name}">{pdf.name}</a> ({size_text(pdf.stat().st_size)}): this page as a PDF')]
    c.page(f"assignments/{w.folder}/index.html", f"{w.label}: {inline(meta['title'])}", facts_list(facts) + f'<div class="sheet">\n{markdown(text, down=1)}\n</div>',
           f"ai/assignments/{folder.name}/README.md", active="assignments/index.html", crumb='<a href="~/assignments/index.html">Assignments</a>')


def schedule_ai(c, build, schedule, dates, milestones):
    text = build.select(schedule, {"5130"})
    text = re.sub(r"\b[Pp]aper study:", "CSI 5130 paper study:", text)
    table = build.tidy("schedule", build.student_schedule(text, dates, c.off))
    need(not build.errors, f"AI schedule: {build.errors}")
    rows = "".join(f'<tr><td><a href="{w.href}">{w.label}: {w.name}</a></td><td class="d">{day(w.out)}</td><td class="d"><strong>{day(w.due)}</strong></td></tr>' for w in c.works.values())
    body = (f'<p class="sub">{TERM_NAME}. {esc(c.off["meetings"])}.</p>\n' + markdown(table) + '<h2 id="assignments">Assignments</h2>\n<p>Due at 11:59 pm.</p>\n'
            f'<div class="table-wrap"><table><thead><tr><th>Assignment</th><th>Out</th><th>Due</th></tr></thead><tbody>{rows}</tbody></table></div>\n<h2 id="project">Project and paper study</h2>\n' + milestone_table(milestones))
    c.page("schedule/index.html", "Schedule", body, "ai/editions/oakland/syllabus/schedule.md", active="schedule/index.html")


def milestone_table(milestones):
    return markdown("| Date | What |\n|---|---|\n" + "\n".join(f"| {a} | {b.replace('Paper study:', 'CSI 5130 paper study:')} |" for a, b in milestones)) + "<p>Due at 11:59 pm unless a time is given.</p>\n"


def syllabus_ai(c, build, schedule, dates, computed, oak):
    source = (oak / "syllabus" / "syllabus.md").read_text(encoding="utf-8")
    plain = {k: v for k, v in c.off.items() if isinstance(v, str)} | {"room": "see Moodle", "email": "e-mail address on Moodle", "ta": "Name, e-mail address and office hours on Moodle"}
    pages = {"csi4130-syllabus": ("syllabus/index.html", "This is the syllabus for <strong>CSI 4130</strong> (undergraduate). Graduate students: open the", "~/syllabus/csi5130.html", "CSI 5130 syllabus"),
             "csi5130-syllabus": ("syllabus/csi5130.html", "This is the syllabus for <strong>CSI 5130</strong> (graduate). Undergraduate students: open the", "~/syllabus/index.html", "CSI 4130 syllabus")}
    for name, lv in build.LEVELS.items():
        sched = build.student_schedule(build.select(schedule, lv["tags"]), dates, c.off).strip()
        values = plain | computed | build.PROJECT | {k: v for k, v in lv.items() if k != "tags"} | {"schedule": sched}
        text = build.tidy(name, build.fill(build.select(source, lv["tags"]), values))
        need(not build.errors, f"AI syllabus: {build.errors}")
        _, text = split_front(text)
        body = markdown(EMAIL.sub("", text), down=1)
        file, intro, href, label = pages[name]
        c.page(file, f"Syllabus {lv['code']}", f'<p>{intro} <a href="{href}">{label}</a>. Names, addresses and rooms are on Moodle.</p>\n' + toc(body) + body,
               "ai/editions/oakland/syllabus/syllabus.md", active="syllabus/index.html")


def project_ai(c, build, milestones, oak):
    path = c.src / "project" / "README.md"
    _, text = split_front(path.read_text(encoding="utf-8"))
    c.site.file(f"{c.root}/project/ai-project-description.pdf", c.src / "project" / "ai-project-description.pdf")
    # presentation instructions: the announcement to the class, filled with the term's values, without room, form link and greeting
    kit = ast.parse((oak / "project-presentations" / "build.py").read_text(encoding="utf-8"))
    keep = []
    for node in kit.body:
        if isinstance(node, (ast.Assign, ast.FunctionDef)):
            keep.append(node)
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "VALUES":
                break
    keep = [n for n in keep if not (isinstance(n, ast.Assign) and "Path(" in ast.unparse(n)) and not (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in {"REPO", "UPLOAD", "MESSAGES", "SYLLABUS", "HERE"})]
    space = {"dt": dt}
    exec(compile(ast.Module(keep, []), "project-presentations", "exec"), space)      # constants of the course's own file
    need([m.date for m in c.meetings[-2:]] == space["DATES"], "AI: presentation days differ from the schedule")
    mail = (oak / "project-presentations" / "messages" / "1-email-signup.md").read_text(encoding="utf-8")
    part = re.search(r"\*\*What you must do\*\*.*?(?=\nIf anything is unclear)", mail, re.S)
    need(part, "AI: the sign-up announcement changed; adapt project_ai()")
    rules = re.sub(r"\[([^\]]+)\]\(#signup\)\{\.signup\}", r"\1 (link on Moodle)", part[0])
    rules = re.sub(r"\{\{(\w+)\}\}", lambda m: str(space["VALUES"][m[1]]), rules)
    rules = re.sub(r"^\*\*(.+?)\*\*$", r"### \1", rules, flags=re.M)
    syllabus = build.select((oak / "syllabus" / "syllabus.md").read_text(encoding="utf-8"), {"5130"})
    paper = re.search(r"^## Graduate paper study\n(.*?)(?=^## )", syllabus, re.S | re.M)[1]
    weights = re.search(r"^\| Milestone \| Week \|.*?(?=\n\n)", syllabus, re.S | re.M)[0]
    weights = build.fill(weights, build.PROJECT)
    first, second = c.meetings[-2:]
    facts = [("Team", "two to four students"), ("Share", "40 % of the course grade"), ("Presentations", f"{long_day(first.date)} and {long_day(second.date)}, in class"),
             ("Final report", f"<strong>{space['VALUES']['REPORT_DUE']}</strong>"),
             ("Download", '<a href="~/project/ai-project-description.pdf">ai-project-description.pdf</a>: the description below as a PDF')]
    need(sum(build.PROJECT.values()) == 40, "AI: the project share changed")
    body = ('<nav class="toc" aria-label="On this page"><ul><li><a href="#dates">Dates</a></li><li><a href="#presentations">Presentations</a></li><li><a href="#paper-study">CSI 5130 paper study</a></li>'
            '<li><a href="#description">Project description</a></li></ul></nav>\n' + facts_list(facts) + '<h2 id="dates">Dates and weights</h2>\n' + milestone_table(milestones) + markdown(weights)
            + '<h2 id="presentations">Presentations</h2>\n' + markdown(rules)
            + '<h2 id="paper-study">CSI 5130 paper study</h2>\n<p>For graduate students (CSI 5130) only.</p>\n' + markdown(paper)
            + '<h2 id="description">Project description</h2>\n' + re.sub(r"<(/?)h2", r"<\1h3", markdown(text, down=1)))
    c.page("project/index.html", "Project", body, "ai/project/README.md", active="project/index.html")


# ---------------------------------------------------------------- write

def main() -> int:
    need((TEACH / "3610").is_dir() and (TEACH / "ai").is_dir(), "course folders not found; set TEACH_DIR")
    site = Site()
    courses = [csi3610(site), ai(site)]
    old = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"] if MANIFEST.is_file() else {}
    changed = 0
    for name, data in site.files.items():
        need(len(data) < 90e6, f"{name} is too large for GitHub Pages")
        path = DOCS / name
        if not path.is_file() or path.read_bytes() != data:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            changed += 1
    gone = [n for c in courses for p in (DOCS / c.root).rglob("*") if p.is_file() and (n := p.relative_to(DOCS).as_posix()) not in site.files]
    for name in gone:
        (DOCS / name).unlink()
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps({"about": "Files made by tools/import_winter2027.py from the course folders. Do not edit by hand.",
                                    "files": dict(sorted(site.records.items()))}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for c in courses:
        mine = {n: d for n, d in site.files.items() if n.startswith(c.root + "/")}
        print(f"{c.code}: {len(c.meetings)} meetings, {len(c.lessons)} lectures, {len(c.works)} assignments, {sum(map(len, c.videos.values()))} videos, {sum(p.home for x in c.pictures.values() for p in x)} interactive pictures, "
              f"{len(mine)} files, {sum(map(len, mine.values())) / 1e6:.1f} MB")
    print(f"{changed} files changed, {len(gone)} removed, {len(set(site.files) - set(old))} new since the last import. Now run tools/build.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
