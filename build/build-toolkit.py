"""Build the SSANZ Trial Tool site: a front page (index.html) plus one linked page per tool.

Each tool is written as a standalone page in src/ (e.g. src/Trial-Entry-Trial-Lists.html). The build
copies it to the site with the shared extras added:
  - a "← Home page · Page N of 5" bar at the top,
  - a "Next step" box before the "Good to know" section,
  - the "Report a problem" section after it (see report_section.py; REPORT_TO = "" leaves it off).
It also writes index.html with one card per tool, in the order of TOOLS.

Usage (from the repository's top folder):
  python3 build/build-toolkit.py buildtest src .   rebuild the TEST pages at the top of this repository from src/
  python3 build/build-toolkit.py checktest src .   rebuild the TEST pages into a temporary folder and compare
  python3 build/build-toolkit.py build src FOLDER  build the REAL pages (for the SSANZ website) into a new folder
  python3 build/build-toolkit.py check src FOLDER  rebuild the real pages and compare them with FOLDER
  python3 build/build-toolkit.py strip FOLDER src  recover src/ from the real pages (the reverse of build)

The TEST pages are the real pages with a TEST banner and heading, linked to the test Hide Draw, and with
made-up numbers instead of a look-up in the real SSANZ Hide Draw record. src/ is always the real version.

Always edit the page in src/ and rebuild; don't edit the built pages by hand.
To add a tool: put its page in src/ and add an entry to TOOLS below (list order = order of use).
"""
import filecmp, html, pathlib, re, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from report_section import add_report, strip_report  # noqa: E402

# ---------------------------------------------------------------------------
# TOOLS: one entry per tool page, in the order users use them (this order sets
# the "Page N of 5" numbers and the order of cards on the home page).
#   src       the source page in src/          out    the page name on the site
#   title     the tool's name                  icon   picture on its card (see ICONS)
#   does      one line on the home page card   need   "Start with:" line on the card
#   own_next  True = the page has its own "Next step" buttons, so no box is added
#   optional  True = the card is labelled "Optional"
# To add a tool: add its page to src/ and a line here, then rebuild.
# ---------------------------------------------------------------------------
TOOLS = [
    dict(src="Trial-Entry-Payment-Split.html", out="payment-split.html", title="Payment Split", own_next=True, icon="pay",
         does="Split your entries into Paid, Part Paid and Not Paid.",
         need="The SSANZ entries download.", optional=True),
    dict(src="Trial-Entry-Email-List.html", out="email-list.html", title="Email List", own_next=True, icon="mail",
         does="Make a list of addresses to paste into the BCC line of an email: everyone, certain trials, one payment group, or after a ballot.",
         need="The SSANZ entries download, or a file saved from Payment Split or Trial Lists.", optional=True),
    dict(src="Trial-Entry-Trial-Lists.html", out="trial-lists.html", title="Trial Lists", own_next=True, icon="lists",
         does="Make a separate tab for each trial, in random order. Come back to it for new entries, withdrawals, making changes to the running order, or a ballot.",
         need="The SSANZ entries download the first time, then your trial spreadsheet."),
    dict(src="Trial-Entry-Documents.html", out="trial-documents.html", title="Trial Documents", own_next=True, icon="print",
         does="Enter the trial details once, then print the running orders, callboards, time steward and judge sheets, judging sheets and certificates.",
         need="Your trial spreadsheet from Trial Lists."),
    dict(src="Trial-Entry-Results-Sheets.html", out="results-sheets.html", title="Results Sheets", own_next=True, icon="results",
         does="Fill in the official SSANZ results spreadsheet for each class, ready for the points and times.",
         need="Your trial spreadsheet, with every trial detail entered in Trial Documents, and the SSANZ results file ZIP."),
]
TITLES = [t["title"] for t in TOOLS]

