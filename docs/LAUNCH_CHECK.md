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
uv run --extra pdf-tools python tools/launch-check/downloads.py --epubcheck path/to/epubcheck.jar
```

Reports and screenshots go to `dist/launch-check/`. `downloads.py --dir DIR`
checks files you built yourself; [EPUBCheck](https://github.com/w3c/epubcheck/releases)
needs Java.

### What it covers

| Area | Checked automatically | Still by hand |
|------|----------------------|---------------|
| Reader | Landing, a section, the full book: fits the screen, header controls reachable, no script errors or failed requests. Search, settings, side-by-side, dark mode (with text contrast), resume. On an iPhone and an Android phone (emulated), and desktop Chrome, Firefox and Safari (WebKit). | A real iPhone and a real Android phone (section 2). |
| Links | Every internal link and in-page anchor, redirects, every outbound link, the four download links. | Sites that refuse automated requests are flagged WARN: open those. |
| Downloads | EPUB: EPUBCheck, metadata, declared cover, contents, compression, size against the Send to Kindle limit. PDF: opens, metadata, bookmarks, page size, fonts embedded. Both: leftover working text (`End of Chunk` and the like). | Apple Books, Send to Kindle, a phone PDF reader. |
| Share card | Tags present, image loads, its weight and shape. | How it looks in the apps people share in. |
| 404 | Unknown paths return 404 and the page links back into the site. | |
| Page weight | Requests, bytes transferred, HTML size, DOM nodes for the three main pages. | Copy the numbers into section 4. |

When the reader's structure changes (chapter pages, the phone bottom bar), update
`PAGES` and `UI` at the top of `tools/launch-check/site.mjs`.

## 2. Check by hand

Open the site the way most viewers will: from a link in a messenger or the
YouTube description, on a phone.

- [ ] **iPhone, Safari.** Landing → *Start reading* → read a few screens. Settings,
      side-by-side, dark mode, search. Close the tab, reopen the site, *Resume*.
- [ ] **Android, Chrome.** The same.
- [ ] **Desktop.** Chrome, Firefox and Safari: one quick look each.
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

| Date | Version | Landing | Section 01 | Full book | Book DOM nodes | Share image | EPUB | PDF |
|------|---------|--------:|-----------:|----------:|---------------:|------------:|-----:|----:|
| 2026-12-11 | 1.0.0 (live) | 2,340 KB | 1,495 KB | 3,544 KB | 28,227 | 1,306 KB PNG | 1.63 MB | 2.64 MB |
