# Cruise log

Newest last. One line per event: `YYYY-MM-DD HH:MM UTC | lock, done or blocked | item | note`.

## Log

2026-12-28 14:06 UTC | lock | G1
2026-12-28 14:19 UTC | done | G1 | Published (workflow green), seen live. docs/design.md has the look, its rules and a table of what each page of the demo has and lacks. The Overview leads with the 23 chromosome pairs to scale, 246 graded results marked at their place, serious ones left off until revealed; pick a chromosome to read them. Side menu, line icons, bundled typeface, grades as stain strength instead of green to red. Every page still opens in the new colours; their own layouts are G3 and G4. Seen at 1440, 1024 and 375 px, dark and light. Not checked: the map with X, Y or mitochondrial data (the demo has none; G2 makes a full made-up release), Safari, Firefox, a real phone. wip-G1 is merged but could not be deleted from the cloud. Subagents: none
2026-12-28 14:19 UTC | lock | G2
2026-12-28 14:28 UTC | done | G2 | Published (workflow green), seen live. Pages and parts with no results leave the menu and their page and are listed on "Not in this demo" with a line on what each would show; a private release says "Not in this release". scripts/made_up_release.py writes an invented full release and viewer/scripts/check-pages.mjs opens every page: 28 demo views and 42 full made-up views (XY and XX) are fine, with every part back. Also fixed: Brain said "No rare variants" while still loading, skipped self-checks counted as not passed. 213 Python tests pass. Not checked: the owner's real release, Safari, Firefox, a real phone. Subagents: none
2026-12-28 14:28 UTC | lock | B6
2026-12-28 14:35 UTC | done | B6 | Merged, workflow green, Variants page seen live. Every allele is now stored in its shortest, left-aligned form (src/wgs/alleles.py, ADR-033), so both changes at a two-allele site find their ClinVar record and frequency, with or without a reference file. In the public HG002 release 22,585 alleles were padded and 21,286 of those had no 1000 Genomes frequency. The reference stage now runs before the variant store. Scores, re-count, phasing and benchmark were adjusted to match, and the medicine genotyper already trimmed. Row keys in the viewer include REF. 13 new tests, 7 of them fail on the old split; 226 pass. Not checked: a run on a real genome, slivar/gnomAD, WhatsHap and polygenic scoring end to end (tools or data not here). wip-G1, wip-G2 and wip-B6 are merged but cannot be deleted from the cloud. Subagents: none
2026-12-28 15:06 UTC | lock | G3 (with B7)

## For the owner

- 2026-12-28, G1: the dashboard has a side menu, a chromosome map on the Overview and grades drawn as filled cells instead of green, amber and red, so strong evidence for a risk no longer looks like good news. Why: docs/design.md and ADR-032. To reverse the grade colours only, restore `OVERALL_PILL` and `CALL_PILL` in viewer/src/lib/evidence.ts.
- 2026-12-28, G1: Brain & mind variants are not on the map, because some are the same variants Health hides until revealed. To add them, add a branch in viewer/src/lib/marks.ts.
- 2026-12-28, B6: the next `wgs run` redoes the variant store, annotation, re-count and phasing, and scores the polygenic scores again; that last part can take hours if the matched variants change. New findings may appear at sites with two different changes. To reverse, revert the merge of B6.
