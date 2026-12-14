# Launch check

The pass that makes sure nothing embarrassing is live: once before the video
([issue 34](https://github.com/vredchenko/dance-of-the-fool/issues/34)), and again
before any release that matters. About ten minutes of automation, then half an
hour with a phone.

## 1. Run the automated check

**From GitHub:** Actions → *Launch check* → *Run workflow*. It checks the live
site and the latest release, on Chromium, Firefox and WebKit, and fails if
anything fails. The run summary lists the findings; the run's artifact holds the
reports and screenshots.

The same workflow runs on pull requests that touch `webui/`, `book/` or `tools/`,
against a build of the branch instead. There it only reports, so a candidate can
be checked before it goes live.

**Locally:**

```bash
cd tools/launch-check && npm ci && npx playwright install chromium firefox webkit
```

```bash
node site.mjs                               # the live site
```

```bash
node site.mjs --dist ../../webui/dist       # a local build made with BASE_PATH=/dance-of-the-fool/
```

```bash
uv run --frozen --extra pdf-tools python tools/launch-check/downloads.py --epubcheck path/to/epubcheck.jar
```

Reports and screenshots go to `dist/launch-check/`. `downloads.py --dir DIR`
checks files you built yourself. EPUBCheck needs Java; `pip install epubcheck`
bundles the jar, as the release workflow does.

### What it covers

| Area | Checked automatically | Still by hand |
|------|----------------------|---------------|
| Reader | Landing, a chapter page and `/about/`: fit the screen, header and bottom-bar controls reachable, no script errors or failed requests. Search, the settings menu (header gear or compact menu), side-by-side, dark mode (header button or menu switch, with text contrast), resume, and the feedback dialog: select a passage, open *Comment*, check the GitHub issue link it builds, follow the report's link back and see the passage highlighted. On an iPhone and an Android phone (emulated), and desktop Chrome, Firefox and Safari (WebKit). | A real iPhone and a real Android phone (section 2). |
| Links | Every internal link and in-page anchor, redirects, every outbound link. Old `/book/#page-N` and `/chunk/NN/` addresses reach the right reading page. | Sites that refuse automated requests are flagged WARN: open those. |
| Downloads | The landing offers the four files (`releases/latest/download/…`) and each downloads. EPUB: EPUBCheck, metadata, declared cover, contents, compression, size against the Send to Kindle limit. PDF: opens, metadata, bookmarks, page size, fonts embedded. Both: leftover working text (`End of Chunk` and the like). | Apple Books, Send to Kindle, a phone PDF reader. |
| Content | Side by side, every page with Ukrainian text has English beside it (from the search indexes). | |
| Privacy | No `mailto:` link and no e-mail address anywhere: every text file of a `--dist` build, or the crawled pages, scripts and search indexes of a live site. Contact goes through GitHub only. | |
| Share card | Tags present (`og:url` included), image loads, its weight and shape. | How it looks in the apps people share in. |
| 404 | Unknown paths return 404 and the page links back into the site. | |
| Page weight | Requests, bytes transferred, HTML size, DOM nodes for the landing, chapter 1, `/about/` and the heaviest chapter. | Copy the numbers into section 4. |

When the reader's structure changes, update `PAGES`, `UI` and the constants
below them at the top of `tools/launch-check/site.mjs`.

## 2. Check by hand

Open the site the way most viewers will: from a link in a messenger or the
YouTube description, on a phone.

- [ ] **iPhone, Safari.** Landing → *Read online* → read a few screens. Menu,
      side-by-side, dark mode, search. Select a sentence and open *Comment on
      selection*. Close the tab, reopen the site, *Resume*.
- [ ] **Android, Chrome.** The same.
- [ ] **Desktop.** Chrome, Firefox and Safari: one quick look each, `/about/` included.
- [ ] **Share preview.** Paste the site link into WhatsApp, Telegram and an X or
      LinkedIn post composer without sending; LinkedIn's Post Inspector shows and
      refreshes its preview.
- [ ] **Apple Books.** On an iPhone, download the EPUB in Safari and open it in
      Books: cover in the library, contents, text, a dark theme.
- [ ] **Send to Kindle.** Send the EPUB through the Kindle app or the Send to
      Kindle web page: it arrives, with its cover and contents.
- [ ] **PDF on a phone.** Opens in the browser and in Files or Drive; the title
      is right.
- [ ] **WARN links** from the automated report: open each.

## 3. Freeze

Freeze at least three days before the video. Write both dates on issue 34.

1. Settings → Rules → Rulesets → *New branch ruleset*, target the default branch,
   turn on *Restrict updates*, enforcement *Active*. Nothing merges to `main`, so
   nothing deploys.
2. A second ruleset for tags matching `v*` with *Restrict creations*. A tag push
   is a release, and a release changes the `latest` download links even while the
   site is frozen.
3. An exception is a fix for something broken, nothing else: set both rulesets to
   *Disabled*, merge, release as a patch, re-run the check, set them back to
   *Active*.

Lift the freeze a day or two after the video, once the wave has passed.

## 4. Recorded numbers

Page weight is cold cache, Chromium, bytes on the wire. Add a row on every run
that matters.

| Date | Version | Landing | Chapter 1 | About | Heaviest chapter | Its DOM nodes | Share image | EPUB | PDF |
|------|---------|--------:|----------:|------:|-----------------:|--------------:|------------:|-----:|----:|
| 2026-12-14 | 2.8.0 (live) | 204 KB | 170 KB | 1,459 KB | 189 KB | 1,076 | 178 KB JPEG | 0.63 MB | 1.25 MB |
| 2026-12-14 | 2.9.0 (local build) | 196 KB | 163 KB | 157 KB | 182 KB | 1,074 | 178 KB JPEG | | |

The heaviest chapter is the one with the largest HTML: Part 2, Chapter 10 in 2.8.0.
EPUB and PDF are the files without notes.

Before the chapter pages (one page per section, and the whole book on one page):

| Date | Version | Landing | Section 01 | Full book | Book DOM nodes | Share image | EPUB | PDF |
|------|---------|--------:|-----------:|----------:|---------------:|------------:|-----:|----:|
| 2026-12-11 | 1.0.0 (live) | 2,340 KB | 1,495 KB | 3,544 KB | 28,227 | 1,306 KB PNG | 1.63 MB | 2.64 MB |
