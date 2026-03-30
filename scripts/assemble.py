#!/usr/bin/env python3
"""Assemble the final HTML report from stats.json and ai_analysis.json."""

import json
import os
import sys
from html import escape


def load_json(filepath: str) -> dict:
    """Load a JSON file."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def load_template(filepath: str) -> str:
    """Load the HTML template."""
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


def render_bar_chart(items: list, color: str, max_items: int = 6) -> str:
    """Render a horizontal bar chart."""
    if not items:
        return '<div class="empty">No data</div>'

    items = items[:max_items]
    max_val = max((v for _, v in items), default=1) or 1

    html_parts = []
    for label, value in items:
        pct = (value / max_val) * 100
        html_parts.append(
            f'<div class="bar-row">'
            f'<div class="bar-label">{escape(str(label))}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%;background:{color}"></div></div>'
            f'<div class="bar-value">{value}</div>'
            f'</div>'
        )
    return "\n".join(html_parts)


def render_stats_row(stats: dict) -> str:
    """Render the top stats row."""
    g = stats.get("global", {})
    parts = [
        ('Messages', g.get('total_messages', 0)),
        ('Sessions', g.get('total_sessions', 0)),
        ('Tool Calls', g.get('total_tool_calls', 0)),
        ('Files', 0),  # Will be computed from wins
        ('Days', g.get('active_days', 0)),
        ('Msgs/Day', g.get('messages_per_day', 0)),
    ]
    html_parts = []
    for label, value in parts:
        if isinstance(value, float):
            value = f"{value:.1f}"
        html_parts.append(
            f'<div class="stat">'
            f'<div class="stat-value">{value}</div>'
            f'<div class="stat-label">{label}</div>'
            f'</div>'
        )
    return "\n".join(html_parts)


def render_glance_sections(ai: dict) -> str:
    """Render the At a Glance section."""
    glance = ai.get("glance", {})
    sections = []

    labels = {
        "whats_working": "What's working",
        "whats_hindering": "What's hindering",
        "quick_wins": "Quick wins",
        "ambitious_workflows": "Ambitious workflows",
    }
    anchors = {
        "whats_working": "#section-wins",
        "whats_hindering": "#section-friction",
        "quick_wins": "#section-features",
        "ambitious_workflows": "#section-horizon",
    }

    for key, label in labels.items():
        text = glance.get(key, "")
        if text:
            anchor = anchors.get(key, "#")
            sections.append(
                f'<div class="glance-section">'
                f'<strong>{label}:</strong> {escape(text)} '
                f'<a href="{anchor}" class="see-more">{label.split()[0]} more &rarr;</a>'
                f'</div>'
            )

    return "\n".join(sections) if sections else '<div class="glance-section">No data available</div>'


def render_project_areas(stats: dict, ai: dict) -> str:
    """Render project area cards."""
    ai_areas = ai.get("project_areas", [])
    agg = stats.get("aggregated", {})
    top_projects = agg.get("top_projects", [])

    if ai_areas:
        html_parts = []
        for area in ai_areas:
            name = escape(area.get("name", "Unknown"))
            count = area.get("session_count", 0)
            desc = escape(area.get("description", ""))
            html_parts.append(
                f'<div class="project-area">'
                f'<div class="area-header">'
                f'<span class="area-name">{name}</span>'
                f'<span class="area-count">~{count} sessions</span>'
                f'</div>'
                f'<div class="area-desc">{desc}</div>'
                f'</div>'
            )
        return "\n".join(html_parts)

    # Fallback: use top projects from stats
    if top_projects:
        html_parts = []
        for proj in top_projects[:5]:
            name = escape(proj.get("name", "Unknown"))
            count = proj.get("sessions", 0)
            html_parts.append(
                f'<div class="project-area">'
                f'<div class="area-header">'
                f'<span class="area-name">{name}</span>'
                f'<span class="area-count">{count} sessions</span>'
                f'</div>'
                f'</div>'
            )
        return "\n".join(html_parts)

    return '<div class="empty">No project data</div>'


def render_narrative(ai: dict) -> str:
    """Render the narrative section."""
    paragraphs = ai.get("narrative", [])
    if not paragraphs:
        return '<p class="empty">No narrative available</p>'
    html_parts = []
    for p in paragraphs:
        html_parts.append(f'<p>{escape(p)}</p>')
    return "\n".join(html_parts)


def render_big_wins(ai: dict, stats: dict) -> str:
    """Render the big wins section."""
    ai_wins = ai.get("big_wins", [])
    stats_wins = stats.get("aggregated", {}).get("wins_summary", [])

    if ai_wins:
        html_parts = []
        for win in ai_wins:
            title = escape(win.get("title", ""))
            desc = escape(win.get("description", ""))
            html_parts.append(
                f'<div class="big-win">'
                f'<div class="big-win-title">{title}</div>'
                f'<div class="big-win-desc">{desc}</div>'
                f'</div>'
            )
        return "\n".join(html_parts)

    # Fallback from stats
    if stats_wins:
        html_parts = []
        for win in stats_wins[:5]:
            title = escape(win.get("detail", ""))
            session = escape(win.get("session_title", ""))
            html_parts.append(
                f'<div class="big-win">'
                f'<div class="big-win-title">{escape(win.get("type", ""))}</div>'
                f'<div class="big-win-desc">{title} ({session})</div>'
                f'</div>'
            )
        return "\n".join(html_parts)

    return '<div class="empty">No wins detected</div>'


def render_friction_categories(ai: dict) -> str:
    """Render friction categories."""
    categories = ai.get("friction_categories", [])
    if not categories:
        return '<div class="empty">No friction detected</div>'

    html_parts = []
    for cat in categories:
        title = escape(cat.get("title", ""))
        desc = escape(cat.get("description", ""))
        examples = cat.get("examples", [])
        examples_html = ""
        if examples:
            ex_items = "".join(f"<li>{escape(str(e))}</li>" for e in examples)
            examples_html = f'<ul class="friction-examples">{ex_items}</ul>'
        html_parts.append(
            f'<div class="friction-category">'
            f'<div class="friction-title">{title}</div>'
            f'<div class="friction-desc">{desc}</div>'
            f'{examples_html}'
            f'</div>'
        )
    return "\n".join(html_parts)


def render_feature_card(feature: dict) -> str:
    """Render a single feature card."""
    title = escape(feature.get("title", ""))
    oneliner = escape(feature.get("oneliner", ""))
    why = escape(feature.get("why", ""))
    prompt = escape(feature.get("prompt", ""))

    prompt_html = ""
    if prompt:
        prompt_html = (
            f'<div class="copyable-prompt-section">'
            f'<div class="copyable-prompt-row">'
            f'<div class="copyable-prompt">{prompt}</div>'
            f'<button class="copy-btn" onclick="copyText(this)">Copy</button>'
            f'</div></div>'
        )

    return (
        f'<div class="feature-card">'
        f'<div class="feature-title">{title}</div>'
        f'<div class="feature-oneliner">{oneliner}</div>'
        f'<div class="feature-why">{why}</div>'
        f'{prompt_html}'
        f'</div>'
    )


def render_pattern_card(pattern: dict) -> str:
    """Render a single pattern card."""
    title = escape(pattern.get("title", ""))
    summary = escape(pattern.get("summary", ""))
    detail = escape(pattern.get("detail", ""))
    prompt = escape(pattern.get("prompt", ""))

    prompt_html = ""
    if prompt:
        prompt_html = (
            f'<div class="copyable-prompt-section">'
            f'<div class="copyable-prompt-row">'
            f'<div class="copyable-prompt">{prompt}</div>'
            f'<button class="copy-btn" onclick="copyText(this)">Copy</button>'
            f'</div></div>'
        )

    return (
        f'<div class="pattern-card">'
        f'<div class="pattern-title">{title}</div>'
        f'<div class="pattern-summary">{summary}</div>'
        f'<div class="pattern-detail">{detail}</div>'
        f'{prompt_html}'
        f'</div>'
    )


def render_horizon_card(horizon: dict) -> str:
    """Render a single horizon card."""
    title = escape(horizon.get("title", ""))
    possible = escape(horizon.get("possible", ""))
    tip = escape(horizon.get("tip", ""))

    return (
        f'<div class="horizon-card">'
        f'<div class="horizon-title">{title}</div>'
        f'<div class="horizon-possible">{possible}</div>'
        f'<div class="horizon-tip">{tip}</div>'
        f'</div>'
    )


def render_fun_ending(ai: dict) -> str:
    """Render the fun ending section."""
    fun = ai.get("fun_ending", {})
    headline = escape(fun.get("headline", "No funny moment"))
    detail = escape(fun.get("detail", ""))
    return (
        f'<div class="fun-headline">{headline}</div>'
        f'<div class="fun-detail">{detail}</div>'
    )


def render_multi_clauding(stats: dict) -> str:
    """Render multi-clauding stats."""
    mc = stats.get("aggregated", {}).get("multi_clauding", {})
    if not mc or mc.get("overlap_events", 0) == 0:
        return '<div class="empty">No parallel sessions detected</div>'

    return (
        f'<div class="multi-claude-stats">'
        f'<div class="multi-claude-stat">'
        f'<div class="multi-claude-value">{mc.get("overlap_events", 0)}</div>'
        f'<div class="multi-claude-label">Overlap Events</div>'
        f'</div>'
        f'<div class="multi-claude-stat">'
        f'<div class="multi-claude-value">{mc.get("sessions_involved", 0)}</div>'
        f'<div class="multi-claude-label">Sessions Involved</div>'
        f'</div>'
        f'<div class="multi-claude-stat">'
        f'<div class="multi-claude-value">{mc.get("message_percentage", 0)}%</div>'
        f'<div class="multi-claude-label">Of Messages</div>'
        f'</div>'
        f'</div>'
        f'<p style="font-size: 12px; color: var(--c-text-sub); margin-top: 8px;">'
        f'You run multiple QoderCLI sessions simultaneously. '
        f'Multi-clauding is detected when sessions overlap in time.'
        f'</p>'
    )


def render_response_time_chart(stats: dict) -> str:
    """Render response time distribution chart."""
    agg = stats.get("aggregated", {})
    rt = agg.get("response_time_percentiles", {})
    if not rt:
        return '<div class="empty">No response time data</div>'

    # Build buckets from session response times
    buckets = {"2-10s": 0, "10-30s": 0, "30s-1m": 0, "1-2m": 0, "2-5m": 0, "5-15m": 0, ">15m": 0}
    for session in stats.get("sessions", []):
        for t in session.get("response_times", []):
            if t <= 10:
                buckets["2-10s"] += 1
            elif t <= 30:
                buckets["10-30s"] += 1
            elif t <= 60:
                buckets["30s-1m"] += 1
            elif t <= 120:
                buckets["1-2m"] += 1
            elif t <= 300:
                buckets["2-5m"] += 1
            elif t <= 900:
                buckets["5-15m"] += 1
            else:
                buckets[">15m"] += 1

    max_val = max(buckets.values()) or 1
    color = "#6366f1"

    html_parts = []
    for label, count in buckets.items():
        pct = (count / max_val) * 100
        html_parts.append(
            f'<div class="bar-row">'
            f'<div class="bar-label">{label}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%;background:{color}"></div></div>'
            f'<div class="bar-value">{count}</div>'
            f'</div>'
        )

    median = rt.get("median", 0)
    avg = rt.get("avg", 0)
    html_parts.append(
        f'<div style="font-size: 11px; font-family: var(--font-mono); color: var(--c-text-sub); margin-top: 6px;">'
        f'Median: {median}s &bull; Average: {avg}s'
        f'</div>'
    )

    return "\n".join(html_parts)


def render_time_of_day_chart(stats: dict) -> str:
    """Render time of day chart."""
    raw = stats.get("aggregated", {}).get("time_of_day_raw", {})
    if not raw:
        return '<div class="empty">No time data</div>'

    # Aggregate into 4 periods
    periods = {
        "Morning (6-12)": sum(int(raw.get(str(h), 0)) for h in range(6, 12)),
        "Afternoon (12-18)": sum(int(raw.get(str(h), 0)) for h in range(12, 18)),
        "Evening (18-24)": sum(int(raw.get(str(h), 0)) for h in range(18, 24)),
        "Night (0-6)": sum(int(raw.get(str(h), 0)) for h in range(0, 6)),
    }

    max_val = max(periods.values()) or 1
    color = "#7c3aed"

    html_parts = []
    for label, count in periods.items():
        pct = (count / max_val) * 100
        html_parts.append(
            f'<div class="bar-row">'
            f'<div class="bar-label">{label}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%;background:{color}"></div></div>'
            f'<div class="bar-value">{count}</div>'
            f'</div>'
        )

    return "\n".join(html_parts)


def assemble(stats: dict, ai: dict, template: str) -> str:
    """Assemble the final HTML report."""
    agg = stats.get("aggregated", {})
    g = stats.get("global", {})

    # Date range
    dr = g.get("date_range", {})
    date_range_str = f"{dr.get('start', '?')} to {dr.get('end', '?')}"

    # Replacements
    replacements = {
        "{{MESSAGES_COUNT}}": str(g.get("total_messages", 0)),
        "{{SESSION_COUNT}}": str(g.get("total_sessions", 0)),
        "{{DATE_RANGE}}": date_range_str,
        "{{GLANCE_SECTIONS}}": render_glance_sections(ai),
        "{{STATS_ROW}}": render_stats_row(stats),
        "{{PROJECT_AREAS}}": render_project_areas(stats, ai),
        "{{CHART_WANTED}}": render_bar_chart(
            list(agg.get("intent_distribution", {}).items()), "#2563eb"
        ),
        "{{CHART_TOOLS}}": render_bar_chart(
            list(agg.get("tool_distribution", {}).items()), "#0891b2"
        ),
        "{{CHART_LANGUAGES}}": render_bar_chart(
            list(agg.get("language_distribution", {}).items()), "#10b981"
        ),
        "{{CHART_SESSION_TYPES}}": render_bar_chart(
            list(agg.get("session_type_distribution", {}).items()), "#7c3aed"
        ),
        "{{NARRATIVE}}": render_narrative(ai),
        "{{CHART_RESPONSE_TIME}}": render_response_time_chart(stats),
        "{{MULTI_CLAUDING}}": render_multi_clauding(stats),
        "{{CHART_TIME_OF_DAY}}": render_time_of_day_chart(stats),
        "{{CHART_ERRORS}}": render_bar_chart(
            list(agg.get("error_distribution", {}).items()), "#dc2626"
        ),
        "{{BIG_WINS}}": render_big_wins(ai, stats),
        "{{CHART_CAPABILITIES}}": render_bar_chart(
            [(c["label"], c["value"]) for c in ai.get("capabilities_chart", [])], "#16a34a"
        ),
        "{{CHART_OUTCOMES}}": render_bar_chart(
            [(c["label"], c["value"]) for c in ai.get("outcomes_chart", [])], "#7c3aed"
        ),
        "{{FRICTION_CATEGORIES}}": render_friction_categories(ai),
        "{{CHART_FRICTION_TYPES}}": render_bar_chart(
            [(c["label"], c["value"]) for c in ai.get("friction_types_chart", [])], "#dc2626"
        ),
        "{{CHART_SATISFACTION}}": render_bar_chart(
            [(c["label"], c["value"]) for c in ai.get("satisfaction_chart", [])], "#eab308"
        ),
        "{{FEATURES_SECTION}}": "\n".join(
            render_feature_card(f) for f in ai.get("features", [])
        ) or '<div class="empty">No feature suggestions</div>',
        "{{PATTERNS_SECTION}}": "\n".join(
            render_pattern_card(p) for p in ai.get("patterns", [])
        ) or '<div class="empty">No pattern suggestions</div>',
        "{{HORIZON_SECTION}}": "\n".join(
            render_horizon_card(h) for h in ai.get("horizon", [])
        ) or '<div class="empty">No horizon data</div>',
        "{{FUN_ENDING}}": render_fun_ending(ai),
        "{{RAW_HOUR_COUNTS}}": json.dumps(agg.get("time_of_day_raw", {})),
    }

    html = template
    for placeholder, value in replacements.items():
        html = html.replace(placeholder, value)

    return html


def main():
    """Main entry point."""
    script_dir = os.path.dirname(os.path.abspath(__file__))

    stats_path = os.path.join(script_dir, "stats.json")
    ai_path = os.path.join(script_dir, "ai_analysis.json")
    template_path = os.path.join(script_dir, "template.html")
    output_path = os.path.join(script_dir, "insights-report.html")

    # Load inputs
    if not os.path.isfile(stats_path):
        print(f"Error: stats.json not found at {stats_path}", file=sys.stderr)
        sys.exit(1)

    stats = load_json(stats_path)

    ai = {}
    if os.path.isfile(ai_path):
        ai = load_json(ai_path)
    else:
        print("Warning: ai_analysis.json not found, generating stats-only report", file=sys.stderr)

    if not os.path.isfile(template_path):
        # Try parent directory
        template_path = os.path.join(os.path.dirname(script_dir), "template.html")

    template = load_template(template_path)

    # Assemble
    html = assemble(stats, ai, template)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Report written to: {output_path}")


if __name__ == "__main__":
    main()
