# AGENTS.md - Teaching site

Public course material for the instructor's Oakland University courses, published by GitHub Pages from `docs/` in the public repository tianlema-teaching/tianlema-teaching.github.io.

- Read `README.md` first. Edit `src/`, `slides/` and `static/`, never `docs/`; rebuild with `tools/build.py` (add `--slides` after deck edits).
- The Winter 2027 pages (`docs/csi3610/2027-winter/`, `docs/csi4130-5130/2027-winter/`) come from the course folders. Correct the course folder or `tools/import_winter2027.py`, then run the import again; never edit the pages. The course folders are read only from here.
- This repository is public. Assignments and project descriptions may be published (the owner asked for this on 2026-12-27). Never add solutions, answer keys, rubrics for graders, hidden tests, quizzes or their keys, instructor exams, lecture notes and scripts, student information, grades, names or addresses of teaching assistants, meeting links, rooms, credentials or local file paths. Moodle is authoritative for course logistics.
- `tests/test_winter2027.py` compares every published file with the instructor-only files of both courses. Run it where the course folders are; a skipped leak check is not a passed one. Add to its `REVIEWED` list only after looking at the matching text.
- Every Java block in a deck must stay a verbatim excerpt of tested code in `slides/<course>/<term>/java/`. Traces on slides come from running that code.
- Before committing, run the tests, `tools/browser_check.py`, `tools/check_winter2027.py` and, for deck changes, `tools/check_slides.py`. Do not loosen a test to make it pass.
- No push, Pages setting change, DNS change or license decision without the owner's explicit approval. Keep drafts labeled as drafts; do not claim human review that has not happened.
- The instructor's decks (L04, L05) are published unchanged except for the KaTeX path; do not edit them without the owner.
