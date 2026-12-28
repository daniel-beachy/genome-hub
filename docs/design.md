# How the dashboard looks, and why

Written 2026-12-28, when the stock dark dashboard was replaced. Read this before changing a page.

## The idea

The page looks like what it is about: a set of chromosomes on a microscope slide. Labs stain chromosomes with Giemsa,
which turns them violet in bands, and lay the 23 pairs out in order (a karyotype). So:

- **Violet is the stain.** It carries structure: links, the chosen item, the chromosome bands.
- **Eosin pink is the mark.** It means "something of this person's is here" on the map, and the current place in the menu.
  Don't use it for warnings.
- **A grade is stain strength, not a traffic light.** Three cells fill as the grade rises: Strong three, Moderate two,
  Limited one, Not callable an empty dashed frame. Before, Strong was green and Not callable red, so a well-supported
  risk looked like good news. The word always stands next to the cells. Green, amber and red are kept for things that
  really are good, need care, or are wrong (a check passed, a call the reads dispute).

## Where things are

| What | Where |
|---|---|
| Colours, type, grades, buttons, tables | `viewer/src/app.css` |
| Menu and page frame | `viewer/src/App.svelte`; order, headings and icons in `viewer/src/lib/sections.ts` |
| Chromosome map | `viewer/src/components/Karyogram.svelte`; band data in `lib/cytobands.ts`; what gets marked in `lib/marks.ts` |
| Top of a page | `viewer/src/components/PageHead.svelte` |
| One result's place on its chromosome | `viewer/src/components/Locus.svelte` |
| Hidden findings | the note in `SensitiveNote.svelte`, the one shared setting in `lib/reveal.svelte.ts` |
| Rows that open | the class `opens` in `app.css`: a table whose first cell has an `.opener` button; each row becomes a block on a phone |
| Your two copies | `viewer/src/components/Copies.svelte`: a pair of chromosomes with the copies that carry the change marked |
| Icons | `viewer/src/components/Icon.svelte`, shapes in `lib/icons.ts` |

**Type.** One family, Archivo, a variable font with a width axis. Headings are a little wide (112 to 118%), text is
normal, and gene symbols and labels in tight places are narrow (75 to 90%, class `narrow`). It is bundled, because the
dashboard must work offline. Genotypes, positions and rsIDs stay in the system's monospaced font.

**Colour.** Always through the variables in `app.css`, which exist for dark and light. Dark is the default. Text on a
violet button is `--on-accent`.

**Shape.** Corners are 4 to 8 px. Use a `Card` for a block with its own title; use a hairline rule, not a box, between
items in a list. No box inside a box inside a box.

**Icons, not emoji.** Emoji look different on every system and can't take a colour. Add a shape to `lib/icons.ts`.

**Widths.** The menu is a column at 901 px and up, and a button below that. The map shows two rows of twelve pairs
where it has 700 px, else four rows of six. Nothing may scroll sideways except a wide table inside itself.

## The map on the Overview

- Chromosomes are to scale, lined up at the centromere. Lengths and bands are the GRCh37 reference's, the same for
  everyone, and the page says so.
- A mark is a row another page already shows, with its grade unchanged. Its weight is its overall grade. It covers one
  chromosome of the pair when one copy carries the variant, and both when both do or when the result is about a whole
  gene. For one copy it is always drawn on the left, and the note below says that isn't knowledge of which copy it is.
- Medicine genes are marked only when their effect isn't normal, by the rule Highlights uses (ADR-025). A confidently
  normal gene would otherwise be among the heaviest marks.
- Findings about serious conditions are neither marked nor named until revealed, since a place on a chromosome can give
  a gene away. The page shows how many there are. It uses the same reveal setting as every other page.
- Brain & mind variants are left out: some are the same variants Health hides.
- Polygenic scores, HLA types and ancestry have no single place. The page says so.
- A chromosome with no data in the release is a dashed outline that says "not in this release".

## The result pages

- **A page opens with its name and one or two sentences**, not a banner, then counts that jump down the page
  (`.ledger`) where it has several parts.
- **Lists are ruled, not boxed** (`.rules`). A row that opens has a real button with `aria-expanded`, and its detail sits
  on `--panel-2`. On a phone a findings table becomes one block per finding, gene and overall grade first.
- **Highlights** are grouped by grade. Each one with a single place shows it on a small chromosome.
- **Medicines** puts the advice before the genes. An enzyme's speed is a place on a scale, violet when typical and pink
  when it isn't: slow isn't bad, so no red or green.
- **Carrier** shows how a condition is passed on with chromosome pairs, the altered copy marked.
- Words like Risk factor, Protective and Drug response have no colour: which way a small effect points isn't good or bad
  news. Pathogenic and Conflicting keep theirs.

## The data pages, Traits, Brain and Ancestry

