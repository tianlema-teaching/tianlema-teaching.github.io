# Teaching site

Source for the public course sites of the Oakland University courses taught by Tianle Ma: schedules, lecture slides, assignments, projects, short videos and interactive algorithm visualizations. Served by GitHub Pages from `docs/`.

This is the instructor's own site, not an official Oakland University site. Enrolled students hand in work and get quizzes, grades, solutions, rooms, meeting links and announcements on Moodle, which is authoritative.

## Layout

| Path | What it is |
|---|---|
| `src/**/*.md` | Page sources, for example `src/csi3620/2026-fall/index.md`. `index.md` becomes the folder's page; `name.md` becomes `name/`. |
| `slides/<course>/<term>/decks/*.md` | Lecture decks in the slides-engine Markdown format. |
| `slides/<course>/<term>/java/lNN/` | Tested Java for lecture NN. `Checks.java` exercises every class and prints `lNN OK`. Every `java` block in a deck must be a verbatim excerpt of these files. |
| `static/` | Files copied unchanged: KaTeX 0.16.11 (MIT, self-hosted), the algorithm visualizations, the stylesheets, the icon, the scripts of the Winter 2027 pages (`course.js`, `course-page.js`) and other libraries those pages use (`vendor/`: MathJax, highlight.js, Tailwind, Font Awesome). |
| `imports/winter2027.json` | Every file imported from the course folders: its source and its SHA-256 digest. Written by the import. |
| `provenance.json` | Where every published visualization, library file and deck comes from, with SHA-256 digests. |
| `docs/` | The built site. Generated; do not edit by hand. |
| `tools/`, `tests/` | Build and check tools. |

Each term has its own folder (`2026-fall`), so past terms stay online at permanent addresses. `/csi3610/`, `/csi3620/` and `/csi4130-5130/` point to the current term (`CURRENT` in `tools/build.py`).

## Winter 2027: CSI 3610 and CSI 4130/5130

These two sites are made from the course folders `3610/` and `ai/` in the instructor's teaching folder (`$TEACH_DIR`; default `workspace/teach` in the home folder), and the short videos and interactive pictures listed in `videos/_out/index.json` and `videos/_out/pictures.json` there. After a correction in a course folder, or when new videos are ready:

```
.venv/bin/python tools/import_winter2027.py && .venv/bin/python tools/build.py
```

The practice exams of CSI 3610 are left out until one week before each exam: February 17 and April 19, 2027. On that day, or later, run
the import and the build again and push. `SITE_DATE=2027-02-17` before the import shows the site as on that day (do not commit that).

The import only reads the course folders. It replaces rooms, meeting links and names of teaching assistants by "see Moodle", refuses instructor-only files, and stops with a message if a course file no longer has the form it expects.

In class, open the course home (`/csi3610/` or `/csi4130-5130/`). The card at the top shows today's class, or the next one.

| Key | What it does |
|---|---|
| Start slides (Enter or click) | opens the slides full screen |
| Q | goes back: from a demo to the slides, from the slides to the page |
| V, Y | plays the short video, or opens the interactive picture (try it yourself), of this slide, when the slide has one (buttons at the bottom left) |
| F | full screen on and off |

"Continue at slide n" appears after slides were left in the middle. It is stored in that browser only. `?date=2027-02-08` after the address of a course home shows the card as on that day.

Without a network: open `docs/csi3610/2027-winter/index.html` or `docs/csi4130-5130/2027-winter/index.html` from a copy of this folder. Slides, formulas, demos and videos work without a server.

## Build and check

Setup once: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`. The deck build needs Node and the slides engine (default `~/tools/teaching/slides`, or set `SLIDES_ENGINE`). The Java checks need a JDK.

1. `.venv/bin/python tools/build.py`, or `tools/build.py --slides` after editing a deck.
2. `.venv/bin/python -m unittest discover -s tests` runs these checks:
   - the build is current and every deck matches its source;
   - no logistics, contact details or local paths appear;
   - nothing loads from another host;
   - every same-site link resolves;
   - the visualization and library files match their recorded digests;
   - nothing instructor-only is on the Winter 2027 pages: by file name, by digest, and by the words of every solution, key, quiz, exam and note (needs the course folders and `pdftotext`; skipped with a message otherwise);
   - the class days, assignment dates and quiz days are those of the course folders;
   - the Java in every deck is quoted verbatim, and every package compiles with `-Xlint:all -Werror` and passes its `Checks`.
3. `.venv/bin/python tools/browser_check.py` loads every page and deck of Fall 2026 at a laptop and a phone size. `.venv/bin/python tools/check_winter2027.py` opens every Winter 2027 page at 1440x900 and 390x844 and from a folder without a server, starts the slides of every lecture from its button, draws every slide, starts the videos and opens the interactive pictures of every lecture page, opens each picture from its slide, and tries the home card on every class day (about 40 seconds).
4. `.venv/bin/python tools/check_slides.py --root docs docs/csi3620/2026-fall/slides/*.html` renders every slide at projector and phone size.

On a Mac left idle, headless Chrome can stall; run the browser checks under `caffeinate -dimsu`.

## Status and limits

- The lecture decks are drafts. Every deck the instructor did not write had a separate AI review, and the findings were fixed. None has had an independent human review. L04 and L05 are the instructor's in-class decks, published unchanged except for the KaTeX path; they have small recorded overflows at projector size.
- Winter 2027: the slides, handouts and notebooks are the ones in the course folders, unchanged except for local libraries, `noindex`, a viewport line and the way back to the lecture page. A page wider than a phone in the course folder is as wide here.
- Pages are marked `noindex`, and `robots.txt` disallows crawling, while the material is in draft.
- A public license has not been chosen yet. Until one is, all rights are reserved.
