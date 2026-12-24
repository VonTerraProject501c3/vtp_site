# Articles: what every VTP article carries

**VTP's standard for every article, wherever it is published.** Adopted by Colton Williams,
Founder & Executive Director, on 2026-10-20. Anyone writing an article for VTP, person or agent,
starts here: on the website, in a shared document or PDF, or on another site.

On the website, every page in the **Articles** menu meets it, and `tools/check_site.py` fails
the build when an article page is missing a part, so a new article cannot ship in a different
shape.

The standard is not invented here. It takes its parts from two public standards and from
`vtp_voice`:

- **The Trust Project, Trust Indicators** (thetrustproject.org/trust-indicators). Used by
  news publishers to show readers who wrote a piece, what kind of piece it is, where its facts
  come from, how it was reported, and how to report an error.
- **Google Search Central, Article structured data**
  (developers.google.com/search/docs/appearance/structured-data/article). Gives search engines and
  link previews the headline, the dates, and the author as a Person with a name, a job title and
  a profile page.
- **`vtp_voice`**: `guidelines/editorial-styles.md` (Lead, Eyebrow, References, ISO dates) and
  `guidelines/voice-and-tone.md` (point first, APA 7 citations, no arrows).

## The parts, in page order

| # | Part | Markup | Rule | From |
|---|---|---|---|---|
| 1 | Label | `<p class="article-label">` | One of: News, Guide, Report, Analysis, Opinion. | Trust Project, Labels |
| 2 | Headline | the page's one `<h1>` | Same text as the JSON-LD `headline`. | Google, `headline` |
| 3 | Standfirst | `<p class="sub-lede">` | One sentence: what the reader gets. | Publishing convention |
| 4 | Byline | `<div class="byline">` | Headshot, name linked to the author's `team-<slug>.html`, role, published date. Name, role and headshot must match the author's team page exactly. | Trust Project, Journalist Expertise; Google, `author` |
| 5 | Dates | `<time datetime="YYYY-MM-DD">` in the byline | Published date. Add `Updated YYYY-MM-DD` when the text changes after publishing. | Google, `datePublished` / `dateModified`; voice, ISO dates |
| 6 | Lead | `<p class="lead">` | Point first. A reader who stops here has the takeaway. | voice, Lead |
| 7 | Body | `<h2>` sections | APA 7 in-text citations for every claim from a source. Each citation is a link to the source itself (see Citations). | voice, Sourcing |
| 8 | How we checked this | `<section class="article-methods">` | What was checked, against what, and on what date. | Trust Project, Methods |
| 9 | About the author | `<section class="article-author">` | Headshot, name, role and the one-line bio from the author's `team.html` card, linked to the full bio. | Trust Project, Journalist Expertise |
| 10 | Corrections | `<section class="article-feedback">` | How to report an error (contact@vonterraproject.org). | Trust Project, Actionable Feedback |
| 11 | Sources | `<section class="sources">` with an `<ol>` | APA 7 reference list, each entry with its web address as a link. | Trust Project, References; voice, References |
| 12 | Structured data | JSON-LD `Article`, `NewsArticle` or `Report` | `headline`, `description`, `datePublished`, `dateModified`, `author` (Person: `name`, `jobTitle`, `url`, `image`), `publisher` pointing at `#organization`. | Google, Article structured data |
| 13 | Listing | `articles/index.html`, Articles menu in `_partials.js`, `sitemap.xml` | Newest first on the Articles page and in the menu. The entry on the Articles page copies the label, headline, standfirst and published date. Run `node tools/sync_shell.mjs` after editing `_partials.js`. | Missing from the Articles page, or the headline there differs |
| 14 | Address | `articles/<slug>/index.html`, `<link rel="canonical">` | Every article's address is `vonterraproject.org/articles/<slug>/` (Colton, 2026-12-24). The canonical link gives that address. | A different location, or a canonical link that differs |

After the sources, every article ends with one line linking to the newsletter sign-up page:
`<section class="article-newsletter">` (added with the newsletter, D-0060). Copy it from the
newest article.

Two Trust Indicators are editorial practice rather than parts of a page (Locally Sourced and
Diverse Voices), and the third (Best Practices: who funds us and how we work) lives on
`about.html` and `documents.html`.

## Citations

**Every in-text citation is a link to the source it cites** (Colton Williams, 2026-12-24). A
reader goes from the sentence to the document in one step, without scrolling to the Sources list.