# Wording used in the added "Next step" boxes (for pages without their own), the
# last step's box, and the note on the home page.
ARRIVE = "Drop the file you just downloaded into it."
LAST_STEP = ("That's the last step.", "Open each results sheet in Excel to check it, then the admin team types in the points and times on the day. Send the finished sheet to SSANZ.")
FRONT_NOTE = "You don't have to use every tool. Steps 1–3 each work on their own with an entries download; Trial Documents needs the file from Trial Lists, and Results Sheets needs the file saved from Trial Documents plus the SSANZ results files zip."

# NAV_CSS / LEAVE_JS / STEP_CSS: styles and script added to every tool page:
# the "Home page" bar, a warning if the user leaves without saving, and the shared
# step-card layout (yellow "action" boxes, white "output" boxes, step bubbles).
NAV_CSS = """
.crumbs { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 6px 16px; font-size: 14px; margin-bottom: -12px; }
.crumbs a { color: var(--accent); font-weight: 700; text-decoration: none; }
.crumbs a:hover { text-decoration: underline; }
.crumbs span { color: var(--muted); }
.nextstep { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px 20px; padding: 16px 18px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.nextstep p { margin: 0; font-size: 15px; color: var(--muted); max-width: 52ch; }
.nextstep p b { color: var(--ink); }
.nextstep a { font-weight: 700; color: var(--accent-ink); background: var(--accent); border-radius: 10px; padding: 10px 16px; text-decoration: none; white-space: nowrap; }
.nextstep a:focus-visible, .crumbs a:focus-visible { outline: 3px solid var(--ink); outline-offset: 2px; }
"""
LEAVE_JS = """  <script>
  /* Tool pages open in the same tab, so warn before leaving a page whose work hasn't been downloaded yet.
     Work starts when a file is chosen or dropped; any download the page makes counts as saved. */
  (function () {
    let unsaved = false;
    document.addEventListener("change", e => { if (e.target && e.target.type === "file" && e.target.files && e.target.files.length) unsaved = true; }, true);
    document.addEventListener("drop", e => { if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) unsaved = true; }, true);
    const click = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () { if (this.hasAttribute("download")) unsaved = false; return click.apply(this, arguments); };
    document.addEventListener("click", e => { if (e.target.closest && e.target.closest("a[download]")) unsaved = false; }, true);
    window.ssanzMarkSaved = () => { unsaved = false; };  // for saves and hand-overs that don't use a download link
    window.addEventListener("beforeunload", e => { if (unsaved) { e.preventDefault(); e.returnValue = ""; } });
  })();
  </script>
"""
# The step-by-step page layout shared by every tool page (Dec 2026 redesign): step strip, step cards,
# yellow "Input required" boxes for anything the user does, white "Output" boxes, save tiles and the Help list.
STEP_CSS = """/* ---- Step-by-step layout (shared pattern for all tool pages) ---- */
.need { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px; border-radius: 12px; background: var(--surface); border: 1px solid var(--line); color: var(--ink); font-size: 15px; margin: 4px 0 0; }
.need .ico { flex: none; width: 22px; height: 22px; color: var(--accent); margin-top: 1px; }
.need b { display: block; }
.ico { width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.steps { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(var(--n, 3), minmax(0, 1fr)); gap: 10px; counter-reset: st; }
.steps li { position: relative; display: grid; gap: 6px; justify-items: center; text-align: center; padding: 14px 10px 12px; border: 2px solid var(--line); border-radius: 14px; background: var(--surface); color: var(--muted); }
.steps .bubble { position: relative; width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center; background: var(--bg); color: var(--muted); }
.steps .bubble .ico { width: 26px; height: 26px; }
.steps .num { font-size: 12px; letter-spacing: .1em; text-transform: uppercase; font-weight: 700; }
.steps .what { font-weight: 700; font-size: 15px; line-height: 1.3; color: var(--ink); }
.steps li.now { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }
.steps li.now .bubble { background: var(--accent); color: var(--accent-ink); }
.steps li.done .bubble { background: var(--accent-soft); color: var(--accent); }
.steps li.done .bubble::after { content: "✓"; position: absolute; right: -4px; bottom: -4px; width: 20px; height: 20px; border-radius: 50%; background: var(--accent); color: var(--accent-ink); font-size: 12px; font-weight: 700; display: grid; place-items: center; }
@media (max-width: 560px) {
  .steps { grid-template-columns: 1fr; }
  .steps li { grid-template-columns: auto 1fr; justify-items: start; text-align: left; align-items: center; column-gap: 12px; padding: 10px 12px; }
  .steps .bubble { grid-row: span 2; width: 40px; height: 40px; }
}
.stepcard { display: grid; gap: 16px; padding: 18px 20px 20px; border: 2px solid var(--line); border-radius: 16px; background: var(--surface); }
.stepcard.now { border-color: var(--accent); box-shadow: 0 0 0 4px var(--accent-soft); }
.stephead { display: flex; align-items: center; gap: 12px; }
.stephead .badge { flex: none; width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--accent-ink); font-family: var(--font-display); font-weight: 700; font-size: 17px; }
.stephead h2 { font-family: var(--font-display); font-size: 21px; margin: 0; line-height: 1.2; }
.stephead .hint { margin: 2px 0 0; color: var(--muted); font-size: 14px; }
.stepcard.locked { background: transparent; border-style: dashed; }
.stepcard.locked .badge { background: var(--line); color: var(--muted); }
.stepcard.locked h2 { color: var(--muted); }
.stepcard.locked .stepbody { display: none !important; }
.stepcard .waiting { margin: 0 0 0 46px; color: var(--muted); font-size: 14px; }
.stepcard:not(.locked) .waiting { display: none; }
.stepbody { display: grid; gap: 16px; }
.stepcard .drop .ico { width: 40px; height: 40px; color: var(--accent); }
.stepcard .drop { border-color: var(--accent); background: var(--accent-soft); }
.stepcard .drop:hover, .stepcard .drop.over { background: var(--surface); }
.stepcard .drop.done { border-style: solid; padding: 16px 20px; }
.stepcard .drop.done .ico { width: 28px; height: 28px; }
button.big { font-size: 17px; padding: 14px 22px; display: inline-flex; align-items: center; gap: 10px; }
button.big .ico { width: 22px; height: 22px; }
.help details { border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.help summary { cursor: pointer; padding: 12px 16px; font-weight: 700; list-style: none; display: flex; justify-content: space-between; gap: 12px; }
.help summary::-webkit-details-marker { display: none; }
.help summary::after { content: "+"; color: var(--accent); font-size: 20px; line-height: 1; }
.help details[open] summary::after { content: "–"; }
.help details > div { padding: 0 16px 14px; color: var(--muted); display: grid; gap: 10px; }
.help details > div p { margin: 0; max-width: 66ch; }
.example-view { pointer-events: none; opacity: .95; }
.example-view .tagline { font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
.tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 560px) { .tiles { grid-template-columns: 1fr; } }
.tile { display: flex; align-items: center; gap: 14px; text-align: left; padding: 18px; border-radius: 14px; border: 2px solid var(--accent); background: var(--surface); color: var(--ink); font-weight: 400; }
.tile .ico { flex: none; width: 30px; height: 30px; color: var(--accent); }
.tile b { display: block; font-family: var(--font-display); font-size: 18px; line-height: 1.25; }
.tile small { display: block; margin-top: 4px; font-size: 14px; color: var(--muted); }
.tile:hover:not(:disabled) { background: var(--accent-soft); }
.tile.go { background: var(--accent); color: var(--accent-ink); }
.tile.go .ico, .tile.go small { color: var(--accent-ink); }
.tile.go:hover:not(:disabled) { filter: brightness(1.1); background: var(--accent); }
.actions-sub { margin: -4px 0 0; }
button.linkish { background: none; border: 0; padding: 0; color: var(--accent); text-decoration: underline; font-weight: 700; font-size: 15px; }
/* Yellow = the user does something here. White = a result to look at. */
:root { --act: #fff3c4; --act-line: #d9a514; --act-ink: #6b4e00; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --act: #3a3112; --act-line: #c9a22a; --act-ink: #f0d27a; } }
:root[data-theme="dark"] { --act: #3a3112; --act-line: #c9a22a; --act-ink: #f0d27a; }
.act { display: grid; gap: 14px; padding: 14px 16px 16px; border: 2px solid var(--act-line); border-radius: 14px; background: var(--act); }
.out { display: grid; gap: 14px; padding: 14px 16px 16px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }
.boxlabel { display: flex; align-items: center; gap: 6px; margin: 0; font-size: 12px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--act-ink); }
.boxlabel .ico { width: 18px; height: 18px; }
.out .boxlabel { color: var(--muted); }
.act .drop { border-color: var(--act-line); background: var(--surface); }
.act .drop:hover, .act .drop.over { background: var(--act); }
.act .drop .ico { color: var(--act-ink); }
.act .namebox, .act .picker { background: var(--surface); border-color: var(--act-line); }
.legend { display: flex; flex-wrap: wrap; gap: 8px 20px; margin: -6px 0 0; font-size: 14px; color: var(--muted); }
.legend span { display: inline-flex; align-items: center; gap: 8px; }
.legend i { width: 22px; height: 16px; border-radius: 5px; display: inline-block; }
.legend .y { background: var(--act); border: 2px solid var(--act-line); }
.legend .w { background: var(--surface); border: 1px solid var(--line); }
.carried { display: flex; gap: 12px; align-items: flex-start; padding: 14px 16px; border-radius: 14px; border: 2px solid var(--accent); background: var(--accent-soft); }
.carried .ico { flex: none; width: 28px; height: 28px; color: var(--accent); }
.carried div { display: grid; gap: 4px; justify-items: start; }
.carried b { font-size: 17px; }
.carried span { color: var(--ink); overflow-wrap: anywhere; }
header .lede { max-width: none; text-wrap: pretty; }
"""
# The Help section: the build puts the "Next step" box just before it, and the
# "Report a problem" section just after it. Every source page must have exactly one.
HELP = '  <section class="help">'


