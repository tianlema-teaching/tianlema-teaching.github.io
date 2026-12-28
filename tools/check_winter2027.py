"""Open every Winter 2027 page in headless Chrome: laptop (1440x900), phone (390x844), and from disk (file://).

Fails on: a page error or console error, a request to another host, a missing file, a formula that does not render,
a course page without exactly one h1 or that scrolls sideways, and slides that do not start.
Slides: on every lecture page the "Start slides" button is clicked (web and file://); the slides must open on top of
the page in full screen, show the number of slides the page names, move with the arrow key, and one press of Q must
return to the page. On both course homes this is repeated for every class of the term with ?date=. Every slide of the
CSI 3610 viewer is drawn once, and every AI deck is also opened as one page. Videos: every poster on a lecture page is
clicked and its player must run in place. Interactive pictures: each one of a lecture page is opened, one step must
change it, and Q must return; on slides that offer a film or a picture, the key V or I
must open it and Q must return to the slide.

Usage: .venv/bin/python tools/check_winter2027.py [--jobs 8] [--only TEXT]     Report: reports/winter2027.json
On an idle Mac run it under `caffeinate -dimsu`.
"""
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import functools
import http.server
import json
import multiprocessing
import os
import re
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# Headless Chrome on a Mac needs both options for real full screen.
CHROME_ARGS = ["--disable-gpu-vsync", "--disable-features=CADisplayLink"]
SIZES = {"laptop": (1440, 900), "phone": (390, 844)}
SETTLE = """async () => {
  if (document.querySelector('script[src*="mathjax"]')) { for (let i = 0; i < 200 && !window.MathJax?.startup?.promise; i++) await new Promise(r => setTimeout(r, 50)); await window.MathJax?.startup?.promise; }
  await document.fonts.ready; await new Promise(r => setTimeout(r, 60));
}"""
BAD_MATH = "document.querySelectorAll('mjx-merror, [data-mml-node=\"merror\"], .katex-error').length"
RAW_MATH = r"""() => { const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n, found = [];
  while (n = walk.nextNode()) if (/\\\(|\\\[|\\(frac|dfrac|Theta|Omega|log|cdot|sqrt|sum|infty|leq?|geq?)\b/.test(n.data) && !n.parentElement.closest('script,style,noscript,code,pre,textarea,mjx-container,.katex')
    && n.parentElement.getClientRects().length) found.push(n.data.trim().slice(0, 60)); return found.slice(0, 3); }"""
SLIDES = """() => { try { return typeof state !== 'undefined' && state.slides ? [state.slides.length, state.currentSlideIndex] : window.viewer ? [viewer.S.slides.length, viewer.S.i] : null; } catch { return null; } }"""
DRAW_ALL = """async () => { const raw = %s;
  for (let i = 0; i < state.slides.length; i++) { renderSlide(i); let left = [];
    for (let k = 0; k < 60; k++) { await new Promise(r => setTimeout(r, 20)); left = raw(); if (!left.length) break; }
    if (left.length || document.querySelector('.katex-error')) return 'slide ' + (i + 1) + ': formula not drawn ' + left[0]; }
  await new Promise(r => setTimeout(r, 150)); return ''; }""" % RAW_MATH


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
    def copyfile(self, source, outputfile):
        try: super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError): pass            # the page was left before the file was sent


def jobs_list(only: str) -> list[dict]:
    files = json.loads((ROOT / "imports" / "winter2027.json").read_text(encoding="utf-8"))["files"]
    jobs = []
    for name, record in files.items():
        if not name.endswith(".html") or only not in name: continue
        for where, size in (("web", "laptop"), ("web", "phone"), ("disk", "laptop")):
            jobs.append({"name": name, "kind": record["kind"], "where": where, "size": size, "do": "open"})
        if name.endswith("/slides.html"):
            jobs.append({"name": name, "kind": record["kind"], "where": "web", "size": "laptop", "do": "draw" if "csi3610" in name else "handout"})
        if re.search(r"/lectures/[^/]+/index\.html$", name):
            jobs += [{"name": name, "kind": "page", "where": w, "size": "laptop", "do": "start"} for w in ("web", "disk")]
        if re.search(r"/lectures/[^/]+/index\.html$", name) and "data-video=" in (DOCS / name).read_text(encoding="utf-8"):
            jobs += [{"name": name, "kind": "page", "where": w, "size": s, "do": "videos"} for w, s in (("web", "laptop"), ("disk", "laptop"), ("web", "phone"))]
        text = (DOCS / name).read_text(encoding="utf-8") if "/lectures/" in name else ""
        if 'id="pictures"' in text:
            jobs += [{"name": name, "kind": "page", "where": w, "size": s, "do": "pictures"} for w, s in (("web", "laptop"), ("disk", "laptop"), ("web", "phone"))]
        if "data-tries=" in text:
            jobs.append({"name": re.sub(r"slides\.html$", "index.html", name), "kind": "page", "where": "web", "size": "laptop", "do": "tries"})
        if name.endswith("/2027-winter/index.html"):
            jobs += [{"name": name, "kind": "page", "where": w, "size": s, "do": "classes"} for w, s in (("web", "laptop"), ("disk", "laptop"), ("web", "phone"))]
    if "index.html" in only or not only:
        jobs += [{"name": "index.html", "kind": "page", "where": w, "size": s, "do": "open"} for w, s in (("web", "laptop"), ("web", "phone"), ("disk", "laptop"))]
    return jobs


