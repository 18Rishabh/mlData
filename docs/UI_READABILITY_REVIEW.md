# UI readability review - 22 September 2026

Scope: analysis only. Current React components and CSS reviewed. Browser inventory
returned no apps/browsers; no current rendered mobile/laptop visual QA was possible.
No application code or deployment changed.

## Findings and proposed priorities

1. Consistent names and heading hierarchy. Navigation says Pulse, eyebrow Market
Pulse, heading Market Intelligence. Decide leads to Valuation and trading context,
including a valuation placeholder. Use News & events consistently; move unfinished
valuation out of primary navigation. Give each page one descriptive heading and a
one-sentence purpose. Section headings 18-20px; page headings 24-28px.
2. Readability. Current CSS uses 10px mobile freshness/nav, 11px chart readout and
news metadata, 12px supporting content. Target body 15-16px, metadata 12-13px,
stronger section separation and consistent label/value hierarchy. Verify contrast
and text zoom in a real browser before claiming accessibility compliance.
3. Mobile navigation. Seven buttons with minimum 54px plus gaps exceed a 320/375px
viewport. Proposed fixed five-item nav: Overview, Options, News, Alerts, More.
More contains History, Learn and current context/Decide. Desktop can retain all
useful destinations with clearer labels. Preserve access to existing information.
4. Reading order. App renders banner and freshness on every page, even News/Learn;
Options/History render recorded analysis before their main content. Put page title
and primary task first, recorded comparisons below current options, history journal
below session summary. Consolidate freshness into one compact status with details;
keep a visible warning wherever stale values affect interpretation.
5. Overview: index and point/percent change, plain-language summary, chart, key
levels, setups, then advanced indicators. On laptop use chart plus summary/levels
side column; verify 1024/1280px so the current 1050px collapse is not awkward.
6. Beginner language: Market summary; Demand & supply zones; Option bid/ask & spread;
Potential setups; Recent sessions. Explain OI, IV, ATM, EMA next to first use using
tap/keyboard-accessible disclosures, not hover-only tooltips. Keep price-derived
zones distinct from actual option quotes; never imply visible resting orders.
7. News: headline first, source + time next, limited labeled relevance/direction
chips. Put secondary filters behind a Filters control on phones; retain clear
active filters/reset. Do not present headline heuristics as predictive impact scores.
8. Chart: retain timeframe buttons; put secondary overlays in Chart settings.
Readable open/high/low/close values and a clear reset-view action. Maintain vertical
page scrolling and usable chart touch interaction; verify on device.

## Suggested implementation sequence

A. Consistent headings/labels, typography, section spacing and beginner explanations.
B. Five-item mobile navigation, page-specific status and reading order.
C. Chart controls and compact news/option content refinements.
D. Visual checks at 360, 390, 768, 1024 and 1440px; keyboard and 200% zoom checks;
long titles, stale/loading/error/missing data states; relevant tests and build.
Deploy only after implementation/checks under user authorization. This review does
not add feeds, indicators or features; it reorganizes existing information.