# The "← Home page · Page N of 5" bar for tool number i (counting from 0).
def nav(i):
    return (f'  <nav class="crumbs" aria-label="SSANZ Trial Tool">'
            f'<a href="index.html">← Home page</a>'
            f'<span>Page {i + 1} of {len(TOOLS)}</span></nav>\n' + LEAVE_JS)


# The "Next step" box for tool i, or nothing if the page has its own next-step buttons.
def next_step(i):
    if TOOLS[i].get("own_next"):
        return ""  # the page has its own next-step tiles
    if i + 1 < len(TOOLS):
        n = TOOLS[i + 1]
        return (f'  <aside class="nextstep">\n'
                f'    <p><b>Next step: {html.escape(n["title"])}.</b> {html.escape(n.get("arrive", ARRIVE), quote=False)}</p>\n'
                f'    <a href="{n["out"]}">Open {html.escape(n["title"])} →</a>\n'
                f'  </aside>\n')
    return ('  <aside class="nextstep">\n'
            f'    <p><b>{html.escape(LAST_STEP[0], quote=False)}</b> {html.escape(LAST_STEP[1], quote=False)}</p>\n'
            '    <a href="index.html">Back to the home page</a>\n'
            '  </aside>\n')


def build_tool(text, i):
    """A tool's source page → the page on the site."""
    assert text.count("</style>") == 1 and text.count('<div class="wrap">') == 1 and text.count(HELP) == 1
    text = text.replace("</style>", NAV_CSS + STEP_CSS + "</style>", 1)
    text = text.replace('<div class="wrap">\n', '<div class="wrap">\n' + nav(i), 1)
    text = text.replace(HELP, next_step(i) + "\n" + HELP, 1)
    return add_report(text, TOOLS[i]["title"], TITLES)