def start_and_return(page, button, expected, problems, full=True):
    """Click a button that starts slides; check them; press Q; the page must be back."""
    button.click()
    page.wait_for_selector(".stage iframe", timeout=5000)
    frame = page.query_selector(".stage iframe").content_frame()
    for _ in range(200):
        got = frame.evaluate(SLIDES)
        if got and got[0]: break
        page.wait_for_timeout(50)
    else:
        problems.append("slides did not start"); return
    if expected and got[0] != expected: problems.append(f"{got[0]} slides, the page says {expected}")
    if full and not page.evaluate("!!document.fullscreenElement"): problems.append("slides are not in full screen")
    first = got[1]
    frame.evaluate("document.activeElement && document.activeElement.blur()")
    for _ in range(80):                      # the arrow shows one step at a time; the slide number moves after the last step
        page.keyboard.press("ArrowRight"); page.wait_for_timeout(30)
        if frame.evaluate(SLIDES)[1] > first: break
    else: problems.append("the arrow key does not move the slides")
    page.keyboard.press("q")
    try: page.wait_for_selector(".stage", state="detached", timeout=3000)
    except Exception: problems.append("Q does not return to the page")
    if page.evaluate("!!document.fullscreenElement"):
        page.wait_for_timeout(400)
        if page.evaluate("!!document.fullscreenElement"): problems.append("still in full screen after Q")


def ready(frame, page, what, problems):
    """The player of a video or picture is running: it has drawn something and shows no message."""
    for _ in range(240):
        try:
            if frame.evaluate(what): break
        except Exception: pass                                           # the frame is still loading
        page.wait_for_timeout(50)
    else: problems.append("does not start: " + frame.url.split("/")[-1][:60]); return False
    if text := frame.evaluate("document.getElementById('problem')?.textContent || ''"): problems.append("message: " + text[:120])
    return True


def play_videos(page, problems):
    for i in range(page.locator("button[data-video]").count()):
        button = page.locator("button[data-video]").first
        title = button.get_attribute("data-name")
        button.scroll_into_view_if_needed(); button.click()
        frame = page.locator(".video-frame iframe").nth(i).element_handle().content_frame()
        if ready(frame, page, "typeof index === 'number' && index > 3", problems):
            frame.evaluate("document.getElementById('play').textContent.match(/pause/i) && document.getElementById('play').click()")
        if problems: problems[-1] = f"{title}: {problems[-1]}"; return


def use_picture(page, frame, problems):
    if not ready(frame, page, "!!window.picture", problems): return
    before = frame.evaluate("JSON.stringify(picture.get())")
    steps = frame.evaluate("picture.seen.steps")
    if steps:
        frame.evaluate("document.activeElement && document.activeElement.blur()"); page.keyboard.press("ArrowRight")
        for _ in range(60):
            if frame.evaluate("JSON.stringify(picture.get())") != before: break
            page.wait_for_timeout(50)
        else: problems.append("a step changes nothing")
    if not frame.evaluate("document.getElementById('note').textContent.length > 10"): problems.append("no sentence under the picture")
    if frame.evaluate("document.documentElement.scrollWidth > innerWidth + 1"): problems.append("the picture scrolls sideways")


