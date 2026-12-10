# GridironHQ design system — approved direction
Product descriptor: Fantasy football intelligence. Marketing tagline: Think ahead. Play smarter. Final logo deferred; wordmark Gridiron in white, HQ in blue. No repo rename or trademark clearance implied.

## Tokens and shell
Single dark theme. Inter, sans-serif fallback; tabular numerals. Background #0B1016; sidebar #111922; panels #17212C; primary #75BDEB; analytics accent #C3E4FA; text #F5FAFF; secondary #9EB1C3; borders #2B3D4D; selected #20384B; positive #4ADE80; negative #F87171; uncertainty #FBBF24. Functional colors supplement labels, never replace them. 28px page title, 14px body, 13–14px tables, 10px card radius, 20px card padding, 24–32px page padding, 16–24px gaps. 1440×900 reference, 1280×720 minimum desktop review. Full available content width, 12-column grid. No oversized serif hero, giant blank regions or excessive nested cards.

Persistent sidebar 232px expanded / 64px collapsed. Wordmark, league/season selector, MANAGE (Home, My Team, Transactions), LEAGUE (League Overview, Matchups, Playoff Race), HISTORY (Season Archive, Record Book), Settings at bottom, connection/private beta context. Header 64px: breadcrumb, week, manager, refresh, freshness. Remember perspective; selecting manager is not authentication. Preserve relevant context across routes, browser back/reload; historical season controls independent. Refresh checks source, not an unconditional simulation. No disabled future navigation. Keep existing advanced tools reachable via Settings. Preserve responsive and keyboard behavior.

## Components
- Metric cards: label, prominent value, unit/context, optional comparable change in percentage points, compact stat strip. Missing is not zero. Probability bars only for eligible evidence.
- Tables: compact sortable headers, numeric right alignment, sticky header when scrolling, selected manager blue, meaningful cutoff lines, search/filter, stable identity and drilldowns. Avoid excessive gridlines. Ties and scope explicit.
- Player identity: compact name/position/team/status; optional licensed headshot; reusable detail drawer preserving scroll/filter, Overview/Game log/Outlook, observed vs projected.
- Matchup card: upcoming projected scores, active actual and supported remaining/final estimates, completed actual result/margin; show remaining players only if verified. No fake win probability. Reuse across Home, Matchups, Archive.
- Charts: selected manager blue, context muted, clear axes/units/legend, hover and keyboard-accessible data alternative; categorical colors when needed. Line for trends, horizontal bars for comparisons, heatmap for distributions, bands for uncertainty. Sampling intervals are not model uncertainty. Darker background means more probable density rendered brighter/more opaque, with calibrated legend.
- Decision builder: before/after roster, add/drop or send/receive, legality, explicit analyze, pending/cancel/recover, retained comparison and uncertainty. One primary action per section.
- Evidence states: current/precision met, preliminary/precision unmet, stale/update available, running, unavailable, connection failed with saved data. Distinguish source check, snapshot and run time. Technical IDs/config/errors behind evidence disclosure, not hidden entirely. Never imply no actionable moves when no analysis exists.
- Controls: blue primary, outlined secondary, text tertiary, muted disabled; underlined active tabs, focus states, loading and error recovery. No decorative controls.

## Acceptance
Compare screenshots at both reference sizes; test collapsed sidebar, route/context retention, keyboard, overflow, missing/stale/preliminary and failure states. Functional and visual acceptance separate. No invented values, no auto expensive runs on navigation, no loss of retained evidence or existing capabilities. Reference mockups are illustrative, not real data or permission to implement new analytical contracts.
