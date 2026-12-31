# War Room user guide

War Room helps you examine a league's remaining season and compare hypothetical roster changes. Start with a validated snapshot, run a baseline, then inspect paired results for a specific exchange or a bounded search. It retrieves ESPN data **read-only** and never submits trades, waiver claims or other real transactions.

This guide owns current operating procedures. [INTERFACE](INTERFACE.md) owns product/design standards, [METHODOLOGY](METHODOLOGY.md) analytical meaning, [DATA](DATA.md) source authority, [VALIDATION](VALIDATION.md) evidence and [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) executable contracts. Requirements remain binding under [authority and precedence](../AGENTS.md#authority-and-precedence). War Room is **not formally released**.

## Contents

1. [What you can do and how to read this guide](#what-you-can-do-and-how-to-read-this-guide)
2. [Install and launch safely](#install-and-launch-safely)
3. [Configure your ESPN league](#configure-your-espn-league)
4. [Refresh and choose validated data](#refresh-and-choose-validated-data)
5. [Run a baseline and evaluate hypothetical changes](#run-a-baseline-and-evaluate-hypothetical-changes)
6. [Interpret and compare results](#interpret-and-compare-results)
7. [Monitor, cancel and reopen analyses](#monitor-cancel-and-reopen-analyses)
8. [Local persistence, troubleshooting and safe shutdown](#local-persistence-troubleshooting-and-safe-shutdown)
9. [Advanced existing CLI workflows](#advanced-existing-cli-workflows)

## Protecting draft preparation during recovery

Preview a saved mock draft before restoring. The preview flags changes to shortlist order or membership, player research, personal notes, preseason sources, rule history and season handoff inputs. Download the current session if you need either version. Cancel leaves the saved session unchanged. A matching pick ledger alone does not guarantee identical preparation.

## What you can do and how to read this guide

Use the guide in order for a first session, or jump to the task you need:

| Your question | Where to work |
|---|---|
| What might happen if current rosters evolve under the configured policies? | Submit a baseline in **Simulation Center**, then open **Playoff Race**. |
| How does a particular exchange affect the league? | Build and intentionally evaluate a draft in **Trade Lab**. |
| Which actions in a selected finite universe look promising? | Submit an **Action search** in Simulation Center; inspect retained results in **Opportunity Explorer**. |
| Has work finished, can I cancel it, or can I inspect an earlier result? | Use Simulation Center's **Monitor** and **History**. |

Opening a viewer or selecting players does not launch an analysis. The application uses a provisional outcome model; results are conditional on its assumptions and the available evidence. A search can finish with incomplete coverage or unresolved rankings. See [current capabilities and limitations](../README.md#current-capabilities) before treating an output as advice.

Current-week simulation uses verified final actuals for completed players and existing full-game draws for unstarted and verified in-progress players. An in-progress draw uses the ESPN projected final score as input and can fall below the points already scored. It does not model a conditional remaining performance. Current-week transactions preserve observed lineup locks and prior scoring. Weekly Deep Dive, League Insights, automatic application-analysis resume and a saved manual-scenario comparison library remain unavailable. Exact support is in [partial-week methodology](METHODOLOGY.md#supported-execution-states-and-pregame-equivalence).

## Install and launch safely

Use a trusted local Windows machine, PowerShell 5.1 or 7, Git, a private writable checkout, 64-bit Python 3.12 with the `py` launcher, and Node **24.x, starting at 24.15.0**, with `npm.cmd` for the locked frontend toolchain. Python **3.12.10** and Node **24.19.0** are the recorded tested contributor versions, not a fresh clean-machine certification. Setup checks the stable three-part Node version and `npm.cmd` before installing dependencies; other major versions, Node below 24.15.0 and prereleases are rejected. `-VerifyOnly` checks an existing installation without requiring frontend-build prerequisites. **Node Toolchain Compatibility** was accepted in [PR #156](https://github.com/tdkelley2001/fantasy_football/pull/156). Clean-machine acceptance remains separate. Preserve dependency errors rather than forcing installation or updating locks.

1. Open PowerShell and obtain the repository:

   ```powershell
   git clone https://github.com/tdkelley2001/fantasy_football.git
   cd fantasy_football
   py -3.12 --version
   node --version
   npm.cmd --version
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-local.ps1
   ```

   Setup downloads locked dependencies unless cached, creates `.venv`, builds `frontend/dist` and prepares private output directories. It does not require ESPN credentials. The execution-policy option affects that PowerShell process only; respect your organization's restrictions.

2. Complete [league configuration](#configure-your-espn-league) before your first refresh. The server can start without credentials or a settings file; configuration-dependent actions will then fail closed.
3. From the repository root, launch:

   ```powershell
   .\scripts\start-local.ps1
   ```

   Wait for the healthy printed URL, normally `http://127.0.0.1:8000/`. Open that URL yourself if the browser does not open. Ordinary use needs no Vite development server.

Keep the service on loopback. The only supported proxy design for this package is the opt-in [private website](#private-https-website). Public hosting, other proxies, port forwarding and untrusted shared-machine access are unsupported. Local origin checks are not user authentication. Use [safe shutdown](#safe-shutdown-and-recovery) rather than stopping an unknown process.

For an existing installation, optional `.\scripts\setup-local.ps1 -VerifyOnly` checks the prepared environment/assets and creates output directories; it does not install/build or prove a clean installation. Repeating ordinary setup reinstalls/rebuilds without deleting SQLite data. Close your own Vite processes normally first. Custom `-PythonLauncher`/`-VirtualEnvironment` setup and matching start `-PythonExecutable` are explained in [CONTRIBUTING](../CONTRIBUTING.md#development-environment-and-checks).

## Configure your ESPN league

1. In the repository root, create the ignored settings file if absent:

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. Edit it privately with your authorized league settings:

   | Setting | What to supply |
   |---|---|
   | `ESPN_LEAGUE_ID` | Your league's positive integer ID; replace the example placeholder. |
   | `ESPN_SEASON` | The intended season as a positive integer; it is not inferred from today's year. |
   | `ESPN_S2` and `ESPN_SWID` | Leave both blank for public access, or supply both from your authorized private-league session. An incomplete pair is invalid; expired sessions may fail. |
   | `FANTASY_FOOTBALL_RULE_CONFIG_PATH` | Optional path to independently supported manual-rule YAML for browser refresh, described below. |
   | `SNAPSHOT_DB_PATH` | Optional Python settings/CLI database path; **does not configure the launcher**. |
   | `LOG_LEVEL` | DEBUG, INFO, WARNING, ERROR or CRITICAL; default INFO. |

3. Restart after deliberate configuration changes. Python settings read `.env`, then the process environment takes precedence, **including empty inherited values**. Editing the file may therefore leave an inherited setting active. Check names/settings privately; never paste cookie values into logs, issues, PRs or screenshots.

The default settings file must exist when Python settings load; server startup itself does not load it. An empty SNAPSHOT_DB_PATH is invalid rather than a request for the default.

### Choose the intended local database

For the launcher, explicit `-Database` overrides process `WAR_ROOM_DATABASE`, which overrides `outputs\fantasy_football.sqlite3`. It does not read `.env` for that choice. Publication/inspection CLIs instead use explicit `--database`, otherwise Python settings' `SNAPSHOT_DB_PATH`. If using both browser and CLI, deliberately point them at the same private file. Changing `.env` alone does not move launcher data. A different database can legitimately have an empty snapshot list.

Launcher parameters override process variables, then defaults; these settings do not come from `.env`:

| Start parameter | Process variable | Default |
|---|---|---|
| `-Port` | `WAR_ROOM_PORT` | `8000` |
| `-Database` | `WAR_ROOM_DATABASE` | `outputs\fantasy_football.sqlite3` |
| `-Frontend` | `WAR_ROOM_FRONTEND` | `frontend\dist` |
| `-LogDirectory` | `WAR_ROOM_LOG_DIRECTORY` | `outputs\logs` |
| `-RuntimeDirectory` | `WAR_ROOM_RUNTIME_DIRECTORY` | `outputs\runtime` |

Relative launcher paths resolve from the repository, where its child runs. `-PythonExecutable` defaults to `.venv\Scripts\python.exe`; `-ReadinessTimeoutSeconds` defaults to 30. `-NoBrowser` leaves opening the printed URL to you. For example:

```powershell
.\scripts\start-local.ps1 -Port 8123 -Database "D:\Private Fantasy Data\league.sqlite3" -NoBrowser
# Open http://127.0.0.1:8123/ yourself.
.\scripts\stop-local.ps1
```

Start refuses a foreign occupied port or a matching owned instance with different paths; stop before changing paths. If you customize the runtime directory, use matching `-RuntimeDirectory` on stop or retain the same `WAR_ROOM_RUNTIME_DIRECTORY` in that shell. Stop recovers port/database from authenticated metadata. Use a distinct runtime directory per deliberately separate instance. A custom snapshot path derives run history with `Path(database).with_suffix('.runs.sqlite3')`. Direct Python server defaults and CLI path differences are specified in [Configuration and path precedence](TECHNICAL_REFERENCE.md#configuration-and-path-precedence).

### When ESPN cannot establish a rule

Use manual rules only when independently supported evidence fills an allowed gap. For browser refresh, place validated YAML in an ignored local file such as `config/league_rules.local.yaml`, set `FANTASY_FOOTBALL_RULE_CONFIG_PATH`, then restart. Relative rule paths resolve from the working directory, not the settings file's parent. A valid profile does not prove a rule was applied: inspect the published capability/provenance findings.

Profile availability requires YAML to parse and validate for the configured league/season before it is advertised. Do not copy synthetic fixture league settings, override known ESPN facts or invent bracket, tie, IR or acquisition mechanics to make a run start. Some valid league formats remain unsupported. [Rule authority](DATA.md#rules-and-manual-authority) explains the boundary. Advanced retrieval CLIs require their own explicit `--manual-config`; they do not inherit that browser rule-path setting.

### Configurable league settings

Settings shows saved scoring and acquisition restrictions and the supported
production market boundary. An unavailable restriction differs from an explicitly
unlimited saved restriction. Other redraft market modes remain offline modeled
research; existing manager decision and explicit submission workflows remain
available within their supported league settings.

## Refresh and choose validated data

If the app reports that the configured store is unavailable, restore access to the original database and choose **Try again**. If the database moved, restart with the correct database path. **Open refresh** shows refresh status and allows a retry after storage is available. Refresh uses the same configured store and checks it before contacting ESPN.


1. Open **Refresh ESPN league**. Confirm the configured league, season and public/private access mode. If the profile is unavailable, correct its reported configuration problem first; credentials remain server-side.
2. Submit the refresh. The browser sends no explicit first week and preserves the ESPN current scoring period. Completed, unstarted, and in-progress games can be evaluated when their required lineup, score, projection, standings and carry evidence reconciles. Unresolved required evidence blocks execution.
3. Review validation findings, missing projections, explicit zeros, unresolved capabilities and the published snapshot ID. A snapshot is an immutable as-of collection of league evidence, not a continuously updated live model. Each publication appends a new identity rather than rewriting the earlier snapshot.
4. Confirm which snapshot is active. A successful publication selects its new snapshot; you can also deliberately choose a retained snapshot in **Active snapshot**. Check league, season, publication/retrieval context and simulation horizon in **League context → Source & build**. Older data can remain selectable; it must not be mistaken for current advice.

A refresh can preserve an ESPN roster with excess bench assignments and enough
vacant starter slots. Observed-week simulation can carry those exact assignments
when the snapshot supplies the required lock and scoring evidence. Normal
capacity limits apply to the teams changed by a simulated move. Inspect **Live
scoring boundary** for any remaining evidence limitations.

Background baselines can use up to two engine workers within the existing local
budget. When one worker is allocated, it runs paths sequentially in a child
process. A configuration with no child allowance still runs paths in-process.
Cancellation is confirmed after
analytical work has stopped. If shutdown remains pending, use the normal launcher
recovery procedure and leave the run-store lease in place.

### Identify the simulation boundary actually used

Read the refresh finding **Simulation boundary: week …** and the selected snapshot's **Simulation horizon**. Simulation Center also exposes **Live scoring boundary**, including **Supported V1 start** when established; unresolved values remain unresolved. Analyses use the selected published snapshot's first simulation week and evidence, not a newly inferred week just because you opened a viewer later.

The normal refresh panel has no week override. Advanced CLI explicit weeks retain their strict source/boundary checks. Do not choose a later week to bypass missing evidence. Kickoff timestamps and absent scores do not establish completion.

If refresh reports a late error, inspect any publication identity/committed indicator before retrying: publication may already have committed. Closing the refresh view keeps background status observation and server work running; publication itself cannot be cancelled. Reopen the panel to inspect the process-local refresh. [Refresh semantics](TECHNICAL_REFERENCE.md#commit-and-cancellation-boundaries) describe the precise limitation.

Missing projections are not confirmed actual zeros or proof a player will not participate. Policy-imputed zeros and explicit ESPN zeros remain distinct. A snapshot passing preservation validation can still lack an analytical capability. Inspect the finding; do not edit the snapshot or supply guessed evidence. Startup selects the newest saved snapshot for the configured league/season; saved snapshots remain in league context. Set `WAR_ROOM_AUTO_REFRESH=true` in local configuration to opt into read-only retrieval on startup; the default displays cached data and offers **Refresh now**. The header shows the actual league name and retrieval time; cached data is not a claim of a fresh ESPN observation.

**League Overview** shows **Recent results** for the latest completed regular-season matchup period that reconciles with the active snapshot's standings. The panel uses the saved snapshot's scores and can be unavailable if evidence is incomplete. Open **League Overview → All matchups** or choose **League Matchups** in navigation. Select a period to browse completed scores or scheduled pairings. Refresh and choose the latest validated snapshot to see newer results.

## Browse the local Season Archive

Configure `WAR_ROOM_HISTORY_ARCHIVE` with the local schema-2 archive path, `WAR_ROOM_HISTORY_SOURCE` with its JSON source record containing `revision` and `sha256`, and `WAR_ROOM_HISTORY_LEAGUE_ID` with the matching ESPN league ID. Set all three process environment variables in the terminal before starting War Room. Absolute paths let the launcher resolve the files consistently. Keep both files outside Git.

Use the header's **Manager perspective** and the archive's **Season** selector to see a mapped manager's archived finish above the league standings.

Open **Season Archive** directly under **History** in navigation.

Open **Records & Leaderboards** under **History** to see regular-season
wins and points records for completed seasons. Choose a season to rerank
its teams and select a season link to open its archived standings.

The server validates the pair on startup and serves the completed-season projection to **Season Archive**. A bad or incomplete configuration fails startup with a diagnostic. An app started without any of these variables remains usable and reports that history is unconfigured. To adopt a newer valid archive, restart with its matching source record. The app keeps serving its validated in-memory history while running.

## Choose a manager perspective

For local CGL use, set `WAR_ROOM_MANAGER_CROSSWALK` to the absolute path of a private JSON file with `league_id` and `owners`. Each owner entry maps an ESPN member ID to a CGL `manager_id` and `display_name`. Keep this file outside Git. The server validates it at startup. Optionally set `default_manager_id` to a CGL manager key from the same file. It applies when that manager resolves to one primary team on the active snapshot and there is no valid remembered choice. The manager endpoint compares the initial and reconciliation ownership sources of the selected saved snapshot and returns only matched CGL labels, keys and teams. ESPN member IDs stay on the server.

Choose a manager in the header, then open **My Team → Team Overview** to choose a manager. The browser remembers the selection for the league and season. If a new snapshot lacks a matching membership, choose again. An unmapped owner remains unavailable as a selectable manager. The selector does not change the analysis snapshot or grant privileges.

## Run a baseline and evaluate hypothetical changes

Baseline, Trade Lab and action search use the [mandatory marginal-lineup roster policy](TECHNICAL_REFERENCE.md#automatic-roster-execution) for new simulations. When a required acquisition needs a drop, the policy uses the approved full-horizon lineup valuation and snapshot ownership evidence. Missing evidence required for a drop stops the run. Retained historical results keep their original policy and identity.


On a snapshot with verified trade timing, choose **Use effective timing** to schedule the draft. Each step then starts at **Earliest eligible**. Choose **Selected week** to reveal the week selector and delay that whole exchange. The displayed effective week accounts for all involved players and preceding steps. War Room assumes immediate hypothetical approval and preserves existing game locks. An exchange that needs additional roster moves to fit at its effective boundary is unsupported.

When the snapshot verifies timing but season scoring is unavailable, Trade Lab
still shows the effective week and the scoring limitation. Evaluation remains
unavailable until the needed scoring evidence and mode are supported.

Choose **Evaluate Trade** to compare the unchanged and hypothetical seasons
under the same evidence and policies. Review the trade participants first and
expand the league, matchup and postseason details as needed. Choose
**Explore probabilities** for optional matched Monte Carlo analysis using
the same committed trade when sampling is supported. Committed edits or a
snapshot change clear the comparison.

### Project one season

**Home** opens with the selected saved snapshot and its retrieval time. If startup
refresh is enabled, you can use saved data while War Room refreshes ESPN. A
validated publication becomes active automatically. A failed refresh leaves
saved data selected and offers refresh details for recovery.

Set `WAR_ROOM_AUTO_BASELINE=true` in local configuration to opt in to a
baseline after each verified ESPN refresh. This setting is independent of
startup ESPN refresh. A newer verified snapshot stops superseded automatic
work, and only the newest pending forecast starts after it stops. Explicit
Simulation Center jobs keep their place. Use **Open run operations** to
inspect the queued run, stop reason and result precision.

Home and League Overview read the selected saved source and available
retained evidence. Home links directly to lineup, waiver, trade and plan
workflows with the same manager perspective. In League Overview, select
**Check lineups** on a supported pregame pairing to inspect independently
verified projected totals, or open a mapped team's manager outlook.
Earlier retained forecasts have a separate historical link. The model,
source and precision remain visible separately. Start new analysis through
its explicit action.
**Home** distinguishes observed standings from the projected regular-season
outlook. Open **Playoff Race** for the full forecast. If preparation fails, retry there. When evidence is
unsupported, review the reason and refresh or select a different saved snapshot.
On mobile, use the Journey's week buttons to jump to the first week, the snapshot
boundary when available, or the last displayed week. In Postseason Outlook,
choose **Championship** or **Consolation** when both are supported. **Your team** starts open on Home when a manager is mapped, or select any team
for its observed roster and season detail.

Home also shows a **Saved forecast** when a compatible baseline is retained.
If Simulation Center says the snapshot cannot support **Match projected season policies**, clear that checkbox to request the observed current-week lineup, or refresh and review the available scoring boundary. The observed lineup still needs verified current-week evidence.

In Simulation Center, select **Match projected season policies** before
submitting a baseline for this card.
Compare **Forecast snapshot** with the active snapshot time near the league
name. A result labeled **Earlier snapshot forecast** describes the league
at its own retrieval time. **View saved forecast in Playoff Race** opens the
exact saved run without submitting work or switching your active snapshot.
If a baseline is queued or running for the active snapshot, the card shows
that status while keeping the prior result dated and available. The card
updates when a compatible forecast is ready.

**Last successful ESPN check** shows the last verified refresh since the local
service started. It is separate from the retrieval time of the snapshot you
selected. A failed refresh leaves the previous successful check time in place.

Expand **Projected season details** to inspect weekly scores, lineups, and modeled
transactions. A projected champion is the winner of this single scenario. Choose
**Monte Carlo** to show compatible probability estimates or configure a matching
run while keeping the projection in view. Open **Forecast details** to change the
compatible completed run or inspect retained forecast evidence. **Open run
operations** in the header opens monitoring and run history.

### Check and analyze a waiver or free-agent move

In **Transactions > Waivers & Free Agents**, choose **Find acquisition
options** to inspect the saved matchup, optimal lineup and legal
hypothetical acquisitions. Review current-week projected points and
remaining-season roster value separately. Narrow discovery by position
when coverage is incomplete. Stage a move to populate the manual draft,
then use **Check this move** before requesting analysis. Discovery does not
submit simulations or report championship odds.

Open **Transactions > Waivers & Free Agents**, stage a player, and choose
a drop if needed. Select **Check this move** to inspect saved-roster
eligibility and destinations for that exact add with the selected drop, if
any. A waiver option assumes a successful claim. Choose **Analyze this move**
to submit the bounded hypothetical analysis. If the checked draft or saved
source changes, check the move again before submitting. Make any actual roster transaction in ESPN.

Open the completed analysis to see the exact evaluated move, how roster
and outcome estimates changed, and what evidence is missing. For trades,
the proposed transfers appear separately from forced drops and automatic
additions. Both teams' modeled impacts and available weekly lineup changes
remain inspectable. Manual-trade paired intervals describe simulation
sampling uncertainty. Achieved precision remains unverified. Use
**Check saved result freshness** to check the latest verified source
without submitting work. If ranking is unresolved, the saved result does not establish
a best move. Reloading the exact Saved Analyses link reads existing
evidence. If the draft check reports earlier evidence, select the latest
saved snapshot and check again.

### Evaluate a specific exchange

1. Open **Transactions → Evaluate** on the selected snapshot. Choose teams and rostered players,
   then add the exchange as a committed draft step. Pins protect players
   against structural completion drops. They do not grant ESPN permissions.
2. Review the committed exchanges and their timing, then choose **Evaluate
   Trade**. The participant summary compares projected ranks, seeds, placements,
   and points against the unchanged season. Expand the roster editor to edit an
   imported exchange, or open the result details for league-wide and weekly effects.
3. If you need probability estimates, choose **Explore probabilities**.
   Review the matched baseline, path coverage, precision and limitations.
   The paired comparison uses its own matched baseline.
4. Evaluate again after committing draft or policy changes. Reopening a retained
   Monte Carlo result does not reconstruct its editable draft.

Review [interpretation](#interpret-and-compare-results) before acting outside War Room. No counterparty acceptance, waiver-claim success or ESPN submission is predicted. Backend legality/evidence validation remains authoritative and can reject the scenario. Manual completion and ordinary future-week transactions have different roles; [MANUAL_SCENARIOS](METHODOLOGY.md#explicit-scenarios-and-one-time-completion) owns the exact analytical rules.

### Check an ordered transaction plan

In **Transactions > Trade Analyzer**, use **Ordered transaction plan**
to edit or reorder up to three actions on the selected saved roster.
Use **Add acquisition to plan** or **Add exchange to plan** to carry a
discovered move into the same draft. For acquisitions, select the exact
destination and optionally an explicit linked drop. **Check ordered plan**
shows the roster after each action and stops at the first blocked step.
Expand a failed-claim branch to see how that failure affects later moves.

**Explore nominated combinations** checks bounded alternatives around the
players already in the draft. Selecting an alternative copies its actions
into the editor. A verified full-week branch can be submitted explicitly
with **Submit checked plan analysis**. Select all claims succeeding or
one claim failing. Each branch has its own checked identity and results
apply only to that outcome. Open the accepted run under **Saved Analyses**
to inspect or cancel it. Achieved precision is unverified. Blocked branches
and observed-lineup or partial-week plans remain preview-only.

### Search a finite set of alternatives

In **Transactions > Trade Finder**, use **Discover exchanges** to look across
the league or select a partner, player, or position. Enable two-player
packages to include uneven exchanges. Compare the two teams' weekly lineup
points and remaining-season roster value separately. Inspect automatic drops
and additions under modeled roster completion. A gain for both rosters is
conditional on the modeled exchange and says nothing about acceptance.
Coverage shows how much of the saved player pool could be evaluated.
Later trades show the verified effective week. Their remaining-season
comparison starts at that boundary and assumes the saved rosters persist
until then. Exchanges requiring extra moves unavailable to timed analysis
appear under **Incomplete evidence** as structural hypotheticals.

Use **Stage exchange in Trade Lab** to edit the exact transfers or submit an
explicit comparison. The ranked tables and staging do not start a run.

In **Transactions → Discover**, choose a requesting team and counterparty, then
select **Find projected trades** for a bounded one-for-one preview. Expand
a candidate to inspect the exchange, timing and participating teams' projected
ranks. Live trade timing requires verified platform evidence. Candidate and
evaluation coverage are reported separately, and unevaluated candidates are
labeled.

**Open in Evaluate** loads a supported exchange into an empty draft. When
there is existing work, choose **Replace draft** or **Keep current draft**.
Evaluate contains the full weekly comparison. Candidates without a supported
handoff retain their available evidence in Discover.

Choose **Find more types of moves** in Discover to configure and submit a
broader search. Follow progress there, or use the header run-status control
for detailed monitoring and cancellation. Completed results open in Discover.
Use **Prior analyses** to reopen a completed opportunity search or trade
comparison for the current snapshot. Reopening a comparison preserves its
original evidence without reconstructing its editable draft.

Use a snapshot with a supported full-week simulation start. Opportunity Explorer
cannot apply completed search actions as initial roster edits in a partial-week
simulation. For a specific trade during the current week, use **Trade Lab** and
review the verified effective week.

1. In **Transactions ? Discover**, expand **Find more types of moves** and choose the requesting team. Select supported action families, counterparties and outgoing/incoming/acquisition pools. Begin with a small explicit universe and bounds; acquisition pools are unowned players, not outgoing roster players.
2. Review the **Candidate universe preview** and effective request. Expand individual player pools to inspect or adjust them. Counts and preflight errors remain visible when the pools are collapsed. **Include only selected** with no selections is invalid, not “all players.” Preview pool counts are not proof all feasible paths will be generated or evaluated. Advanced path/state/candidate/time/worker limits can cap work; response-page size does not cap the computation.
3. Choose **Submit action search**, then monitor it. Open a completed run in
   **Transactions → Discover**, under **Retained action searches**. The
   retained paths remain inspectable with their original coverage and results.
   Their result records do not supply editable timelines.
4. Filter **Action**, **Authorization**, **Acquisition** and **Evaluation** and select a supported sort. Inspect the selected path's ordered actions, required assumptions, caveats and all-team effects, not only its requesting-manager impact.
5. Compare up to four paths in the local comparison tray for that retained search. Distinct paths can share the same completed state and numerical evidence; they are not independent replications. Changing snapshot/run clears incompatible local comparison context.

An authorized action, a structural hypothesis and a conditional waiver are different categories; none promises success on ESPN. Unevaluated candidates have unavailable analytical impacts. “Competitive” or top displayed impact is not a proven global optimum. [action-search methodology](METHODOLOGY.md#decision-evaluation-ranking-and-limitations) defines coverage and unresolved ranking.

## Interpret and compare results

### Probabilities, changes and intervals

A championship probability is an estimated frequency under the chosen model and snapshot. **Illustration only:** a change from 10% to 12% is an increase of **2 probability points**, not a 2% relative increase. Those numbers are not an observed War Room result.

Paired comparisons show the change and its sampling interval in percentage points (pp). An advanced search target of 25 pp submits a probability fraction of 0.25. The effective request review shows both units. [Application unit contract](TECHNICAL_REFERENCE.md#validation-nulls-and-compatibility)

Use the supplied **paired** interval for a hypothetical comparison. Do not subtract endpoints from two standalone probability intervals to construct one. Different seeds/models/paths or snapshots are not a matched comparison simply because you selected the same manager. Current supported comparisons are the engine's within-analysis paired outputs and Explorer's same-search path tray, not a general saved-scenario comparison library.

Confidence intervals describe **Monte Carlo sampling uncertainty** under the configured model. They do not establish player-model calibration, real-world accuracy, causal certainty or optimal decisions. More paths cannot repair missing source evidence or a wrong model. Repeated-look paired precision has an unresolved statistical review boundary under Progressive Inference Coverage; narrow displayed intervals are not a blanket certification. [numerical methodology](METHODOLOGY.md#paired-comparisons-and-probability-units) owns the numerical definitions.

### Read status before ranking

| What you see | What to conclude |
|---|---|
| Completed run | Execution committed a result; inspect analytical completeness separately. |
| Precision target unmet / resource cap | Results can be available with wider uncertainty; completion is not convergence. |
| Incomplete candidate or state evaluation coverage | Some requested alternatives lack promised evaluation; a visible leader need not be globally best. |
| Unresolved ranking / competitive candidate | Uncertainty or incomplete work prevents a confirmed winner; inspect the evidence without calling it resolved. |
| Unevaluated / Unavailable / null | No supported estimate is available; never substitute zero. |
| Explicit estimated zero | A possible reported estimate, not proof the real-world event is impossible; its interval may be nonzero. |
| Cancelled, Failed or Interrupted | An unsuccessful execution state, not a completed analysis. |

Observed records/standings/points are snapshot facts, not forecasts. Missing paths or unresolved capabilities must stay visible; do not treat summaries conditional on valid completed work as unconditional league probabilities. Keep snapshot, model, policies, seed/path exposure and coverage attached when comparing or sharing results. The existing interface provides exact text alongside charts; use text and detail views rather than color alone.

## Monitor, cancel and reopen analyses

1. Use **Simulation Center → Monitor** to inspect the selected run's lifecycle and actual progress. **Queued**, **Running** and cancellation-pending states are not terminal. Baseline/manual progress can be coarse; there is no guaranteed countdown or percentage for an unknown universe.
2. To stop work, request cooperative cancellation and wait for acknowledgement/status. An active analytical batch can finish first; already committed completion can win the race. Closing a tab, panel or workspace does not cancel accepted server work. Do not automatically resubmit an ambiguous submission error: the backend may have accepted it.
3. In **History**, use the current snapshot's type/status/text filters and select a retained run. The browser starts from the newest 50 returned records and filters locally, so an absent row is not proof it never existed. Expired/deleted/unavailable results cannot be reopened.
4. Use **Open results** for a completed available run: baseline opens Retained forecast evidence, action search opens Explorer, and manual opens Trade Lab's retained result. Opening history does not resimulate it or restore a historical editable draft. Recheck identity and age before using older output.

History is bounded, not indefinite. A confirmed terminal-run deletion removes that run's retained analytical data, not immutable source snapshots. Restart classifies unfinished application work as interrupted; there is **no automatic HTTP analysis resume**. Numerical checkpoints are a separate engine facility.

Application [admission limits](TECHNICAL_REFERENCE.md#application-admission-and-resource-policies) can reject a valid request or a full queue before work is accepted; a displayed-row limit is not a computation budget. [Retention starts at submission](TECHNICAL_REFERENCE.md#retained-run-store-and-retention-policy), so a long-running analysis can leave little time to reopen its result after completion. Keep needed user-owned exports separately; history is not a backup or permanent archive.

The current Simulation Center export downloads **run metadata JSON only**, not a saved request/draft or the full candidate/state dataset. The engine's configured all/filtered JSON/CSV export is a different advanced capability. Exported files are user-owned; they are not automatically reimported or reused as current search context. Details remain in [retained-result ownership](TECHNICAL_REFERENCE.md#ownership-and-lifetime) and [export boundaries](TECHNICAL_REFERENCE.md#existing-exports-and-deferred-parity-requirements).

## Local persistence, troubleshooting and safe shutdown

### Know what is stored

| Data | Lifetime and care |
|---|---|
| Immutable snapshot SQLite, normally `outputs/fantasy_football.sqlite3` | Published source evidence remains after shutdown. Do not edit canonical rows or remove it to retry an analysis. |
| Application run SQLite, normally `outputs/fantasy_football.runs.sqlite3` | Separately bounded retained runs/results/lease state. Custom snapshot databases have an adjacent `.runs.sqlite3` file. Expiry/deletion follows current policy, not perpetual history or a promised continuous cleanup timer. |
| Temporary engine search scratch | Execution-owned indexes/queues; not permanent application history. The engine closes temporary indexes on failure before result handoff. See [Search Scratch Cleanup](TECHNICAL_REFERENCE.md#ownership-and-lifetime). |
| Numerical recovery checkpoints | Independent numerical lifecycle/identity, not automatic application restart or an unlimited archive; cleanup/expiry obligations remain open. |
| Explicit exported files | Your files; normal application/index cleanup must not silently delete or reimport them. |
| Logs/runtime metadata | Private `outputs/logs/war-room-<run-id>.stdout.log` / `.stderr.log`, plus `outputs/runtime/war-room-server.json` ownership and `war-room-shutdown.txt` control; preserve them for authenticated stop/recovery. |

This is the accepted C13 storage distinction. An output directory is not disposable. Keep settings/cookies, manual rules, databases and WAL/SHM sidecars, research/diagnostic reports, logs/checkpoints and exports private and out of Git, including at custom paths. Browser preferences do not back up server results. Use SQLite-safe backups with the application stopped; do not copy an actively written database or remove a live lease. Exact storage/security contracts stay in [user guide](USER_GUIDE.md#know-what-is-stored) and [application contracts](TECHNICAL_REFERENCE.md#retained-run-store-and-retention-policy).

### Safe shutdown and recovery

1. From the same checkout, run:

   ```powershell
   .\scripts\stop-local.ps1
   ```

   Supply the matching `-RuntimeDirectory` if customized. Stop authenticates the launcher-owned process and listener identity, requests cooperative shutdown and normally waits up to 20 seconds. Some upstream calls/active work can outlive bounded waits.
2. If the verified owned process does not exit or has lost its listener, ordinary stop revalidates ownership and may recover only its authenticated process tree. Completed data remains; unfinished work is not silently resumed at restart. Use the printed diagnostics/private logs.
3. If ownership is unverifiable, preserve the evidence and investigate. Do not kill guessed PIDs, delete runtime metadata/leases or weaken host checks. The optional `.\scripts\stop-local.ps1 -PreserveOnTimeout` diagnostic command deliberately leaves pending authenticated processes intact. Inspect private logs, then rerun ordinary stop when ready for authenticated recovery; keep any custom runtime directory consistent.

Start recognizes an already healthy matching instance but directs an owned process without its listener to stop/recovery. PID reuse, foreign listeners, altered commands and ambiguous or insufficient legacy metadata fail closed. Default refresh/analysis shutdown waits are one/two seconds; active synchronous work can outlive them, and a pending worker retains its lease until quiescent. Bounded waiting does not kill threads. See [T8/T9](TECHNICAL_REFERENCE.md#restart-leases-and-bounded-shutdown) for the executable ownership boundary; none of these instructions authorizes manual process termination.

After a verified shutdown, use the normal start command to reopen. Foreground developer servers have separate terminal ownership; [CONTRIBUTING](../CONTRIBUTING.md#backend-and-vite) explains their workflow.

### Supervised backup and restore rehearsal

Pin the approved Git revision, Python and Node versions, locked dependencies,
and frontend build on the maintainer host. Record the loopback port and
private database, runtime and log directories without copying credentials into
the recovery bundle. Use the existing launcher and shutdown procedure for
that instance. Finish or explicitly cancel owned work and verify shutdown
before taking the backup. Both databases must belong to the same stopped
service. A lease or unfinished job blocks backup. Keep the service stopped
until the copy completes.

From a checkout with the package installed, save both stores and stage a
restore in a new private directory. For the default paths:

```powershell
python -m fantasy_football.app.local_recovery backup outputs/fantasy_football.sqlite3 outputs/fantasy_football.runs.sqlite3 outputs/recovery-copy
python -m fantasy_football.app.local_recovery verify outputs/recovery-copy
python -m fantasy_football.app.local_recovery stage-restore outputs/recovery-copy outputs/recovery-rehearsal
```

Use the exact configured paths if customized. Treat the databases and manifest
as private. Only a directory with a manifest that passes verification is a
recovery pair. Leave failed or partial copies separate from verified backups.
The tool operates on the two SQLite stores. Keep private local configuration,
manual rules, logs and separately exported analysis under their existing
handling procedures.

For an authorized host rehearsal, start the existing launcher with the staged
snapshot database, a free loopback port and separate runtime and log
directories. It finds the adjacent run database. Reopen a known snapshot and
an unexpired exact retained result using saved evidence. Compare IDs,
provenance, precision and expiry with the pre-backup record. Verify that the
app reports stale or unavailable evidence honestly and that passive reads
leave the queue unchanged. Record health and shutdown results and the resource
policy in effect. Use the existing explicit
[refresh](#refresh-and-choose-validated-data) and
[analysis](#run-a-baseline-and-evaluate-hypothetical-changes) procedures only
when authorized for that rehearsal. Keep the original stopped store pair and
prior approved checkout available. To roll back, stop the isolated instance
and select the previous pinned checkout and original pair. Do not overwrite
either database in place.

### Common problems

| Symptom | Useful next step |
|---|---|
| Dependency/build failure | Confirm prerequisites and locked setup; preserve the exact error. Use supported stable Node 24 and npm.cmd; do not force installation or regenerate locks. |
| Windows native-file lock / missing import or frontend assets | Close your own Vite/test processes normally, rerun locked setup and match custom environment/start paths. VerifyOnly does not repair a missing build. |
| Readiness timeout | Inspect the printed private stdout/stderr logs; retain ownership metadata and use authenticated stop/recovery if still alive. |
| Empty snapshot selector | Check the exact database/league/season. A fresh store needs an authorized refresh; there is no bundled persistent demo loader. |
| Profile/access failure | Check settings-file presence, identifiers, complete credential pair, inherited environment and manual-rule league/season privately. Never share credentials to diagnose it. |
| Unsafe week, unsupported rule or capability | Read the finding and source limits; do not invent data or pick another week to bypass it. |
| Port/lease/ownership error | Stop the verified owned instance or deliberately select an available loopback port/private writable store. Preserve ambiguous ownership for diagnosis. |
| Slow/capped run or pending cancellation | Inspect actual work/resource/precision status; page size is not a computation bound. Cancellation is cooperative, not a reason to kill an unknown process. |
| Missing older result | Check current snapshot, browser history limits, expiry and deletion. A viewer cannot reconstruct data that is no longer retained. |

Invalid Host/Origin errors require the printed loopback URL or documented Vite proxy, not weaker guards. Procedures are source-checked against [setup](../scripts/setup-local.ps1), [start](../scripts/start-local.ps1), [stop](../scripts/stop-local.ps1) and [settings](../src/fantasy_football/config.py); they are not newly executed clean-machine or process verification. Current source/rule limits, provisional projections, clean-machine/release evidence remain outstanding; neither setup success nor this guide declares release readiness.

## Advanced existing CLI workflows

These are optional. Run from the repository root and use `--help` before operating on data:

```powershell
.venv\Scripts\python.exe -m fantasy_football.snapshot_cli --help
.venv\Scripts\python.exe -m fantasy_football.scenario_evaluator --help
.venv\Scripts\python.exe -m fantasy_football.live_scoring_diagnostic --help
```

For an existing authorized local snapshot store, explicit paths avoid launcher/settings ambiguity:

```powershell
.venv\Scripts\python.exe -m fantasy_football.snapshot_cli --database outputs/fantasy_football.sqlite3 list --json
.venv\Scripts\python.exe -m fantasy_football.snapshot_cli --database outputs/fantasy_football.sqlite3 inspect --snapshot-id "<snapshot-id>" --detail all --json
.venv\Scripts\python.exe -m fantasy_football.snapshot_cli --database outputs/fantasy_football.sqlite3 verify --snapshot-id "<snapshot-id>" --json
```

Replace `<snapshot-id>` with a listed UUID and change the database argument to the actual private file. These inspect/verify stored evidence; they do not refresh ESPN or establish current live eligibility. Keep output private. Verification failure needs diagnosis, not editing an immutable row. [DATA](DATA.md#immutable-storage) owns read integrity.

The manual-scenario CLI uses the same mandatory marginal-lineup policy for new runs. It consumes strict scenario JSON and explicit snapshot/output/model/sampling settings; use the current [CLI contract](TECHNICAL_REFERENCE.md#weekly-integration-and-execution-boundaries), not an invented draft-export/import workflow. The offline `python -m fantasy_football.m0_verification --json` checks historical evidence roles, not live compatibility or release readiness.

Actually running `live_scoring_diagnostic --json`, `espn_adapter` or snapshot publication retrieval performs **live network access**. The **adapter and snapshot-publication CLIs** require an explicit `--first-simulation-week` and explicit `--manual-config` when needed; they are not the browser's automatic refresh flow. The diagnostic inspects evidence and does not accept that week argument. A manual week still must pass source/boundary validation. Live credentials/private stores are not needed for developer synthetic checks and are not required for credential-free documentation verification. Follow [retrieval boundaries](USER_GUIDE.md#when-espn-cannot-establish-a-rule) before any authorized live operation.

For a bounded settlement capture, use `python -m fantasy_football.live_evidence_capture --week <scoring-week> --env-file <private-env-file>` with the repository package available. Results go to ignored `outputs/live-evidence`. Keep the captures on a trusted private machine. On Windows, `scripts/schedule-live-evidence.ps1` takes the week and one to six future observation times with explicit UTC offsets. It registers a finite set of one-time tasks and uses the existing local credentials file. The machine must be running or wakeable, online, and signed in to the configured Windows account. Verify the schedule in Task Scheduler and check for a new complete capture file after each window.

Run `scripts/schedule-live-evidence.ps1 -Week 14 -Check` to inspect the installed task and match each trigger to a complete capture. It reads the task's last exit code and checks the compressed files, required source roles and payload digests. A window with no valid capture after five minutes is marked missing or failed. A late manual capture may still be useful for its actual observation time. This setup cannot capture while the computer is shut down or signed out. Sleep wake-up depends on the machine's wake-timer and power settings, and missed triggers are not replayed automatically.

### Supervised forecast maintenance with saved evidence

The supervised application service is available to maintainers through
`SupervisedForecastMaintenance`. Use the existing coordinator with separate
snapshot and run stores, select one settlement cycle and a timezone-aware
cutoff, and supply an explicit current authorization and a saved-observation
reader. Use `poll` for a due observation, opt into `publish=True` to commit
verified source evidence, and use `resume(observation_id, execute=True)` only
when the session authorizes an automatic baseline. Check the returned reason
and receipt, intent and run IDs before continuing. If another job is running
or queued, recheck when it finishes. If a run was interrupted, cancelled or
expired after admission, the intent retains its original attempt identity.
The normal shared forecast view can open the compatible retained run when
available and shows unmet precision where applicable.

Normal application startup leaves this service off. It does not register a
scheduled task or retrieve ESPN data.

## Reviewing late-season snapshots and draft recovery

Settings shows the stored horizon, rule gaps and reasons a season analysis
may be unavailable. Review missing evidence with the commissioner. Keep
approved manual settings unchanged when an earlier round ends. A confirmed
rule records approval only. A saved league may still support browsing when a
season forecast is unavailable.

Preview a mock backup before restoring. Compare the first differing pick,
the number of existing selections affected and any configuration warning.
Matching selections do not imply matching notes or shortlists. Download the
current session before replacing it. Cancel leaves it intact.

### Final weeks and release rehearsal

The saved bracket can include earlier rounds outside the simulation window.
A current weekly lineup can remain available while earlier playoff advancement
is unresolved. A final NFL schedule does not certify fantasy results. If ESPN
reports a period past the last configured week, retain the last saved snapshot
and investigate the new league calendar before another refresh.

Mini-PC activation remains on hold. After independent lifecycle acceptance
and separate operator approval, record the approved integrated and rollback
commits, build hashes, interpreter paths, restricted paths and paired store
identities. Verify the candidate in a separate clean directory, including
imports, frontend build and tests. Preserve the old installation and settings.
Keep automatic refresh and baseline disabled, credentials absent and tasks unchanged.

1. Use the documented authenticated stop with the actual runtime directory
   during the approved outage. Verify no writers, leases or unfinished runs.
   With the prior absolute interpreter run the recovery backup and verify
   commands above on both stores in a new restricted directory. Independently
   pin the manifest and stage-restore to a fresh rehearsal directory.
2. With the candidate absolute interpreter verify the bundle, staged integrity,
   snapshot IDs, document and source digests, run linkage, archive, crosswalk
   and rule confirmations against the recorded inventory. Never open the
   original pair for candidate testing. With separate startup approval use
   scripts/start-local.ps1 with -NoBrowser, -PythonExecutable, -Database,
   -LogDirectory, -RuntimeDirectory and -Port 8000 pointing to isolated
   rehearsal paths. Confirm loopback only, owning process, health, build,
   saved history, full bracket, weekly eligibility and blocked continuation.
   Require zero retrievals and zero queued work.
3. Stop on any mismatch or unexpected write. Use scripts/stop-local.ps1
   with the rehearsal -RuntimeDirectory. Preserve diagnostic evidence.
   If ownership is uncertain leave the process untouched and escalate.
   Reverify the prior build and untouched pair before an authorized return.
   If the pair changed, stage both stores together from the verified backup,
   reconcile intervening writes and require operator approval before switching.
   Repeat read-only checks. Neither rehearsal nor rollback authorizes cutover.

## Offline mock draft

For a rules-aware rehearsal, open **Import explicit configuration JSON** and
use **Load synthetic rules configuration** to inspect the supported schema.
Replace every synthetic input with separately supplied evidence before using
the configuration for a real draft. The configuration includes complete
ordered original/current pick ownership, explicit keeper absence or
assignments and consumed picks, named eligible roster slots and scoring.
Separate position maxima must be explicitly absent in this supported scope;
reserve slots require an explicit list of eligible player IDs. Source receipts
carry classification, reference, digest, review reference and UTC as-of time.
Operator attestation is recorded without independent browser authentication.
Unknown keeper or traded-pick evidence blocks rule activation.

Open **Rules and source research** to inspect all picks (including consumed
keeper picks), source references and remaining roster requirements. Import
independent sources using the supplied template; select projection, ranking,
ADP or eligibility kind and the corresponding horizon. Use explicit nulls
for unavailable data. Source columns keep their own population and vintage;
only a matching season-total/scoring projection may be used for the explicit
candidate comparison. Choose a team and available candidate and click
**Compare candidate**. Partial starting-roster contribution, complete-roster
replacement comparison, remaining capacity, joint starter fill and eligible
supply are separate values. Completed branches assume the remaining available
pool can be selected by the requesting team; no opponent-pick prediction or
championship implication is provided. A missing compatible projection or
infeasible completed branch stays unavailable.

A configuration revision must preserve original pick IDs/order, confirmed
pick ownership and keeper identity. Use **Apply next configuration revision**
with the next revision number and prior revision reference. Prior local
configuration records are retained within the existing backup limit. Export
and restore the session with its rule, research and note records. Older
version-1 backups remain usable as generic mock sessions.


The Draft research section uses the configured player IDs. Open **Load
preseason research**, prepare a template, then supply the provider/source,
season, scoring identity, UTC as-of timestamp and preseason season-total
rows. Set unavailable points or ranks to `null`; zero points is a supplied
value. Use explicit position codes. The workspace displays the supplied
source and timestamp, with current freshness unverified. Search by player
name or ID, filter by position, sort by points or supplied rank, and compare
up to four selected players. Pin an available player to the existing
shortlist and save a manager note. Neither action records a pick.

Optional replacement ranks are explicit position-specific order statistics
in the configured pool, with a manager-supplied description of roster
assumptions (`replacementBasis`). The comparator sorts complete supplied
position scores descending and uses the stated one-based rank, showing
player points minus that score. If any configured player lacks a research
row, a position's scores are incomplete, or the rank is unavailable, omit
that position's comparison. This is a static supplied-pool comparison.
Drafted status reflects the local ledger. It does not alter the replacement
reference, establish official availability or recommend picks. Notes and
research persist in the local session and transferable backup. Older
version-1 backups remain readable. Invalid inputs leave the existing
session intact.


Open **Mock Draft** to rehearse a supplied pick order. The configuration
takes teams and players with explicit IDs and names, plus the ordered
team ID for each pick. Enter the order directly or append picks from the
supplied teams, then preview it. Load the sample to see the format, or
import an explicit configuration as JSON. Search the available pool,
select a player, and choose **Record pick**. The ledger and team rosters
reflect confirmed picks, and you can undo the latest pick. Pin targets
from the pool, arrange them in your own order, and stage an available
target from your shortlist. Drafted targets stay visible, and undo returns
them to available status. Staging still requires **Record pick**. The browser restores the session by replaying the saved ledger.
Use **Back up or restore a mock session** to download the current
configuration, pick ledger, and shortlist order. Paste a saved backup to preview it before
restoring. Confirming the preview replaces this browser's current mock
session. Clearing browser storage removes the session. This workspace does not
apply league rules, update ESPN or hand off official rosters.

### Next-pick guidance

In a rules-aware mock board, choose a compatible projection source (or
structural comparison only), the objective and current/next-pick candidate
scopes. Nominate initially available player IDs, use explicitly selected
shortlist targets, or screen on a complete supplied ranking. Do not mistake
source order for a predicted draft order. Select **Conditional opponent
scenarios** and prepare a fixed or ranked template. Fill every intervening
pick for fixed scenarios; for ranked scenarios supply each intervening
team's source ranking ID or a complete explicit ordered player-ID list
(kind ordered, playerIds array). Equal source ranks use player ID order.
An empty scenario list requests immediate comparisons only.

Choose **Evaluate next-pick guidance** explicitly. Inspect preliminary
contribution, completion value, scarcity and flexibility separately, then
expand each scenario for the intervening and next-pick selections. Select
the scenario when ordering by a conditional objective. Resolved values
precede bounded observed values; scarcity and flexibility have no scalar
ordering. All results describe the evaluated scope. Incomplete future
value is a lower bound, and its static completion loss an upper bound
when a compatible reference exists. Neither estimates probability of
availability or the cost of passing on an individual player.

Cancel guidance to retain completed local work and explicit incomplete
coverage. Changing the board, projection source, objective, candidate
scope or scenario assumptions invalidates the previous display. Pin or
stage an available candidate as desired; only **Record pick** confirms that
selection. Guidance never changes the confirmed ledger. Official 2027
configuration and preseason evidence remain separately gated.

### Draft-to-season roster handoff

Select the saved post-draft snapshot in the existing league context and
open the draft workspace. Choose **Prepare handoff evidence template** to
read its verified identity and scoring digest. Fill the explicit numeric
official team/player/slot IDs for the draft IDs. Multiple identical draft
slots may map to the same official slot capacity. Do not assume name or
position labels establish identity. Draft scoring must use the verified
scoring identity shown by the service. Provide reviewed temporal evidence
covering the exact draft and snapshot from completion through retrieval
with no intervening transactions; leave the disposition unknown if that
evidence is missing. Optional preseason source ID is assessed separately.

Choose **Reconcile saved roster**. Inspect each team's missing, unexpected,
conflicting and unresolved IDs and eligibility. Download the versioned
receipt privately. The report can establish eligibility for independent
acceptance only; it cannot authenticate operator attestation or publish
rosters. The Home and My Team links recheck the same selected saved
evidence before navigation. A newer snapshot, changed draft or mismatched
saved identity requires a new check. Inputs survive local backup/restore;
opening a backup does not issue a reconciliation request. No weekly
projection is derived from season totals.

### Observed league performance

From League Overview, select **Open observed performance** to read the
active snapshot's reconciled completed regular-season results. In Season
Archive, choose a completed year and open Overview or My Season. Record Book
uses its selected season (latest completed year when all years are selected).
Select the competition, scoring-period length and up to two teams. The period
coverage disclosure lists included/excluded periods, saved scores and exact
source identities. Historical manager names are shown when an existing
verified mapping is available. Schedule luck is a descriptive difference on
the matched periods; it is not a causal advantage or forecast. No simulation
or transaction is submitted by these views.

### League reporting suite

Use the observed performance panel from Home, League Overview, Season Archive
or Record Book. Choose stage, scoring-period length, a reporting window (one
period, first half of the saved periods, or all saved periods), and team focus.
Compare the displayed descriptive actual and schedule-neutral ranks with the
separate saved standings. Open Schedule swap comparison and choose two team
identities; the report retains original scores and changes only the schedule
labels. Incomplete periods block the swap. Choose the optional closest-score
rule to view retrospective Games of the Week. The JSON export preserves the
scope, evidence, comparison and exclusions; CSV exports the displayed period
performance table. Record Book's historical season and manager comparison
uses win rates and verified season membership. No analytical work or source
refresh is submitted by reporting or export.

### Prospective research collection and intended-host session

The research ledger has no automatic capture or readout. After rights, population
and checkpoint review and separate authorization, `python -m fantasy_football.prospective_research_ledger --output outputs/prospective-research --trust-config <private-trust.json> admit-saved` accepts explicit
`--registration`, `--capture`, `--schedule-source`, `--enrollment`,
`--enrollment-source`, `--forecast`, `--authorization`, `--commitment` files. Use the existing
saved capture format; retain the original source bytes. No live retrieval occurs.
`retain-settlement` requires `--forecast-receipt`, `--outcome`, `--outcome-source`
and `--authorization` and stores protected bytes separately. Keep manifests,
raw assets and receipts in private recovery scope.

For the intended mini-PC session, first obtain the actual operator, host/session
identity and access window, approved checkout and Git tree, Python/Node/locked
runtime and build, loopback port, exact snapshot/run databases, runtime/log and
backup/restore paths. Record explicit permissions for stop/start, isolated
backup/restore and passive manager journeys. Use the existing sequence in
[Supervised backup and restore rehearsal](#supervised-backup-and-restore-rehearsal).
Run `setup-local.ps1 -VerifyOnly` for the approved checkout without changing
runtime; `start-local.ps1 -Database <snapshot> -Port <loopback-port>
-Frontend <build> -RuntimeDirectory <runtime> -LogDirectory <logs> -NoBrowser`,
then GET `/api/v1/health`. Record original exact saved snapshot, run/request/build,
precision, expiry and queue counts. Inspect Home, My Team, Matchups, League,
Transactions/Saved Analyses, historical reporting and draft recovery passively.
Do not submit analytical work during the drill. Stop with the matching runtime
directory, verify owned shutdown, backup and verify the stopped database pair,
stage isolated restore, open on a separately approved free port/runtime/log
path, confirm exact readback, restart, and then stop and return to the original
approved checkout and untouched original database pair. Record monotonic
startup/restart durations, sampled memory/CPU and observed resource configuration;
record any unavailable evidence explicitly. Live refresh, publication and real
forecast need their own exact authorization. No host access or paths have been
confirmed by this implementation package.


A separately approved prospective authority must independently verify the
population and source bytes and sign one final pre-cutoff commitment per slot.
Configure its identity, absolute public-key/verifier paths and SHA-256 pins in
the private trust JSON. Never provision a self-issued key as authentic evidence.
No authority, automated collection or intended-host operation is approved here.


### Pinned prospective series and NFL bundle v2

Include registration_sha256 in the independent authority configuration. Supply registration and registration_signature with the signed v2 commitment. Freeze the population protocol separately and require the registered digest to reference it. A signature cannot establish that an authority actually enforced pregame timing or unique enrollment. Keep collection disabled pending review.

Trust configuration must independently establish series_id, selection_policy (single_final_pre_cutoff_commitment) and registered_at_utc before freezing forecasts. The authority signs those fields and must enforce uniqueness externally. Local pins cannot prove historic registration. Bundle v2 requires separate game_manifest expectations from reviewed generator inputs for every path. Exact STATS includes structural zeros. Team-only counters and unsupported receiving and sack fumbles cannot score. Retain expected forecast and digest independently. No legacy v1 migration.

## Private HTTPS website

**Deployment requires the reviewed private-access build and a supervised
server change.** Release 66167bee alone does not implement this feature.
Leave both WAR_ROOM_SERVE variables absent for normal local use. No router
or Windows inbound port opening is needed. Keep the server on loopback.
Use [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve)
only. Never point a proxy at the local operator port 8000.

Charles and Timmy each need a separate, approved, signed-in Tailscale
user device. Both can select any manager, use analyses and read all saved
leagues and results. Manager preference belongs to each browser. There is
no separate FantasyOS account, run ownership or per-manager privacy.
Do not enable sharing unless this entire store and archive are appropriate
for both. Keep the server and its service configuration under administrator
control. Untrusted local users are outside this design.

### Tailnet policy before publication

Keep a working local console or independently verified Charles-only
administration path. Save the current policy and Serve settings privately.
Use a normal member role for Timmy, without admin rights or a Windows
account. Enable MagicDNS and HTTPS certificates. The machine DNS name
can appear in public certificate transparency logs. Do not enable public
ingress. Inspect the intended server locally using PowerShell.

```powershell
$ErrorActionPreference = 'Stop'
$node = tailscale status --json | ConvertFrom-Json
if ($LASTEXITCODE -or $node.BackendState -ne 'Running') { throw 'Check Tailscale' }
$site = $node.Self.DNSName.TrimEnd('.').ToLowerInvariant()
$node.Self.TailscaleIPs
"https://$site/"
tailscale serve status
Get-Service Tailscale
```

Confirm this is FantasyOS-Server. Stop if HTTPS 443 already serves something
else, any public ingress exists or another proxy targets the application.
In the tailnet policy editor combine the following fragment with existing
unrelated entries. Substitute the server's actual Tailscale IPv4 and IPv6
and both actual email logins. These are examples only. Never replace the
whole policy with this fragment. See [grant syntax](https://tailscale.com/docs/reference/syntax/grants)
and [policy tests](https://tailscale.com/docs/reference/syntax/policy-file).

```json
{
  "hosts": {
    "fantasyos-v4": "100.100.123.123",
    "fantasyos-v6": "fd7a:115c:a1e0::1234"
  },
  "grants": [
    {
      "src": ["charles@example.com", "timmy@example.com"],
      "dst": ["fantasyos-v4", "fantasyos-v6"],
      "ip": ["tcp:443"]
    }
  ],
  "tests": [
    {
      "src": "timmy@example.com",
      "accept": ["fantasyos-v4:443", "fantasyos-v6:443"],
      "deny": ["fantasyos-v4:22", "fantasyos-v4:3389", "fantasyos-v4:445",
               "fantasyos-v4:5985", "fantasyos-v4:5986", "fantasyos-v4:8000",
               "fantasyos-v4:18080", "fantasyos-v6:22", "fantasyos-v6:3389",
               "fantasyos-v6:445", "fantasyos-v6:5985", "fantasyos-v6:5986",
               "fantasyos-v6:8000", "fantasyos-v6:18080"]
    }
  ]
}
```

Rules are additive. The deny entries above are assertions only. Before
inviting Timmy, remove or narrow every overlapping permissive ACL, grant,
default allow-all, group membership, subnet route permission and SSH rule
that grants him other access. Limit other users' access to this server too.
Preserve needed administration separately for Charles only. Review effective
access for both address families, including UDP and any alternate interfaces.
Require the policy tests to pass. Keep Windows firewall and sign-in controls
restrictive on LAN and other networks. Tailnet rules cannot protect those paths.

### Supervised start

Use the approved installation, rebuilt frontend and existing protected
server launcher environment. Verify the installed Python environment
contains the locked psutil dependency and the new private_access module.
Keep the old installation, runtime identity and verified paired backup.
Use absolute paths from the existing operator inventory. The commands below
assume $App, $Python, $Database, $Logs and $Runtime refer to the approved
paths. Retain the server launcher's existing history, manager, league and
protected credential settings. Do not put credentials in these commands.
Use the existing authenticated stop before changing modes. Starting over
an already running instance can reuse its old configuration.

```powershell
Set-Location -LiteralPath $App
& $Python -B -c "import psutil, fantasy_football.app.private_access as p; print(psutil.__version__, p.__file__, p.service_pid())"
if ($LASTEXITCODE) { throw 'Verify candidate and service identity' }
$env:WAR_ROOM_SERVE_HOST = $site
$env:WAR_ROOM_SERVE_USERS = 'charles@example.com,timmy@example.com'
$env:WAR_ROOM_AUTO_REFRESH = 'false'
$env:WAR_ROOM_AUTO_BASELINE = 'false'
.\scripts\start-local.ps1 -NoBrowser -Port 8000 -PythonExecutable $Python -Database $Database -LogDirectory $Logs -RuntimeDirectory $Runtime
$owned = @(Get-NetTCPConnection -State Listen -LocalPort 8000,18080)
if ($owned.Count -ne 2 -or @($owned | Where-Object LocalAddress -ne '127.0.0.1').Count -or
    @($owned.OwningProcess | Sort-Object -Unique).Count -ne 1) { throw 'Unexpected listener ownership' }
```

Verify authenticated local health, launcher PID, expected release, database
and absence of automatic work. A direct GET to http://127.0.0.1:18080/
must return 403. Set both private variables in the protected launch
environment for future operator starts only after verification. Do not
store them in the frontend or rely on the application's dotenv parser.
Use a supervised foreground trial on the server.

```powershell
tailscale serve --https=443 http://127.0.0.1:18080
```

Confirm the displayed URL equals the HTTPS bookmark printed above.
Both clients should load that same URL, select different managers, see the
same saved league and retain separate preferences after reload. Verify
approved analysis submission and result retrieval. Check that the private
health and refresh profile URLs return 403, delete and cancel are unavailable,
and manager selection never changes permissions. Verify a third identity
and an off-tailnet device cannot reach the site. Confirm Timmy cannot reach
22, 3389, 445, 5985, 5986, 8000 or 18080. Test revocation and restoration,
then an authenticated restart and identical data. If identity forwarding
fails, stop. Never relax the allowlist or trust a manually injected header.

After a successful trial, Ctrl+C stops foreground Serve. For a persistent
bookmark use the [background mode](https://tailscale.com/docs/reference/tailscale-cli/serve)
only on the approved server. Keep port 18080 reserved exclusively for
FantasyOS. Disable the proxy before stopping the backend or changing builds.

```powershell
tailscale serve --bg --https=443 http://127.0.0.1:18080
if ($LASTEXITCODE) { throw 'Serve failed' }
tailscale serve status
"https://$site/"
```

### Disable private access

For immediate revocation remove the affected tailnet grant and stop the
specific Serve listener. Do not reset unrelated Serve configurations.
For a foreground trial use Ctrl+C. For the background configuration use

```powershell
tailscale serve --bg --https=443 off
if ($LASTEXITCODE) { throw 'Verify Serve removal before stopping the application' }
tailscale serve status
```

Confirm HTTPS access is gone. Remove both private variables from the protected
launcher and current shell, then restart locally with the original arguments.

```powershell
.\scripts\stop-local.ps1 -RuntimeDirectory $Runtime
Remove-Item Env:WAR_ROOM_SERVE_HOST, Env:WAR_ROOM_SERVE_USERS -ErrorAction SilentlyContinue
.\scripts\start-local.ps1 -NoBrowser -Port 8000 -PythonExecutable $Python -Database $Database -LogDirectory $Logs -RuntimeDirectory $Runtime
```

Verify only the original local listener remains, health identity matches,
and the private URL is unreachable. Removing website access does not erase
copies already downloaded to authorized browsers.