def open_pictures(page, job, problems):
    links = page.locator(".pictures h3 a[data-stage]")
    for i in range(links.count()):
        title = links.nth(i).inner_text(); links.nth(i).click()
        page.wait_for_selector(".stage iframe", timeout=5000)
        use_picture(page, page.query_selector(".stage iframe").content_frame(), problems)
        if job["size"] == "phone": page.locator(".stage .back").click()
        else: page.keyboard.press("q")
        try: page.wait_for_selector(".stage", state="detached", timeout=3000)
        except Exception: problems.append("does not return to the page")
        if problems: problems[-1] = f"{title}: {problems[-1]}"; return


def tries_on_slides(page, problems):
    page.locator("a.btn.primary.big").click(); page.wait_for_selector(".stage iframe", timeout=5000)
    slides = page.query_selector(".stage iframe").content_frame()
    if not ready(slides, page, "(" + SLIDES + ")()?.[0] > 0", problems): return
    for number, _, title, letter in slides.evaluate("JSON.parse(document.querySelector('script[data-tries]').dataset.tries)"):
        for _ in range(40):                                              # a slide that is still moving in does not listen
            slides.evaluate("n => typeof navigateTo === 'function' ? navigateTo(n - 1) : viewer.go(n - 1)", number)
            page.wait_for_timeout(100)
            if slides.evaluate(SLIDES)[1] == number - 1: break
        page.wait_for_timeout(400)
        if f"{'Watch' if letter == 'V' else 'Try it'}: {title}" not in slides.evaluate("[...document.querySelectorAll('.course-try a')].map(a => a.textContent)"): problems.append(f"slide {number} does not offer {title}"); return
        page.keyboard.press(letter.lower()); page.wait_for_timeout(100)
        frames = page.query_selector_all(".stage iframe")
        if len(frames) != 2: problems.append(f"slide {number}: the key {letter} does not open {title}"); return
        ready(frames[1].content_frame(), page, "!!window.picture" if letter == "I" else "typeof index === 'number' && index > 3", problems)
        page.keyboard.press("q"); page.wait_for_timeout(100)
        if len(page.query_selector_all(".stage iframe")) != 1 or slides.evaluate(SLIDES)[1] != number - 1: problems.append(f"slide {number}: Q does not return to the slide"); return


def run(line, base, report):
    """One worker takes the next job from the line until none is left: one browser with one tab per size, used again for every page. On a Mac without an active display,
    Chrome quits when a tab is closed and may hang when it is told to close. So the worker writes its results and ends
    at once; Chrome ends with it."""
    from playwright.sync_api import sync_playwright
    out, problems = [], []
    with sync_playwright() as pw:
        tabs = {}
        def guard(route):
            url = urlsplit(route.request.url)
            if url.scheme in ("http", "https", "ws", "wss") and url.hostname != "127.0.0.1":
                problems.append("request to another host: " + route.request.url[:160]); return route.abort()
            return route.continue_()
        def start():
            browser = pw.chromium.launch(executable_path=CHROME, args=CHROME_ARGS)
            for size, (w, h) in SIZES.items():
                page = tabs[size] = browser.new_context(viewport={"width": w, "height": h}, has_touch=size == "phone", is_mobile=size == "phone").new_page()
                page.on("pageerror", lambda e: problems.append("page error: " + str(e)[:200]))
                page.on("console", lambda m: m.type == "error" and problems.append("console: " + m.text[:200]))
                page.on("requestfailed", lambda r: "ERR_ABORTED" not in (r.failure or "") and problems.append(f"failed: {r.url[-120:]} {r.failure}"))
                page.on("response", lambda r: r.status >= 400 and problems.append(f"HTTP {r.status}: {r.url[-120:]}"))
                page.route("**/*", guard)
        start()
        restarts = 0
        while (job := line.get()) is not None:
            began = time.time()
            for attempt in (1, 2):                                       # Chrome may die under load: start it again and repeat the page once
                page = tabs[job["size"]]
                problems.clear()
                note = check(page, job, (base if job["where"] == "web" else DOCS.as_uri()) + "/" + job["name"], problems)
                try: page.goto("about:blank"); break
                except Exception:
                    if attempt == 2: problems.append("Chrome died twice on this page")
                    restarts += 1; start()
            out.append({**job, "seconds": round(time.time() - began, 1), "problems": sorted(set(problems)), **({"note": note} if note else {})})
        if out: out[-1]["restarts"] = restarts
        Path(report).write_text(json.dumps(out), encoding="utf-8")
        os._exit(0)


