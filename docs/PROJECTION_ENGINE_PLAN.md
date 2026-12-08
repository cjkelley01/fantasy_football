# Projection Engine Plan

This supporting research roadmap implements the research direction in the [Master Plan](MASTER_PLAN.md#forecasts-simulation-and-research). [WR-019](BACKLOG.md#outcome-calibration-and-scientific-promotion) owns actionable status and authorization. [DATA](DATA.md#research-source-trust) owns temporal/source trust, [METHODOLOGY](METHODOLOGY.md#player-outcome-generation-and-assumptions) owns analytical policy, [TECHNICAL_REFERENCE](TECHNICAL_REFERENCE.md) owns executable identity and [VALIDATION](VALIDATION.md#empirical-validity) owns evidence and promotion. No collection, production model change, new dependency, or paid service is authorized by this roadmap.

## Historical-first feasibility

Use the existing historical projection audit, dataset materialization, trust gates, and calibration tooling. The prior bounded ESPN study found 5,000 structural weekly forecast/actual pairs and zero authenticated-pregame pairs. [Retained evidence](VALIDATION.md#what-the-retained-evidence-supports) distinguishes what was retrieved from what can be claimed at a particular cutoff.

The first separately scoped task asks whether existing historical ESPN data supports one defined weekly benchmark. Agree the target cutoff, population, scoring signature and claims before retrieving anything new. Reuse existing evidence to assess pagination, coverage and missingness across relevant players, seasons, positions and weeks. Verify statistical components, signed and explicit-zero values, raw forecast and actual source/split identity, versions and corrections. Separate provider availability, forecast generation, collection and target times. Retrospective retrieval alone does not authenticate pregame timing. Use adequate historical evidence for eligible claims and label weaker evidence exploratory. Propose narrow prospective collection only for a demonstrated gap, such as earlier forecasts, revisions or multiweek horizons.

## Research gates

| Phase | Question and exit evidence |
|---|---|
| P0 Feasibility | First resolve historical ESPN coverage, component/split mapping, cutoff, population and scoring (F01–F04, F07). For an approved follow-up, investigate nflverse coverage and identity (F05–F06), as-of availability/usage (F08), optional weather, market and rankings data (F09–F10), compute/storage and permitted use (F11–F12), historical extended horizons (F13), repository compatibility (F14), and prospective gap/cost analysis (F15). Report a bounded go/no-go. |
| P1 Historical foundation | Reproducible permitted data, league-agnostic player/game identities, audited cross-provider joins, dated context, source versions, scoring reconciliation and as-of inputs. Select storage after workload evidence. |
| P2 ESPN benchmark | Evaluate comparable eligible player-games and verified cutoffs; disclose coverage, missingness and unsupported claims. |
| P3 Outcome calibration | Compare the existing provisional Normal with residual, distributional and pooled candidates. Evaluate proper scores, coverage, sharpness, tails, decision sensitivity and runtime. Preserve policy-imputed-zero identity and exclude imputation from raw projection pairs. |
| P4–P5 Independent and hybrid models | Begin with simple chronological baselines; add learned residuals, specialization or ensembles only with measured incremental value and reliability. |
| P6–P8 Components, horizons and dependence | Validate position-specific components, weekly/future-week/ROS/preseason horizons and any within-game or cross-week dependence independently. Keep conditional live remainder research under WR-015. |
| P9 Promotion | Require approved versioned artifacts, reproducibility, protected holdout, leakage controls, calibration, decision and operational acceptance, monitoring and rollback. Keep training, forecast generation and promotion separate. |

Use free, permitted data first. Verify each source’s access, retention, training and sharing terms before adoption. Avoid name-only joins and holdout reuse. Report negative results and sampling, model and data limitations. CGL replay and simulated outcomes do not establish observed championship calibration. Keep fair comparisons on common populations and cutoffs while making missing coverage visible. No source must replace ESPN for 2027.
