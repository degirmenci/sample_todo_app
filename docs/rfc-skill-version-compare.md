# Request for Comments

> Use this doc to socialize a directional decision, capture feedback, and record the outcome.

## Summary
- Deliver an in-app Skill Version Compare workflow that highlights regression deltas (pass rate, failure mix, runtime) whenever operators promote or roll back skill versions.
- Decision required: Approve Proposal A (embedded compare with automated metrics pipeline). Sign-off owners: Platform Engineering (S. Patel) and Product Ops (M. Chen) by 2026-01-08.

## Background
- Operators currently export CSVs and stitch Looker dashboards to spot regressions, adding ~45 minutes per release and delaying incident detection by an average of 9 hours in Q4 2025.
- Recent incidents (INC-2025-12-14, INC-2025-12-29) showed 12% negative pass-rate swings that went unnoticed for two days because operators lacked a version-to-version diff.
- Skill runs emit telemetry through the run_events stream, but the data is only aggregated nightly; there is no way to view baselines versus candidates side by side at decision time.
- Product goal for H1 2026 is to cut regression detection latency to under 2 hours for skills with active rollouts (Objective SKL-204).

## Proposal
- **Metrics pipeline**: Extend the existing run_events consumer with a compare_aggregates job that computes per-version pass rate, failure categories, average runtime, and guardrail breaches within five minutes of a completed run.
- **Storage model**: Introduce a `skill_version_metrics` table keyed by `(skill_id, version_id, window)` storing the pre-computed aggregates plus a JSON blob for guardrail summaries; retention matches 90-day policy.
- **Diff API**: Add `/skills/{skill_id}/versions/compare?baseline=<>&candidate=<>` endpoint returning aggregate deltas, significance bands, and latest run identifiers for drill-down.
- **UI experience**: Update the Compare tab to default to the most recent published vs. draft versions, surface sparkline deltas, and call out statistically significant regressions with severity badges.
- **Lifecycle hooks**: When a draft is marked “ready for review,” trigger an automated compare run and attach the metrics snapshot to the review task.
- **Automation snippet**:
  ```python
  def compute_version_delta(baseline_id: UUID, candidate_id: UUID) -> VersionDelta:
      baseline = metrics_store.load(baseline_id)
      candidate = metrics_store.load(candidate_id)
      return VersionDelta(
          pass_rate_delta=candidate.pass_rate - baseline.pass_rate,
          failure_mix_delta=diff_failures(candidate.failures, baseline.failures),
          mean_runtime_delta=candidate.mean_runtime - baseline.mean_runtime,
          guardrail_breaches=candidate.guardrail_count - baseline.guardrail_count,
      )
  ```
- **Rollout policy**: Block promotions when pass rate drops by >5 percentage points or guardrail breaches increase; require override justification to proceed.

## Alternatives Considered
- **Proposal A – Embedded compare (recommended)**: End-to-end platform solution with near-real-time aggregates, UI alerts, and promotion gates.
- **Proposal B – External BI exports**: Stream run_events to the warehouse and rely on a scheduled Looker dashboard with manual interpretation.

| Criterion (weight)           | Proposal A: Embedded Compare | Proposal B: External BI Exports |
|-----------------------------|------------------------------|---------------------------------|
| Time to insight (0.35)      | 5 → 1.75                     | 2 → 0.70                        |
| Implementation effort (0.25)| 3 → 0.75                     | 4 → 1.00                        |
| Maintenance overhead (0.15) | 4 → 0.60                     | 3 → 0.45                        |
| Adoption risk (0.15)        | 4 → 0.60                     | 2 → 0.30                        |
| Extensibility (0.10)        | 5 → 0.50                     | 3 → 0.30                        |
| **Weighted score**          | **4.20**                     | **2.75**                        |

- Proposal A requires more near-term engineering but gives operators 15-minute freshness and native gating, aligning with SKL-204.
- Proposal B is faster to bootstrap but fails the 2-hour detection objective and leaves promotion gating manual, which reviewers rejected after the INC-2025-12-29 retrospective.

## Impact
- Benefits: Cuts regression detection latency from 9 hours to under 45 minutes, reduces manual analysis time by 70%, and standardizes promotion gates across skill teams.
- Trade-offs: Increases load on metrics pipeline by ~18%, requires UI refactor work, and consumes 2 weeks of data engineering capacity.
- Cost estimate: 3.5 engineering weeks (2 backend, 1 frontend, 0.5 data) plus $120/month additional warehouse spend for 90-day retention.

## Risks & Mitigations
- **Metric drift**: Inaccurate aggregates could create false positives. Mitigation: dual-write comparisons against nightly batch for 30 days with alerting on >1% variance.
- **Pipeline load spikes**: Burst traffic may delay compute. Mitigation: add autoscaling to compare_aggregates worker and rate-limit per-skill calculations.
- **Adoption gap**: Teams may ignore the compare view. Mitigation: embed gating into promotion workflow and add weekly digests summarizing regressions.
- **Override abuse**: Operators might override blocks without analysis. Mitigation: require documented justification and notify risk review channel automatically.

## Open Questions
- Should we support three-way comparisons (baseline, candidate, production hotfix)? Owner: M. Chen (Product Ops); answer by 2026-01-10.
- Do we retain raw guardrail breach samples for drill-down? Owner: L. Singh (Data Platform); answer by 2026-01-09.
- What accessibility requirements apply to new delta badges? Owner: A. Rivera (Design); answer by 2026-01-11.

## Decision Log
- 2026-01-03: Draft circulated to Platform Eng and Product Ops (author: K. Lee).
- Pending: Final approval from S. Patel and M. Chen targeted for 2026-01-08; implementation blocked until sign-off recorded in Jira SKL-204.

## Timeline
- 2026-01-07: Finalize metrics schema and backfill plan (Owner: L. Singh).
- 2026-01-14: Ship compare_aggregates worker and API endpoint to staging (Owner: S. Patel).
- 2026-01-21: Complete frontend compare view and accessibility review (Owner: A. Rivera).
- 2026-01-24: Pilot rollout with Ops teams Alpha, Beta, and Delta; collect feedback (Owner: M. Chen).
- 2026-01-31: General availability and enable promotion gating by default (Owner: S. Patel).

## Resources & References
- Run events stream contract v2 (Confluence: Data Platform → Streams → Run Events, updated 2025-12-20).
- Incident postmortems INC-2025-12-14 and INC-2025-12-29 (PagerDuty retrospective archive).
- Objective SKL-204 tracker (Merak Objectives dashboard, Q1 2026).
