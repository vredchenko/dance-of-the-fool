# Pre-launch scope: public-facing improvements

**Status:** revised after review on 2026-12-11; nothing implemented yet. The task
breakdown is in section 7.
**Audited on 2026-12-09:** `main` at `ceb9a82`, release
[v1.0.0](https://github.com/vredchenko/dance-of-the-fool/releases/tag/v1.0.0),
the live site at <https://vredchenko.github.io/dance-of-the-fool/>, and the four
downloadable files.
**Horizon:** a YouTube video links here in roughly 2–3 weeks. Most of that traffic
will be on phones and will not know what a "chunk" is.

---

## 1. Summary

What already works and should be kept: English / side-by-side reading modes,
full-text search in both languages, resume-reading, dark mode, font controls, a
tag-driven release pipeline with stable download URLs.

What a first-time visitor runs into today:

1. **Phones lose the controls.** On section pages the header is 581 px wide in a
   390 px viewport; *Next*, settings and dark mode sit off-screen.
2. **The book opens with scaffolding.** The first lines of the reader, the PDF and
   the EPUB are `(Cover page - no text)`, a flattened contents list and
   `DISCLAIMER`. Eleven sections end with a visible `End of Chunk NN`.
3. **Prose is cut at source-page seams.** 118 of 424 text pages end mid-sentence;
   the reader inserts a rule, a page label and (by default) a yellow notes box in
   the middle of the sentence.
4. **Names drift between sections.** Gilel / Hillel, Ix-Chel / Ish-Chel,
   Elza / Elsa, Vandlik / Vandlyk.
5. **There is no front door for people.** No About page, no author or publisher
   section beyond a footer blurb, no statement of how the translation was made,
   and no way to reach the maintainer other than the issue tracker.
6. **Downloads look unfinished.** PDF metadata reads `(anonymous)`, there are no
   bookmarks, and the EPUB contents are "Chapter 1" to "Chapter 6", which are
   arbitrary file splits rather than the book's four parts and ~51 chapters.

| | |
|---|---|
| ![Landing page, desktop](img/01-landing-desktop.jpg) | ![Three phone screens: header controls clipped](img/02-mobile-header-overflow.jpg) |
| Landing page, desktop | Phone, 390 px: landing, section page, full-book page. Controls are clipped on all three |

---

## 2. Decisions

Approved as recommended in the review of 2026-12-11.

- [x] **Canonical names.** Recommend the majority forms: *Gil / Gilel*, *Ix-Chel*,
      *Elza*, *Vandlik*; author as *Illarion Pavliuk* everywhere (the site hero,
      PDF and EPUB currently say *Pavlyuk*; README and meta tags say *Pavliuk*).
- [x] **GitHub Discussions on?** Recommend yes: it is the one public venue that
      needs no new account on your side.
- [x] **Illustrations made in-house as vector plates,** with two pilot plates for
      style approval before the other ten. Alternative: I write the brief pack and
      you run it through an image model.
- [x] **Feedback widget without the screenshot** (see 5.2 for why and the
      alternatives).
- [x] **Issue tracker tidy-up** as proposed in Appendix A.
- [x] **Translator's notes hidden by default** for readers, one tap to show.

---

## 3. Proposed scope

Effort: S = under an hour, M = a few hours, L = a day or more.

### P0: before the video

| # | Item | Evidence | Effort |
|---|------|----------|--------|
| 1 | **Mobile header.** Collapse to title + menu; move Prev / Next / Contents / Settings into a bottom bar. | Screenshot above; document width 581 px at a 390 px viewport. | M |
| 2 | **Strip scaffolding from the reading text** in web, PDF and EPUB: `(Cover page - no text)`, the flattened contents list, `End of Chunk NN` (sections 01–11), `Page 364 (continued)`. Replace with a proper title page, dedication and Part 1 opener. | Screenshots below. | S |
| 3 | **Continuous prose.** Join paragraphs across source-page seams; demote page numbers to faint margin references (kept for the side-by-side view and for feedback links). | 118 of 424 text pages end mid-sentence. | M |
| 4 | **Notes off by default.** 619 notes currently render inline as yellow warning boxes. Keep them one tap away and keep the annotated downloads. | Landing tip already says "turn on the translator's notes", but they start on. | S |
| 5 | **Name and term consistency pass,** then a glossary file so later edits stay consistent. | Hillel 8 vs Gilel 33 · Ish-Chel 13 vs Ix-Chel 24 · Elsa 24 vs Elza 242 · Vandlyk 22 vs Vandlik 259. A wider sweep will find more. | M |
| 6 | **Real table of contents:** four parts, numbered chapters, used by the web reader, PDF bookmarks and EPUB nav. Needs a markup normalisation first. | Parts are marked four different ways (`**Part 1**`, `## Part 2`, `**Part 3**`, `# Part 4`); chapter numbers three ways (`#### N`, `### N`, `**N**`). | M |
| 7 | **About page** with five short sections: the book · the author · the publisher and where to buy · how this translation was made · get in touch. Linked from the header and hero. Details in section 5 and Appendix C. | Today: one footer paragraph, publisher named only in Cyrillic, no author bio, no maintainer contact. | M |
| 8 | **Downloads.** Add EPUB / PDF buttons to the hero. Fix the files: title and author metadata, bookmarks, real chapters, book-sized pages (not US Letter), serif body, a colophon page with the disclaimer and a link back, compressed cover. | PDF metadata `(anonymous)`, 0 bookmarks; EPUB nav "Chapter 1–6"; 1.3 MB PNG cover inside each file. | L |
| 9 | **Repository front door.** Set the repo description, website link and topics; tidy the notes-as-issues and the stale PR and branches (Appendix A). | Description, homepage and topics are all empty. | S |
| 10 | **Launch check and freeze:** cross-device pass and link check at least three days before the video, then no further changes. | Each task above ships as its own release (section 7). | S |

| | |
|---|---|
| ![Reader, first screen](img/03-reader-first-screen.jpg) | ![Sentence split across a page seam with a notes box in between](img/04-page-seam.jpg) |
| First screen after "Start reading" | A sentence split by a page seam: "...suffering from" / notes box / rule / "post-traumatic stress disorder" |
| ![Search results showing name variants](img/05-search-name-variants.jpg) | ![PDF pages 1 and 2](img/06-pdf-front-matter.jpg) |
| Search is good, and makes the variants easy to audit | PDF pages 1–2: title page, then scaffolding and unstyled headings |

### P1: strongly recommended

| # | Item | Evidence | Effort |
|---|------|----------|--------|
| 11 | **Visual identity and illustrations** (section 4), including a 1200×630 social card, favicon and a custom 404 page. | Current look is default Tailwind blue on grey; the 404 is GitHub's stock page; the share image is the portrait cover. | L |
| 12 | **Page weight.** Load the search index on first use instead of inlining it; serve the cover as WebP at display size; split the 6.4 MB single-page book into per-chapter pages; self-host fonts. | Landing HTML 2.6 MB (971 KB gzipped); cover 1.34 MB PNG on every page; `/book/` 6.4 MB and 28,227 DOM nodes; four Google font families requested up front. | M |
| 13 | **Select-to-comment feedback** (section 5.2). | Requested. | M |
| 14 | **Discussions, issue forms and labels** so story talk, method talk and corrections land in different places. | Discussions off; no templates. | S |
| 15 | **Cookie-less visit counter** so the wave from the video is measurable. Optional. | GitHub shows repo traffic only, not Pages traffic. | S |

### P2: after launch, or if time allows

| # | Item | Evidence | Effort |
|---|------|----------|--------|
| 16 | **Dependency upgrade:** Astro 4 → 7, Tailwind 3 → 4, Node 20 → current LTS in CI; add `dependabot.yml`; turn on Dependabot alerts. | `npm audit`: 20 advisories (1 critical, 12 high), all in build-time tooling. Nothing ships to readers, so this is hygiene rather than exposure. | M |
| 17 | **Search-engine basics:** sitemap, canonical URLs, `schema.org/Book`, cleaner titles. | Landing title is "Танець недоумка / The Dance of the Fool — The Dance of the Fool". | S |
| 18 | **Docs refresh:** `CLAUDE.md` still says 0 of 39 chunks translated and shows the old layout; README credits could describe the method. | | S |
| 19 | **Custom domain.** Only worth doing before the video, not after. Optional. | | S |

### Out of scope here

A second-pass literary edit of the translation, tooling refactors, the MamayLM
experiments, and any backend service.

---

## 4. Design direction and illustrations

**Direction.** Take the palette from the book rather than from a UI kit:
charcoal, ember orange and bone white, with the scan-line texture as a recurring
motif. Serif body stays. Headings move to a display face with strong Cyrillic,
ideally a Ukrainian-designed one (candidate: KyivType; licence to verify), so
that the Ukrainian title looks intended rather than tolerated.

**Landing page.** One screen that answers three questions: what is this book, what
is this translation, how do I read it. Hero illustration, *Read online* /
*EPUB* / *PDF*, then contents by part and chapter instead of a grid of page ranges.

**Reader.** Chapter pages with an opener (plate, part and chapter title, drop cap),
continuous text, a thin progress line with the chapter name, a bottom bar on
phones. The side-by-side view stays as it is; it is the project's best feature.

![Side-by-side view](img/07-parallel-view.jpg)

**Illustrations.** Twelve plates in one consistent graphic style (flat shapes,
three or four inks, grain and scan lines), drawn as SVG so they stay sharp and
weigh a few kilobytes each. Use: the landing hero, the four part openers, six
chapter openers, the social card. Rule: nothing past Part 2 is depicted literally,
so no plate spoils the book.

Provisional motifs, to be fixed after a read-through: conference room nineteen and
its wheezing air conditioner; the call from the Conquistador Corps; the gravicycle
and the "Tsunami" bandana; a reception hall built like a liner's bridge; first
sight of Ix-Chel; the veteran's café tale of the planet without skin; the
abandoned city; "Woman with Jaguar Eyes" (Part 3 opener).

Two pilot plates come first. If the style does not land, the fallback is a brief
pack (scene, composition, palette, caption for each of the twelve) to run through
an image model of your choice.

A side benefit: original artwork lets the site stop using the publisher's cover as
its page background and share image. The cover would remain as a credited
thumbnail in the "about the book" section.

---

## 5. Contact and feedback

### 5.1 "Get in touch" section

Lives on the About page, linked from the footer of every page. Draft wording:

> This is a one-person, non-commercial project. I am glad to talk about the story
> (mark your spoilers) or about how the translation was produced. I am not the
> author or the publisher and cannot speak for them; for rights and licensing,
> please contact Old Lion Publishing House.
>
> Public questions: GitHub Discussions. Private: email · LinkedIn · GitHub.
> I read everything; replies can be slow.

The email address is assembled in the browser rather than written into the HTML.
A link to tinkerlab.dev goes here as well; nothing in the repo, the site or the
downloads links to it today (Appendix B).

### 5.2 Select-to-comment

Feasible without a backend, with one exception.

**Flow.** Select text in the reader → a small "Comment" button appears → a compact
form (comment, and a type: translation / typo / other) → three ways out:

- **Open a GitHub issue** in a new tab, title and body pre-filled, label applied.
  The reader presses Submit there.
- **Send by email**, the same text in a pre-filled message.
- **Copy to clipboard**, for anyone with neither.

**Attached automatically:** the quoted selection; chapter and source page; a deep
link that reopens the reader at that passage with the text highlighted; the source
file path in the repo; reading mode, theme and viewport; site build; timestamp.

**The exception: the screenshot.** A pre-filled GitHub issue URL and a `mailto:`
link both carry text only, so an image cannot be attached without something
server-side. Options:

| Option | Trade-off |
|--------|-----------|
| **A. No screenshot** (recommended). The deep link plus the quote reproduces the context exactly. | Nothing to maintain. |
| B. Render the selection to an image in the browser and put it on the clipboard; the reader pastes it into the issue. | An extra manual step and a ~40 KB library. |
| C. A small serverless function that files the issue, image included. | Readers need no GitHub account at all, which matters for a YouTube audience. It is a backend, however small, and needs a token. |

Known limits of the no-backend route: the GitHub path excludes anyone without an
account; the email path depends on a configured mail app; long selections are
trimmed to fit URL limits. Option C is the upgrade path if feedback volume
justifies it.

---

## 6. Proposed sequence

One step at a time: text first, then structure, people, phones, look, feedback,
and a final check. Section 7 turns this into tasks.

---

## 7. Task breakdown

Each task is one GitHub issue, closed by one pull request, shipped as one release.
Tasks run in order, one open PR at a time, so version bumps never collide.

Versions follow [`docs/VERSIONING.md`](../VERSIONING.md): book changes bump X,
website changes bump Y, anything else bumps Z, and the highest applicable part
wins. The repo is at 1.0.0 today. Each PR carries its own `VERSION` bump; after
the merge, the release is one run of the *Release* workflow.

### Before the video

| Task | Issue title | Covers | Kind | Release |
|------|-------------|--------|------|---------|
| T1 | Text pass: remove scaffolding, unify names, normalise part and chapter markup | Items 2, 5 and the markup half of 6. Adds a glossary file. Three commits, one per concern. | book | 2.0.0 |
| T2 | Reader: continuous prose across page seams; notes hidden by default | Items 3, 4. Same joining applied to PDF and EPUB. | website | 2.1.0 |
| T3 | Reader: contents by part and chapter, one page per chapter | Rest of item 6; the per-chapter split from item 12. | website | 2.2.0 |
| T4 | Mobile: compact header and bottom bar | Item 1. | website | 2.3.0 |
| T5 | Downloads: finished PDF and EPUB, download buttons in the hero | Item 8. | website | 2.4.0 |
| T6 | About page: the book, the author, the publisher, the method, get in touch | Item 7, section 5.1, Appendix C. | website | 2.5.0 |
| T7 | Repository front door and community setup | Items 9, 14 and Appendix A: description and topics, notes-as-issues, [pull request 19](https://github.com/vredchenko/dance-of-the-fool/pull/19), stale branches, Discussions, issue forms, labels. | other | 2.5.1 |
| T8 | Page weight: lazy search index, WebP cover, self-hosted fonts | Rest of item 12. | website | 2.6.0 |
| T9 | Visual identity and twelve illustrations | Item 11, section 4. Two pilot plates are posted on the PR for approval before the rest is drawn. Includes social card, favicon, 404 page. | website | 2.7.0 |
| T10 | Select-to-comment feedback | Item 13, section 5.2 option A. | website | 2.8.0 |
| T11 | Launch check and freeze | Item 10. A checklist issue; a PR and release only if the check finds something. | n/a | n/a |

T1 to T6 are the minimum worth having before the video. T7 is mostly repository
settings and can run alongside. T8 to T10 make it memorable.

### After the video, or if time allows

| Task | Issue title | Covers | Kind | Release |
|------|-------------|--------|------|---------|
| T12 | Dependencies and CI: Astro and Tailwind upgrade, current Node, Dependabot | Item 16. | other | patch |
| T13 | Search-engine basics: sitemap, canonical URLs, book metadata, titles | Item 17. | website | minor |
| T14 | Docs refresh: `CLAUDE.md`, README | Item 18. | other | patch |

### Needs the maintainer

| Task | Issue title | Covers | Blocked on |
|------|-------------|--------|------------|
| T15 | Cookie-less visit counter | Item 15. | Choice of provider and an account there. |
| T16 | Custom domain | Item 19. | A DNS record; only worth doing before the video. |

**This pull request.** Once the issues exist it can be closed without merging.
Each issue carries its own scope and links to this document and its screenshots
at a pinned commit, which GitHub keeps available for closed pull requests. That
also keeps the audit off `main`.

---

## Appendix A: repository sitrep

**Open issues: 4.** All opened by the maintainer in November 2025, unlabelled, no
outside activity. They are working notes rather than issues.

| Issue | What it is | Proposal |
|-------|------------|----------|
| [#2 Ideas for machine translation of literary works from Ukrainian](https://github.com/vredchenko/dance-of-the-fool/issues/2) | Research notes | Move to `docs/`, close |
| [#3 Contacting Quinns Ideas and others](https://github.com/vredchenko/dance-of-the-fool/issues/3) | Outreach notes | Move out of the public tracker, close |
| [#7 Post-translation retrospective with AI](https://github.com/vredchenko/dance-of-the-fool/issues/7) | Chat transcript; discusses the ending in detail | Move to a Discussion marked as spoilers, or to `docs/`, close |
| [#13 MamayLM notes](https://github.com/vredchenko/dance-of-the-fool/issues/13) | Duplicates `docs/MAMAYLM_RESEARCH.md` | Close |

**Open pull requests: 1.**
[#19](https://github.com/vredchenko/dance-of-the-fool/pull/19), three Markdown
guides (+1,781 lines) added at the repo root, mergeable, untouched since
November 2025, with an auto-generated title. Proposal: retitle, move the files
under `docs/`, merge; or close.

**Stale branches: 3.** Two already merged (`claude/reader-friendly-exports-…`,
`claude/server-side-gen-plan-…`) plus the branch behind #19.

**Dependabot.** Alerts are disabled and there is no `dependabot.yml`, so the
absence of Dependabot PRs says nothing. `npm audit` on `webui/package-lock.json`
reports 20 advisories (1 critical, 12 high, 5 moderate, 2 low). Installed: Astro
4.16.19 (latest 7.4.14), Tailwind 3.4 (latest 4.3.5). Python dependencies were
not audited; they are build-time only.

**CI.** Last runs green (deploy and release, July 2026). Workflows pin Node 20,
which is past end-of-life.

**TODOs.** None in code. `CLAUDE.md` is out of date (progress, layout).

**Release v1.0.0** (2026-07-21) downloads to date: PDF 7, annotated PDF 8, EPUB 3,
annotated EPUB 3, web bundle 2.

**Repo settings.** No description, website or topics; Discussions off; no issue
templates or contributing notes.

## Appendix B: link check

| Link | Result |
|------|--------|
| Links **to** tinkerlab.dev from this repo, the site, the release notes, PDF or EPUB | None exist |
| `https://tinkerlab.dev/` and every internal link on its homepage (about, blog, julia, homelab, RSS, sitemap, both pinned posts, the PDF) | 200 |
| tinkerlab.dev → this repo and the live site | 200 |
| `https://www.tinkerlab.dev/` | Does not resolve (no DNS record) |
| `forge.tinkerlab.dev`, `calibre.tinkerlab.dev` (in the tinkerlab.dev top navigation) | Resolve only inside a private network; dead for public visitors |
| Site → starylev.com.ua book page | 200 |
| Site → Goodreads | 200 |
| Site → Yakaboo | 403 to an automated request; check by hand |
| All four `releases/latest/download/…` links | 200 |
| Any unknown path on the site | GitHub's stock 404 |

## Appendix C: author and publisher references

For the About page. Link to the pages rather than copying addresses, so they stay
current.

- **Author page at the publisher:**
  <https://starylev.com.ua/old-lion/author/illarion-pavlyuk>. Bio there: writer,
  officer of the Armed Forces of Ukraine, author of *Книга Еміля*, *Я бачу, вас
  цікавить пітьма*, *Танець недоумка* and *Білий попіл*. No official personal
  website was found. Given that he is serving, the About page should point to the
  publisher's page and not list personal channels.
- **Book page (buy the original):** <https://starylev.com.ua/tanec-nedoumka>
- **Publisher foreign rights:** <https://starylev.com.ua/foreign-rights> lists the
  rights team and the current rights catalogues. This is the right destination for
  the "rights and licensing" sentence in 5.1.
- **English edition:** a search found no sign of a published or announced English
  edition of this novel. Worth confirming against the publisher's rights catalogue
  before the video.
