---
name: qodercli-insights
description: Generate an HTML insights report from your QoderCLI session history. Analyzes workflows, identifies wins and friction points, and suggests improvements. Triggers on "insights", "session report", "workflow analysis", "analyze my sessions", "generate report".
---

# QoderCLI Insights

Generate a comprehensive HTML report analyzing your QoderCLI usage patterns, successes, and areas for improvement.

## Workflow

1. **Detect project path**: Use `pwd` to get current working directory
2. **Extract stats**: Run `python3 scripts/extract.py <project_path>` to parse all session JSONL files from `~/.qoder/projects/` and produce `stats.json`
3. **Show summary**: Display key stats to user (session count, message count, date range)
4. **AI analysis**: Read `ai_prompt.md` and `stats.json`, send to AI for structured analysis, save response as `ai_analysis.json`
5. **Assemble report**: Run `python3 scripts/assemble.py` to merge stats + AI analysis into `insights-report.html`
6. **Open report**: Open the HTML file in the default browser

## Scripts

- `scripts/extract.py <project_path>` — Parses JSONL session files, computes statistics, outputs `stats.json`
- `scripts/assemble.py` — Reads `stats.json` + `ai_analysis.json` + `template.html`, outputs `insights-report.html`

## Output

- `stats.json` — Raw statistics (intermediate)
- `ai_analysis.json` — AI-generated analysis (intermediate)
- `insights-report.html` — Final self-contained HTML report (drafter blueprint style)
