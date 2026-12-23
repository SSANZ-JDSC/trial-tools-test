# SSANZ Trial Tool

Web pages that turn an SSANZ trial entries download (Excel or CSV) into the lists, documents and results sheets a trial needs. Trial organisers ("users") open a page in their browser, drop in their spreadsheet and download the result. Nothing is installed and nothing is uploaded.

**This repository is the TEST site** (https://ssanz-jdsc.github.io/trial-tools-test/), served by GitHub Pages. Its pages carry a TEST banner, link to the test Hide Draw and never contact the real SSANZ Hide Draw record. The real tools are on the SSANZ organisation website, which doesn't update by itself: build the real pages (see "Test pages and real pages") and upload them there. **Never upload the pages at the top of this repository to the SSANZ website.**

**Web addresses**

| Page | Test version (this repository) |
|---|---|
| Home page | https://ssanz-jdsc.github.io/trial-tools-test/ |
| 1. Payment Split | https://ssanz-jdsc.github.io/trial-tools-test/payment-split.html |
| 2. Email List | https://ssanz-jdsc.github.io/trial-tools-test/email-list.html |
| 3. Trial Lists | https://ssanz-jdsc.github.io/trial-tools-test/trial-lists.html |
| 4. Trial Documents | https://ssanz-jdsc.github.io/trial-tools-test/trial-documents.html |
| 5. Results Sheets | https://ssanz-jdsc.github.io/trial-tools-test/results-sheets.html |
| Hide Draw (test) | https://ssanz-jdsc.github.io/hide-draw-test/ |

The **real** Trial Tool is https://www.scentsports.nz/login/trialtools/index.html (log-in needed) and the **real** Hide Draw is https://ssanz-jdsc.github.io/hide-draw/.

Last updated: December 2026.

## The tools

| Step | Page | What it does | Output |
|---|---|---|---|
| – | `index.html` | Front page: lists the tools in order of use | – |
| 1 | `payment-split.html` | Splits entries into Paid, Part Paid and Not Paid, and shows who still owes | Same spreadsheet + 3 tabs |
| 2 | `email-list.html` | One email per person (all entries, or only chosen trials), ready for BCC | Same spreadsheet + Emails tab |
| 3 | `trial-lists.html` | Starts the trial spreadsheet: locked copy of the download, a Master List for new entries and withdrawals, and one randomly ordered tab per trial. Dropped in again later, it applies changes to the trial tabs and can change a tab's running order (move ticked dogs to the top or bottom, up or down, or to a given place) | The trial spreadsheet (.xlsx) |
| 4 | `trial-documents.html` | Running orders, callboards, time stewards' and judges' sheets (Word), judging sheets and certificates (PDF) | .docx and .pdf files, plus the trial spreadsheet with its settings saved |
| 5 | `results-sheets.html` | Fills in the official SSANZ results spreadsheet for each class (organisation, date, venue, Trial #, judges, dogs) | One .xlsx per class |

Steps 1 and 2 can be used at any time on an entries download. Steps 3 to 5 work on one growing trial spreadsheet, which the user keeps and drops back into the next tool.

## How it works

- **Static pages only.** Each page is a single HTML file with its styles and script inline. There is no server code (apart from the separate SSANZ Hide Draw, below), database, build step on the server, login, cookies or analytics, and no browser storage apart from the brief hand-over below.
- **All processing happens in the visitor's browser.** Files are read with the File API and results are downloaded as files the page creates (`blob:` links). No data leaves the computer, so the pages never see or keep anyone's entries.
- **Continuing to the next step without re-dropping the file.** Trial Lists ("Download and continue to Trial Documents"), Trial Documents ("Save and continue to Results Sheets", "Save and open in Trial Lists for late changes") and the Trial Documents stops that point to Trial Lists download the spreadsheet as usual, then replace the page with the next step in the same tab. While the page switches, the .xlsx waits in that tab's `sessionStorage` (one key, `ssanzTrialToolsHandover`); the next page reads it and deletes it straight away and opens it as if it had been dropped in. A left-over copy older than 5 minutes is deleted unread the next time any of these pages opens in the tab, and sessionStorage is cleared when the tab closes. If storage fails (too big, or blocked), the next page opens and asks for the file that just downloaded. The code is the `HANDOVER` block, kept identical in the three pages.
- **One exception: SSANZ Hide Draw.** Excellent hides are drawn with the separate SSANZ Hide Draw tool (https://ssanz-jdsc.github.io/hide-draw/, its own repository), which keeps every draw in a Google Sheet through a Google Apps Script web app. In Trial Documents, **Get hides from SSANZ Hide Draw** sends only the class's Trial # to that web app and fills in the hides from the answer. No entries or personal details are sent. The addresses are in `HIDE_DRAW` near the top of the Trial Documents script.
- **Saving progress lives in the user's own spreadsheet**, not on a server. Trial Lists adds a "Tool Settings" tab holding the tools' settings as JSON (with a check value, so edits made outside the tools are noticed). Later tools read it back, so users can stop between steps and carry on later.
- **Libraries** are loaded from cdnjs, pinned to these versions:
  - ExcelJS 4.4.0 (reading and writing .xlsx): Payment Split, Email List, Trial Lists, Trial Documents
  - PapaParse 5.4.1 (reading CSV): Payment Split, Email List, Trial Lists
  - JSZip 3.10.1 (building Word files; editing the SSANZ results sheet without re-saving it through a library): Trial Documents, Results Sheets
- **Fonts** come from Google Fonts (Bricolage Grotesque, Atkinson Hyperlegible, IBM Plex Mono). The handwriting-style font printed on certificates (Kalam, SIL Open Font Licence) is embedded in `trial-documents.html`.
- The pages need an internet connection to load the libraries and fonts. They're written for current versions of Chrome, Edge, Firefox and Safari, on computers and phones; so far they've been checked mainly in Chrome.

## Hosting the tools on another website

1. Build the real pages with `python3 build/build-toolkit.py build src real` and copy the six `.html` files from the `real` folder (`index.html` and the five tool pages) into one folder on the site. Don't copy the ones at the top of this repository: they are the TEST pages. They link to each other with relative links, so keep them together and keep the file names.
2. Serve them as ordinary `text/html` over HTTPS. Nothing else is needed: no server settings, redirects or other file types.
3. If the site sends a **Content Security Policy**, it must allow:

   | Directive | Allow |
   |---|---|
   | `script-src` | `https://cdnjs.cloudflare.com` and `'unsafe-inline'` (every page has inline scripts) |
   | `style-src` | `https://fonts.googleapis.com` and `'unsafe-inline'` (inline styles) |
   | `font-src` | `https://fonts.gstatic.com` |
   | `img-src` | `'self' blob:` (the logo preview in Trial Documents) |
   | `frame-src` | `blob:` (the PDF preview in Trial Documents) |
   | `connect-src` | `https://script.google.com` and `https://script.googleusercontent.com` (Trial Documents looking up an Excellent hide draw) |

   If the site's policy can't allow inline scripts, the simplest option is to relax the policy for this one folder.
4. Open each page once after copying it and drop in a test file (see "Testing" below) to check the libraries load.

The folders `src/` and `build/` are only needed to change the tools. They don't need to be on the live site.

## What's in this repository

```
index.html, *-*.html   The site: built pages, served by GitHub Pages
src/                   The source page for each tool (the page without the shared site extras)
build/                 The build script that turns src/ into the site pages
README.md              This file
```

### The site extras added by the build

Each tool is written as a standalone page in `src/`. The build (`build/build-toolkit.py`) copies it to the site and adds:

- a bar at the top: "← Home page" and "Page N of 5";
- a "Next step" box before the "Good to know" section, pointing to the next tool;
- a "Found a problem? Report it" section at the bottom (from `build/report_section.py`), currently switched off (`REPORT_TO = ""`). To turn it back on, set `REPORT_TO` to a contact address and rebuild.

It also writes `index.html`, with one card per tool in the order of the `TOOLS` list.

### Test pages and real pages

`src/` always holds the real version. The build makes either set from it:

- `python3 build/build-toolkit.py buildtest src .` rebuilds the TEST pages at the top of this repository.
- `python3 build/build-toolkit.py build src real` makes the real pages, for the SSANZ website, in a folder called `real` (not kept in the repository).

### Changing a tool

Edit the page in `src/` and rebuild. Don't edit the built pages at the top of the repository by hand: the next build overwrites them.

From the repository's top folder (needs Python 3.10 or later; no packages to install):

```
python3 build/build-toolkit.py buildtest src .   # rebuild every TEST page from src/
python3 build/build-toolkit.py checktest src .   # confirm the TEST pages match a fresh build
python3 build/build-toolkit.py build src real    # make the real pages for the SSANZ website
python3 build/build-toolkit.py strip real src    # the reverse: recover src/ from the real pages
```

- To change a tool's card on the front page, the step order or the "Next step" wording, edit `TOOLS` (and `LAST_STEP`, `FRONT_NOTE`) at the top of `build-toolkit.py`.
- To add a tool, put its page in `src/` and add an entry to `TOOLS` (list order = order of use). Its page needs exactly one `<style>` block, one `<div class="wrap">` and one `<section class="help">`, which is where the build adds the extras.
- Settings that change from time to time are near the top of each tool's script, for example the list of SSANZ organisations and their Org Ref IDs (in both Trial Documents and Results Sheets; keep the two lists the same), regulation search times, and the layout of each printed document.

### Comments in the code

Every source page starts with a plain-English summary: what the page does, how the file is laid out, and where to make common changes (the settings names to search for). Sections and functions throughout have short notes explaining what they do and why. Blocks marked "keep the same as …" are copied in other tools and must be changed together. When you change the code, update the nearby comments too, and add comments to new code in the same style.

## Data and privacy

The entries download contains personal details (names, email addresses, dog details and payment status). The tools are designed so that this never leaves the user's computer: no upload, no server, and nothing kept in the browser (the hand-over between steps holds the file in the tab only while the page switches). Users are told to keep the trial spreadsheet for at least 12 months, stored securely and not on a shared computer.

The example data shown on each page before a file is dropped is made up.

## Testing

Each page shows a made-up example as soon as it opens, so it can be checked without real data. To test properly, use an entries download from a past trial (not shared outside the trial's organisers), and follow the steps on the front page in order.

Status in October 2026: being tested by several users. Still to be checked: the spreadsheets in every program users have (Windows Excel, Excel for Mac, Excel for the web, Google Sheets), the Word files in Microsoft Word, the results sheets in Excel, and certificates printed on the real SSANZ cards.