def check(page, job, address, problems) -> str:
    note = ""
    try:
        if job["do"] == "classes":
            page.goto(address)
            cards = page.evaluate("[...document.querySelectorAll('#next article')].map(a => [a.dataset.date, !!a.querySelector('a[data-stage]')])")
            rows = page.evaluate("document.querySelectorAll('.schedule tr[data-date]').length")
            if rows != len(cards) - 1: problems.append(f"{rows} schedule rows, {len(cards)} cards")
            for date, slides in cards:
                if date.startswith("9999"): continue
                page.goto(address + "?date=" + date)
                card = page.locator("#next article:visible")
                if card.count() != 1 or card.get_attribute("data-date") != date: problems.append(f"{date}: wrong card"); continue
                if page.locator(f'tr.is-next[data-date="{date}"]').count() != 1: problems.append(f"{date}: row not marked")
                if slides and job["size"] == "laptop":
                    before = len(problems)
                    start_and_return(page, card.locator("a.btn.primary.big"), 0, problems)
                    problems[before:] = [f"{date}: {x}" for x in problems[before:]]
        else:
            page.goto(address + ("?handout" if job["do"] == "handout" else ""), wait_until="load")
            page.evaluate(SETTLE)
            if bad := page.evaluate(BAD_MATH): problems.append(f"{bad} formulas do not render")
            if raw := page.evaluate(RAW_MATH): problems.append(f"formula shown as text: {raw}")
            if job["kind"] == "page":
                if (n := page.locator("h1").count()) != 1: problems.append(f"{n} h1 elements")
                if page.evaluate("document.documentElement.scrollWidth") > SIZES[job["size"]][0] + 1: problems.append("scrolls sideways")
            elif page.evaluate("document.documentElement.scrollWidth") > SIZES[job["size"]][0] + 1: note = "wider than the screen"
            if job["name"].endswith("/slides.html") and job["do"] == "open":
                page.wait_for_function("(" + SLIDES + ")()?.[0] > 0", timeout=15000)
            if job["do"] == "draw" and (text := page.evaluate(DRAW_ALL)): problems.append(text)
            if job["do"] == "handout":
                page.wait_for_timeout(1500)
                if bad := page.evaluate(BAD_MATH): problems.append(f"{bad} formulas do not render")
            if job["do"] == "start":
                said = int(re.search(r"(\d+) slides\.", page.inner_text("main"))[1])
                start_and_return(page, page.locator("a.btn.primary.big"), said, problems)
            if job["do"] == "videos": play_videos(page, problems)
            if job["do"] == "pictures": open_pictures(page, job, problems)
            if job["do"] == "tries": tries_on_slides(page, problems)
    except Exception as error:
        problems.append("check stopped: " + str(error).splitlines()[0][:200])
    return note


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8); ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DOCS)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    jobs, began = jobs_list(args.only), time.time()
    long = ["classes", "videos", "pictures", "tries"]                   # the long ones first, so that no worker is left alone with one
    jobs.sort(key=lambda j: (long.index(j["do"]) if j["do"] in long else 9, "/lectures/" in j["name"]))
    with tempfile.TemporaryDirectory() as tmp:
        many = multiprocessing.get_context("spawn"); line = many.Queue()
        for job in jobs + [None] * args.jobs: line.put(job)
        parts = [(line, base, f"{tmp}/{i}.json") for i in range(args.jobs)]
        workers = [many.Process(target=run, args=part) for part in parts]
        for w in workers: w.start()
        for w in workers: w.join()
        results = [r for *_, report in parts if Path(report).is_file() for r in json.loads(Path(report).read_text(encoding="utf-8"))]
    server.shutdown()
    errors = [r for r in results if r["problems"]]
    if len(results) != len(jobs): errors.append({"name": "(all)", "problems": [f"only {len(results)} of {len(jobs)} checks ran"]})
    wide = sorted({r["name"] for r in results if r.get("note")})
    summary = {"status": "fail" if errors else "pass", "checks": len(results), "pages": len({r["name"] for r in results}),
               "lectures_started": len({r["name"] for r in results if r["do"] == "start"}), "seconds": round(time.time() - began), "chrome_restarts": sum(r.get("restarts", 0) for r in results),
               "course_files_wider_than_a_phone": wide, "errors": errors}
    if not args.only:
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports" / "winter2027.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({**summary, "errors": errors[:40], "course_files_wider_than_a_phone": len(wide)}, indent=1))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