- **Variants** opens a row in place, under itself, so what you clicked stays in view. The queries are the same as before,
  and the page was timed against the old one: no slower.
- **What changed** gives new and gone findings no colour: neither is good or bad news by itself. Changed words are
  underlined, old ones struck through.
- **Data quality** keeps green, amber and red, because there a check really passes or fails. Its charts are drawn at the
  width they are shown (`Bars`, `Line`), so the labels stay readable in a narrow column.
- **Traits** draws how many copies of the allele you carry, and how many people share your genotype as a bar.
- **Ancestry** draws each share against the group's noise floor (the upright line). Its group colours were chosen for
  colour-blind readers and stay outside the violet and pink.
- **SQL** lists the release's tables; picking one shows its first rows.
- **Learn** is plain text on the page with its contents beside it, marking the part being read. The diagrams take their
  colours from the theme.

## Hidden findings

A finding about a serious condition is counted but not named until the reader chooses to look, **anywhere on the page**:
not in a list, a tooltip, a coloured gene, a deletion or a pair of changes. The list of actionable genes names every gene
checked, so while anything is hidden it says the same of each, and calls none of them clear. Every part reads
`isHidden` from `lib/reveal.svelte.ts`; never keep a copy of the setting. A new part that names a gene needs it too.
Lists that don't come from the claims (rare brain variants, reclassified variants, the re-count) can hold the same
variants: look them up with `sensitiveVariants`. Variants and SQL are the raw data, where the reader asks for a gene or a
class, so they show the row; Variants still holds back what a hidden finding is linked to until it is revealed.
`check-pages.mjs --full` looks for the made-up hidden genes in the whole page before and after revealing.

## Words that must stay

- Every grade stands where its result is shown, on every page.
- "Not a diagnosis", or words to that effect, stands on the Overview, by every hidden finding, and in the footer.
- The demo note (whose genome this is, and that there are no raw reads) stands at the top of every page of the demo.

## What the demo has, and what it doesn't

The demo is HG002 built from a published list of variants (the Genome in a Bottle truth set) without its sequencing
reads, so whatever is read from reads is missing. Release 2026-10-22_080501, looked at on 2026-12-28:

| Page | The demo has | Shown blank or as a dash | Why it's missing |
|---|---|---|---|
| Overview | 3.89 M variants, 246 marks on the map (268 with the hidden ones), 4 checks, sources | Average depth "—", chromosomal sex "—", "How your genome compares: Not computed" (all three gone from the new Overview) | No reads; no X, Y or mitochondrial variants in the truth set; no `genome_stats` document |
| Highlights | 13 results | nothing | |
| Claude's findings | nothing | nothing: the page is already left out of the menu | `findings.json` is private |
| Medicines | 18 of 23 genes, 393 guideline entries | "Which copy each change is on"; CYP2D6, G6PD, HLA-A, HLA-B and MT-RNR1 have a dash and "No Result" | Phasing, CYP2D6 and HLA need reads; G6PD is on X; MT-RNR1 is mitochondrial |
| Health | 84 actionable genes, 72 findings | Repeat expansions, HLA types, polygenic scores | Reads; reads; scoring wasn't run |
| Carrier | 4 findings | "Two changes in one gene", "Genes that need special tools" | Reads |
| Traits | 15 single-variant traits | Blood group, polygenic scores, "Browse more scores"; two traits have a dash (position not callable) | Not typed without reads; scoring wasn't run |
| Brain & mind | 24 rare variants | Polygenic scores | Scoring wasn't run |
| Ancestry | nothing | the whole page: "No results in this release" | The ancestry stage wasn't run |
| What changed | 5 updated sources, 3 findings moved | nothing | |
| Data quality | 4 checks, variant counts, accuracy test, self-checks | Genetic sex check, allele balance, read depth ("no read counts") | Reads; no X or Y |
| Variants | 3.89 M confident variants | A dash in the frequency column means the panel has no such variant: a real answer, not a gap | |
| SQL, Learn | everything | nothing | |

Since then the parts with nothing to show are left out of the pages and the menu, and listed on "Not in this demo" with a
line on what each would show (`viewer/src/lib/parts.ts`; a private release says "Not in this release"). A page that gains a
new part needs an entry there.

**Checking for blanks:** `python scripts/made_up_release.py OUT` writes an invented release that has every table, and
`node viewer/scripts/check-pages.mjs OUT --full` opens every page and fails on a missing part, a dash standing alone, an
error or sideways scrolling. Run it without `--full` on the unpacked demo data. Run both after changing a page.

**Checking that nothing was lost in a redesign:** `node viewer/scripts/page-text.mjs DATA OUT.json` writes down everything
the main pages say with every row opened. Run it on the old and the new viewer, then with `--diff`.

New results for Ancestry and polygenic scores would need the full pipeline and its drive, so the demo says plainly
what isn't there rather than filling it.