- The citation stays in APA 7 form, and the citation text is the link:
  `(<a href="https://example.gov/report.pdf" target="_blank" rel="noopener">Maryland Department of Labor, 2026</a>)`.
- Link to the exact document cited, the page or the PDF, at the same address the Sources list
  gives. Never a home page or a search page.
- The link opens in a new tab (`target="_blank" rel="noopener"`), so the reader keeps their place.
- Several sources in one set of parentheses get one link each:
  `(<a href="…">Maryland Department of Labor, 2026</a>; <a href="…" aria-label="Maryland Department of Labor, n.d.-b">n.d.-b</a>)`.
  A link whose text is only a year carries an `aria-label` with the author and year.
- Figure captions, tables and "How we checked this" follow the same rule.
- A source with no public address (a VTP record, an interview, a private document) stays plain
  text. It is still listed under Sources.
- The Sources list stays, in full APA 7, with each address as a link. The in-text links add to
  it; they do not replace it.
- Open every link before publishing and confirm it lands on the document cited.

`tools/check_site.py` matches each in-text citation to its Sources entry by author and year and
fails the build when the entry has a web address and the citation is plain text.

## Outside the website

A Google Doc, a PDF, a Claude Doc or a post on another site carries parts 1 to 11 in the same
order: label, headline, standfirst, byline with the headshot, name, role and date, lead, body with
APA citations each linked to its source, how we checked this, about the author, corrections,
sources. Parts 12 and 13
(structured data and the menu listing) apply only on the website. Nothing checks these copies
automatically, so check them against the table by hand before they go out. When the piece is also
on the website, link to the website version so corrections reach every reader.

## The author

- The author is a person on `team.html`. Their **name** and **role** come from the team page,
  which renders `canonical-facts.json` `leadership[]`. Do not type a role by hand; copy it.
- The **headshot** is the one already on their team page (`website_images/team-<slug>.jpg`).
- More than one author: one `byline` entry and one JSON-LD `author` entry for each.
- Someone not on `team.html` cannot be credited until they have a team page. Add them first.

## Corrections

When a published article is wrong, fix the text, set **Updated** in the byline and
`dateModified` in the JSON-LD to the date of the fix, and add one line under "How we checked
this" that says what changed. Do not quietly rewrite.

## Where articles live

Every article is a folder under `articles/`, holding one `index.html`, so its address is
`vonterraproject.org/articles/<slug>/`. The Articles page is `articles/index.html`, at
`vonterraproject.org/articles/`. The slug is lower-case words joined by hyphens.

Because the page sits two folders down, every path in it starts from the site root:
`/css/style.css`, `/website_images/...`, `/team-colton-williams.html`, `/articles/<slug>/`.

The five articles published before 2026-12-24 were at the top level (`<slug>.html`), and the
Articles page was `articles.html`. A redirect page stays at each of those six addresses so links
already sent, posted and indexed keep working. Do not delete them.

## Making a new article

1. Copy the newest article folder (`articles/maryland-security-clearance-grant-2026/`) to
   `articles/<new-slug>/`. Its styles live in `css/style.css` under **Articles**, so the copy
   looks the same without page-scoped CSS. Change the canonical link, `og:url` and
   `mainEntityOfPage` to the new address.
2. Replace the label, headline, standfirst, author, dates, body, methods, sources and the JSON-LD.
   Link each in-text citation to its source as you write it (see Citations).
3. Add the page to the top of the list on `articles/index.html` and, under All Articles, to the
   top of the Articles menu in `_partials.js`, then `node tools/sync_shell.mjs`.
4. Add it to `sitemap.xml`.
5. `python3 tools/check_site.py` and `python3 tools/check_governance.py`. A new page always
   carries the shared footer sentence, so the status-language baseline needs re-recording
   (`--update-baseline`); say in the commit that no new status wording was added.

## Pages published before this standard

`articles/google-org-award-2026/` (News) and `articles/flyspacea-impact-2026/` (Report) were published
before the standard, and both were written by Colton Williams. They were brought up to it on
2026-10-20. Published dates come from the deployment history: the Google.org page went live on
2026-10-20, and the FlySpaceA report on 2026-06-14, updated on 2026-09-11. The report keeps its own
design and adds the closing parts after its last section (`.article-close`).
