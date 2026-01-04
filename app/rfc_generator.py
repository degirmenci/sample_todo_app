"""Utilities for generating structured RFC drafts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from textwrap import dedent

CriterionScores = dict[str, int]


@dataclass(frozen=True)
class ProposalTemplate:
    """Declarative description of an RFC proposal option."""

    key: str
    name: str
    summary: str
    highlights: list[str]
    metrics: list[str]
    dependencies: list[str]
    scores: CriterionScores


CRITERIA: dict[str, str] = {
    "Time to Value": "Speed from kickoff to actionable comparison insights.",
    "Risk Mitigation": "Ability to detect and halt regressions before they impact customers.",
    "Signal Depth": "Breadth and granularity of version-to-version analysis.",
    "Maintenance Cost": "Ongoing effort to operate and evolve the capability.",
}


def _proposal_templates(feature_name: str, problem_statement: str) -> list[ProposalTemplate]:
    """Build proposal templates with feature-specific phrasing."""
    return [
        ProposalTemplate(
            key="instrumented-dashboards",
            name="Instrumented Comparison Dashboards",
            summary=(
                "Extend the existing skill telemetry pipeline with a comparison-ready warehouse "
                f"model and dashboards that highlight {feature_name} run deltas in real time."
            ),
            highlights=[
                "Create a dedicated warehouse model that aggregates pass/fail counts, label drift, "
                "and runtime per skill version.",
                "Ship a Superset/Hex dashboard with filters for date ranges, prompts, and agent "
                "variants to visualize regression trends.",
                "Add threshold-based heuristics that flag statistically meaningful deltas and push "
                "notifications into the operator Slack channel.",
            ],
            metrics=[
                "Mean time for operators to spot a regression after a run completes.",
                "Volume of skills with version comparison coverage.",
                "Adoption of dashboard filters across operator sessions.",
            ],
            dependencies=[
                "Data Engineering to publish the warehouse model.",
                "Analytics/Design for dashboard UX polish.",
                "Slack integration credentials for alert routing.",
            ],
            scores={
                "Time to Value": 4,
                "Risk Mitigation": 4,
                "Signal Depth": 5,
                "Maintenance Cost": 3,
            },
        ),
        ProposalTemplate(
            key="evaluated-gating",
            name="Evaluation-Gated Promotions",
            summary=(
                f"Introduce automated evaluation gates that block {feature_name} promotions when "
                "regressions breach agreed guardrails."
            ),
            highlights=[
                "Codify golden dataset checks that run on each candidate version and output a "
                "regression scorecard.",
                (
                    "Wire the scorecard into release tooling so promotions require an explicit "
                    "override when deltas exceed tolerances."
                ),
                "Persist evaluation artifacts (score JSON + annotated diffs) for auditability and "
                "retroactive analysis.",
            ],
            metrics=[
                (
                    "Percentage of releases stopped by automated guardrails vs. "
                    "ad-hoc human detection."
                ),
                "Cycle time to promote a regression-free version.",
                (
                    "Coverage of golden dataset cases across critical user journeys."
                ),
            ],
            dependencies=[
                "Evaluation harness updates to support comparative scoring.",
                "CI/CD workflow changes for gating hooks.",
                "Policy alignment with Release Management on override governance.",
            ],
            scores={
                "Time to Value": 3,
                "Risk Mitigation": 5,
                "Signal Depth": 4,
                "Maintenance Cost": 4,
            },
        ),
        ProposalTemplate(
            key="canary-observability",
            name="Progressive Canary + Observability Guardrails",
            summary=(
                f"Roll out {feature_name} via progressive canaries with production observability "
                "signals feeding automated rollback heuristics."
            ),
            highlights=[
                (
                    "Deploy shadow and canary stages that mirror production traffic to evaluate "
                    "behavior under real load."
                ),
                (
                    "Leverage anomaly detection on latency, error rates, and user feedback to "
                    "trigger auto rollback playbooks."
                ),
                (
                    "Surface canary health in Merak's Ops Command Center to keep operators in the "
                    "loop."
                ),
            ],
            metrics=[
                "Detection rate of regressions during canary versus post-GA.",
                "Rollback frequency and duration.",
                "Variance between shadow vs. production performance baselines.",
            ],
            dependencies=[
                "Infra support for staged rollout environments.",
                "Observability team for anomaly detection tuning.",
                "Runbooks codified in incident automation tooling.",
            ],
            scores={
                "Time to Value": 2,
                "Risk Mitigation": 5,
                "Signal Depth": 5,
                "Maintenance Cost": 3,
            },
        ),
    ]


def _status_quo_option(problem_statement: str) -> ProposalTemplate:
    """Represent the baseline 'do nothing' option in comparisons."""
    return ProposalTemplate(
        key="status-quo",
        name="Status Quo (Manual Monitoring)",
        summary=f"Continue relying on manual ad-hoc checks despite {problem_statement.lower()}",
        highlights=[
            "Operators monitor skill runs through existing logs and bespoke SQL queries.",
            "Regression detection remains dependent on human intuition.",
            "Knowledge sharing happens through scattered docs and Slack threads.",
        ],
        metrics=[
            "False negative rate for regressions.",
            "Operator time spent on manual auditing.",
            "Number of skills lacking version comparison coverage.",
        ],
        dependencies=[
            "None beyond current tooling.",
        ],
        scores={
            "Time to Value": 2,
            "Risk Mitigation": 1,
            "Signal Depth": 1,
            "Maintenance Cost": 2,
        },
    )


def _format_bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _render_alternatives_table(options: list[ProposalTemplate]) -> str:
    header = ["Option", *CRITERIA.keys(), "Overall"]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for option in options:
        scores = option.scores
        overall = round(sum(scores.values()) / len(CRITERIA), 2)
        line = [option.name, *(str(scores[label]) for label in CRITERIA), f"{overall:.2f}"]
        lines.append("| " + " | ".join(line) + " |")
    return "\n".join(lines)


def generate_rfc_document(
    feature_name: str,
    problem_statement: str,
    proposal_count: int,
) -> dict[str, str]:
    """Produce a dictionary of RFC sections ready for serialization."""
    if proposal_count < 1:
        raise ValueError("proposal_count must be at least 1")

    templates = _proposal_templates(feature_name, problem_statement)
    if proposal_count > len(templates):
        raise ValueError(f"Maximum supported proposals is {len(templates)}")

    selected = templates[:proposal_count]
    status_quo = _status_quo_option(problem_statement)
    comparison_options = [*selected, status_quo]

    ranked = sorted(selected, key=lambda opt: sum(opt.scores.values()), reverse=True)
    recommended = ranked[0]

    summary = dedent(
        f"""
        {feature_name} needs a structured way to reveal regressions quickly. We recommend adopting
        **{recommended.name}** to replace ad-hoc monitoring. Ops Leadership and Eng Foundations must
        sign off on the investment and target guardrails.
        """
    ).strip()

    background = dedent(
        f"""
        Operators report that {problem_statement} Recent incidents showed regression deltas going
        unnoticed for multiple release cycles, causing escalations and manual rollbacks. The current
        tooling consists of SQL notebooks and Slack callouts without durable ownership.
        """
    ).strip()

    proposal_sections: list[str] = []
    for option in selected:
        section_parts = [
            f"### {option.name}",
            "",
            option.summary,
            "",
            "**Key components**",
            _format_bullets(option.highlights),
            "",
            "**Guardrail metrics**",
            _format_bullets(option.metrics),
            "",
            "**Dependencies**",
            _format_bullets(option.dependencies),
        ]
        proposal_sections.append("\n".join(section_parts))
    proposal = "\n\n".join(proposal_sections)

    alternatives_lines = [
        "The table below compares shortlisted approaches using a 1–5 scoring rubric (5 is best).",
        "",
        _render_alternatives_table(comparison_options),
        "",
        (
            f"- **{recommended.name}** ranks highest due to strong signal depth without imposing "
            "excessive maintenance overhead."
        ),
        f"- **{status_quo.name}** remains high risk with limited detection capability.",
    ]
    alternatives = "\n".join(alternatives_lines)

    impact = dedent(
        f"""
        Adopting {recommended.name} delivers faster and more trustworthy regression detection. We
        expect to cut operator triage time by 40% and shrink unnoticed regression windows from weeks
        to hours. The investment requires roughly two sprint cycles across Analytics, Evaluation,
        and Dev Productivity teams. Infra costs remain modest because the solution reuses the
        existing warehouse stack.
        """
    ).strip()

    risks = dedent(
        """
        - Data gaps could erode trust in the dashboards → mitigate via automated data freshness
          alerts.
        - Alert fatigue from overly sensitive thresholds → pilot with a limited audience and tune
          heuristics using historical regression data.
        - Cross-team ownership ambiguity → assign a dedicated product owner before build kickoff.
        """
    ).strip()

    today = date.today()
    due_alert = (today + timedelta(days=5)).isoformat()
    due_cohort = (today + timedelta(days=7)).isoformat()
    due_archive = (today + timedelta(days=10)).isoformat()
    open_questions = dedent(
        f"""
        - What regression delta should trigger a must-fix alert?
          (Owner: Eva Liu – Due: {due_alert})
        - Which skills join the initial rollout cohort?
          (Owner: Ops Council – Due: {due_cohort})
        - How do we store evaluation artifacts for long-term auditability?
          (Owner: Data Platform – Due: {due_archive})
        """
    ).strip()

    decision_log = dedent(
        f"""
        - {today.isoformat()} – Draft RFC circulated for stakeholder review
          (Author: Merak SWE Agent).
        - {today.isoformat()} – Decision pending: Approve {recommended.name} scope and staffing
          (Approvers: Ops Lead, Eng Foundations).
        """
    ).strip()

    timeline = dedent(
        f"""
        | Milestone | Target |
        | --- | --- |
        | Align on requirements & owners | {(today + timedelta(days=7)).isoformat()} |
        | Build and backfill warehouse model | {(today + timedelta(days=21)).isoformat()} |
        | Dashboard beta + alert pilot | {(today + timedelta(days=35)).isoformat()} |
        | Guardrail policy finalize & enable GA | {(today + timedelta(days=49)).isoformat()} |
        """
    ).strip()

    resources = dedent(
        """
        - Skill run telemetry warehouse ERD (analytics/docs/skill-telemetry.md)
        - Incident postmortem: Skill regression missed in Q4 (incidents/2025-11-skill-regression.md)
        - Evaluation harness design spec v2 (evaluations/specs/harness-v2.md)
        """
    ).strip()

    return {
        "summary": summary,
        "background": background,
        "proposal": proposal,
        "alternatives": alternatives,
        "impact": impact,
        "risks": risks,
        "open_questions": open_questions,
        "decision_log": decision_log,
        "timeline": timeline,
        "resources": resources,
        "recommended_option": recommended.name,
    }


__all__ = ["generate_rfc_document", "CRITERIA", "ProposalTemplate"]