def strip_tool(text, i):
    """The reverse of build_tool: a page from the site → its source page."""
    text = strip_report(text)
    for part, by in ((NAV_CSS + STEP_CSS + "</style>", "</style>"), (nav(i), ""), (next_step(i) + "\n" + HELP, HELP)):
        if part not in text:
            raise SystemExit(f"{TOOLS[i]['out']}: the {'step bar' if part == nav(i) else 'next-step box' if HELP in part else 'styles'} "
                             "don't match TOOLS. Update TOOLS to match the site first.")
        text = text.replace(part, by, 1)
    return text


# Small line drawings (SVG) used on the home page cards.
ICONS = {'pay': '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/><path d="M6 15h4"/>', 'mail': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>', 'lists': '<path d="M9 6h11"/><path d="M9 12h11"/><path d="M9 18h11"/><path d="M4 6h.01"/><path d="M4 12h.01"/><path d="M4 18h.01"/>', 'print': '<path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>', 'results': '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/>', 'draw': '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="1.3"/><circle cx="16" cy="16" r="1.3"/><circle cx="12" cy="12" r="1.3"/>'}


def icon(name):
    return f'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


# One tool's card on the home page.
def card(i, t):
    opt = '<span class="opt">Optional</span>' if t.get("optional") else ""
    return f"""      <li>
        <a class="tool" href="{t['out']}">
          <span class="bubble">{icon(t['icon'])}<span class="n">{i + 1}</span></span>
          <span class="body">
            <span class="name">{html.escape(t['title'])} {opt}</span>
            <span class="does">{html.escape(t['does'])}</span>
            <span class="need"><b>Start with:</b> {html.escape(t['need'])}</span>
          </span>
          <span class="open">Open →</span>
        </a>
      </li>"""


# INDEX: the whole home page. __CARDS__ is replaced by the tool cards. Edit the
# wording of the home page here (it has no source file in src/).
INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SSANZ Trial Tool</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=Atkinson+Hyperlegible:wght@400;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root {
  --bg: #f5f6f2; --surface: #ffffff; --ink: #1d2420; --muted: #5d6a62; --line: #d9ded7;
  --accent: #2f6b4f; --accent-ink: #ffffff; --accent-soft: #e3efe8; --warn: #8a5a12;
  --font-display: "Bricolage Grotesque", "Segoe UI", system-ui, sans-serif;
  --font-body: "Atkinson Hyperlegible", "Segoe UI", system-ui, sans-serif;
  --font-mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #141916; --surface: #1c2320; --ink: #e6ebe7; --muted: #9aa8a0; --line: #2f3933;
    --accent: #6fbf95; --accent-ink: #0f1a14; --accent-soft: #213229; --warn: #e0b060; color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #141916; --surface: #1c2320; --ink: #e6ebe7; --muted: #9aa8a0; --line: #2f3933;
  --accent: #6fbf95; --accent-ink: #0f1a14; --accent-soft: #213229; --warn: #e0b060; color-scheme: dark;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--font-body); font-size: 16px; line-height: 1.55; }
.wrap { max-width: 760px; margin: 0 auto; padding-inline: 16px; padding-block: 48px 64px; display: grid; gap: 28px; }
header { display: grid; gap: 10px; }
.eyebrow { font-size: 12px; letter-spacing: .12em; text-transform: uppercase; color: var(--accent); font-weight: 700; margin: 0; }
h1 { font-family: var(--font-display); font-size: clamp(32px, 7vw, 48px); line-height: 1.05; margin: 0; text-wrap: balance; }
.lede { margin: 0; color: var(--muted); font-size: 17px; text-wrap: pretty; }
h2 { font-family: var(--font-display); font-size: 21px; margin: 0 0 4px; }
.sub { margin: 0 0 12px; color: var(--muted); font-size: 15px; }
.ico { width: 26px; height: 26px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.privacy { display: flex; gap: 12px; align-items: flex-start; margin: 0; padding: 14px 16px; border-radius: 14px; border: 2px solid var(--accent); background: var(--accent-soft); font-size: 16px; }
.privacy .ico { flex: none; color: var(--accent); }
.privacy b { display: block; font-size: 17px; }
.tools { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; counter-reset: t; }
.tools li { position: relative; }
.tools li + li::before { content: ""; position: absolute; left: 39px; top: -11px; height: 12px; border-left: 2px dashed var(--line); }
.tool { display: grid; grid-template-columns: auto 1fr auto; gap: 4px 16px; align-items: center; padding: 16px 18px; border: 2px solid var(--line); border-radius: 14px; background: var(--surface); color: var(--ink); text-decoration: none; transition: border-color .15s; }
.tool:hover { border-color: var(--accent); }
.bubble { position: relative; width: 46px; height: 46px; border-radius: 50%; display: grid; place-items: center; background: var(--accent-soft); color: var(--accent); align-self: start; }
.bubble .n { position: absolute; right: -6px; bottom: -6px; width: 22px; height: 22px; border-radius: 50%; background: var(--accent); color: var(--accent-ink); font-size: 12px; font-weight: 700; display: grid; place-items: center; }
.body { display: grid; gap: 3px; min-width: 0; }
.name { font-family: var(--font-display); font-size: 20px; font-weight: 700; }
.opt { font-family: var(--font-body); font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); border: 1px solid var(--line); border-radius: 999px; padding: 1px 8px; vertical-align: middle; }
.does { color: var(--ink); font-size: 15px; }
.need { color: var(--muted); font-size: 14px; }
.need b { color: var(--ink); }
.open { font-weight: 700; color: var(--accent-ink); background: var(--accent); border-radius: 10px; padding: 10px 16px; white-space: nowrap; }
.side h2 { font-family: inherit; font-size: 15px; font-weight: 400; color: var(--muted); margin-bottom: 6px; }
.side .tool { padding: 10px 14px; border-width: 1px; }
.side .bubble { width: 34px; height: 34px; }
.side .bubble .ico { width: 18px; height: 18px; }
.side .name { font-size: 16px; }
.side .does { font-size: 14px; color: var(--muted); }
.side .open { background: transparent; color: var(--accent); border: 1px solid var(--accent); padding: 6px 12px; font-size: 14px; }
a:focus-visible { outline: 3px solid var(--ink); outline-offset: 2px; }
@media (max-width: 560px) {
  .tool { grid-template-columns: auto 1fr; }
  .open { grid-column: 2; justify-self: start; margin-top: 8px; }
}
.legend { display: flex; flex-wrap: wrap; gap: 8px 20px; margin: 0; font-size: 14px; color: var(--muted); }
.legend span { display: inline-flex; align-items: center; gap: 8px; }
.legend i { width: 22px; height: 16px; border-radius: 5px; display: inline-block; }
.legend .y { background: #fff3c4; border: 2px solid #d9a514; }
.legend .w { background: var(--surface); border: 1px solid var(--line); }
.help { border-top: 1px solid var(--line); padding-top: 20px; display: grid; gap: 10px; font-size: 15px; }
.help h3 { font-family: var(--font-display); font-size: 17px; margin: 0; }
.help details { border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.help summary { cursor: pointer; padding: 12px 16px; font-weight: 700; list-style: none; display: flex; justify-content: space-between; gap: 12px; }
.help summary::-webkit-details-marker { display: none; }
.help summary::after { content: "+"; color: var(--accent); font-size: 20px; line-height: 1; }
.help details[open] summary::after { content: "–"; }
.help details > div { padding: 0 16px 14px; color: var(--muted); display: grid; gap: 10px; }
.help details > div p { margin: 0; max-width: 66ch; }
.help a { color: var(--accent); }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <p class="eyebrow">SSANZ</p>
    <h1>Trial Tool</h1>
    <p class="lede">Use these pages, in order, to turn your SSANZ trial entries download into everything you need for your trial.</p>
  </header>

  <p class="legend"><span>On every page:</span><span><i class="y"></i>Yellow boxes: you do something</span><span><i class="w"></i>White boxes: outputs to check</span></p>

  <p class="privacy"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg><span><b>Your files never leave your computer.</b>Nothing is uploaded or stored by these pages. Every file you save goes to your Downloads folder, so always save before you leave a page.</span></p>

  <section class="side">
    <ul class="tools">
      <li>
        <!-- target="_blank" opens Hide Draw in a new tab, so the Trial Tool stays open. Remove it to open in the same tab. -->
        <a class="tool" href="https://ssanz-jdsc.github.io/hide-draw/" target="_blank" rel="noopener">
          <span class="bubble"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="1.3"/><circle cx="16" cy="16" r="1.3"/><circle cx="12" cy="12" r="1.3"/></svg></span>
          <span class="body">
            <span class="name">SSANZ Hide Draw <span class="opt">Only required for Excellent level</span></span>
            <span class="does">Draw the number of hides for each of the 5 Excellent searches either before or soon after entries close. The draw is kept in the SSANZ record and can't be changed. Trial Documents fills it in for you.</span>
            <span class="need"><b>Start with:</b> Trial # and date. Opens in a new tab.</span>
          </span>
          <span class="open">Open →</span>
        </a>
      </li>
    </ul>
  </section>

  <section>
    <h2>The steps, in order</h2>
    <p class="sub">Click a step to open it. Each page passes your file on to the next one for you.</p>
    <ol class="tools">
__CARDS__
    </ol>
  </section>

  <section class="help">
    <h3>Help</h3>
    <details>
      <summary>Your trial spreadsheet and version numbers</summary>
      <div><p>Trial Lists turns the entries download into your trial spreadsheet, and every page after it works on that file. Each save is the next version, named like “Nov 26 Trial Data Version 04 (12 Nov)”. <b>Always use the highest version number</b>, unless you want to go back to an earlier copy. Keep it for at least 12 months, stored securely.</p></div>
    </details>
    <details>
      <summary>Use Excel, not Numbers or Google Sheets</summary>
      <div><p>All changes are made in these pages, so you shouldn't need to edit the file yourself. To open it, use Excel or free Excel for the web (<a href="https://excel.cloud.microsoft" target="_blank" rel="noopener">excel.cloud.microsoft</a>, opens in a new tab). Numbers and Google Sheets can damage the file. Old .xls files need saving as .xlsx in Excel first.</p></div>
    </details>
    <details>
      <summary>New entries and changes after printing</summary>
      <div><p>Open Trial Lists with your trial spreadsheet and choose <b>Make changes</b>. If you've already started printing, use <b>Save and open in Trial Lists for late changes</b> at the end of Trial Documents. When you come back, Trial Documents lists what may need reprinting.</p></div>
    </details>
    <details>
      <summary>What you need to use these pages</summary>
      <div><p>Any web browser on a computer, with internet to load the page. Nothing to install, and no account or login. The work happens on your computer.</p></div>
    </details>
  </section>
</div>
</body>
</html>
"""


# Build index.html: the home page with one card per tool.
def front_page():
    cards = "\n".join(card(i, t) for i, t in enumerate(TOOLS))
    return add_report(INDEX.replace("__CARDS__", cards), "", TITLES)


# Build every tool page from src/ into the out folder, plus the home page.
def build(src, out):
    src, out = pathlib.Path(src), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(TOOLS):
        text = (src / t["src"]).read_text(encoding="utf-8")
        (out / t["out"]).write_text(build_tool(text, i), encoding="utf-8", newline="\n")
    (out / "index.html").write_text(front_page(), encoding="utf-8", newline="\n")


# The reverse of build: recover the src/ pages from the built site pages.
def strip(site, src):
    site, src = pathlib.Path(site), pathlib.Path(src)
    src.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(TOOLS):
        text = (site / t["out"]).read_text(encoding="utf-8")
        (src / t["src"]).write_text(strip_tool(text, i), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# TEST pages: changes made to every built page for the test site. Each change must
# be found the expected number of times, so a test page can never quietly keep a
# link to the real Hide Draw or its record.
# ---------------------------------------------------------------------------
REAL_DRAW = "https://ssanz-jdsc.github.io/hide-draw/"
TEST_DRAW = "https://ssanz-jdsc.github.io/hide-draw-test/"
TEST_BANNER = """  <p class="testbanner" role="note"><b>TEST VERSION.</b> For trying out changes only. Don't use it for a real trial: use the Trial Tool on the SSANZ website.</p>
"""
TEST_CSS = """.testbanner { margin: 0; padding: 12px 14px; border-radius: 10px; border: 2px solid #b3261e; background: #fde7e5; color: #1d2420; font-size: 15px; }
.testbanner b { color: #b3261e; }
"""
TEST_LOOKUP = """const res = { json: async () => ({ ok: true, draw: { id: "PRACTICE (made-up numbers)", trial: no,
      searches: [["Containers", 3], ["Interior", 3], ["Exterior", 2], ["Vehicle", 1], ["5th search", 3]].map(([name, hides]) => ({ name, hides })) } }) };"""


def make_test(text, name):
    def swap(a, b, times):
        nonlocal text
        if text.count(a) != times:
            raise SystemExit(f"{name}: expected {times} × “{a[:60]}”, found {text.count(a)}. Update make_test.")
        text = text.replace(a, b)
    documents = name == "trial-documents.html"
    if name == "index.html":
        swap("<title>SSANZ Trial Tool</title>", "<title>Trial Tools Test Platform</title>", 1)
        swap("<h1>Trial Tool</h1>", "<h1>Trial Tools Test Platform</h1>", 1)
    else:
        swap("<title>", "<title>TEST – ", 1)
        swap("<h1>", "<h1>TEST – ", 1)
    swap("  <header>\n", TEST_BANNER + "  <header>\n", 1)
    text = text.replace("</style>", TEST_CSS + "</style>", 1)
    swap(REAL_DRAW, TEST_DRAW, 2 if documents else 1 if name == "index.html" else 0)
    if documents:
        swap("const res = await fetch(`${HIDE_DRAW.script}?action=lookup&trial=${encodeURIComponent(no)}`);", TEST_LOOKUP, 1)
        text, n = re.subn(r'script: "https://script\.google\.com/[^"]+"', 'script: "practice"', text)
        if n != 1:
            raise SystemExit(f"{name}: the Hide Draw script address wasn't found once. Update make_test.")
    if "script.google.com" in text:
        raise SystemExit(f"{name}: still contains a Google script address.")
    return text


def build_test(src, out):
    build(src, out)
    for n in ["index.html"] + [t["out"] for t in TOOLS]:
        p = pathlib.Path(out) / n
        p.write_text(make_test(p.read_text(encoding="utf-8"), n), encoding="utf-8", newline="\n")


def check(src, site, build=build):
    """Rebuild into a temporary folder and list any page that differs from the site."""
    with tempfile.TemporaryDirectory() as tmp:
        build(src, tmp)
        names = ["index.html"] + [t["out"] for t in TOOLS]
        bad = [n for n in names if not filecmp.cmp(pathlib.Path(tmp) / n, pathlib.Path(site) / n, shallow=False)]
    print("All pages match the sources." if not bad else "These pages differ from a fresh build: " + ", ".join(bad))
    return not bad


if __name__ == "__main__":
    cmd, a, b = (sys.argv[1:4] + [None] * 3)[:3]
    if cmd == "build" and a and b:
        build(a, b)
    elif cmd == "buildtest" and a and b:
        build_test(a, b)
    elif cmd == "checktest" and a and b:
        sys.exit(0 if check(a, b, build_test) else 1)
    elif cmd == "strip" and a and b:
        strip(a, b)
    elif cmd == "check" and a and b:
        sys.exit(0 if check(a, b) else 1)
    else:
        sys.exit(__doc__)
