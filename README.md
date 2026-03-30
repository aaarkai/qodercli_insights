# QoderCLI Insights

Generate HTML insights reports from your QoderCLI session history. Analyze workflows, identify wins and friction points, and get AI-powered suggestions for improving your AI-assisted development.

## Quick Install

### Option 1: Clone & Symlink (Recommended)

```bash
# Clone the repo
git clone git@github.com:aaarkai/qodercli_insights.git ~/.qoder/skills/qodercli-insights
```

### Option 2: Manual Copy

```bash
# Clone anywhere and copy
git clone git@github.com:aaarkai/qodercli_insights.git
cp -r qodercli_insights ~/.qoder/skills/qodercli-insights
```

### Verify Installation

```bash
ls ~/.qoder/skills/qodercli-insights/
# Should show: SKILL.md, ai_prompt.md, template.html, scripts/
```

## Usage

In QoderCLI, simply say one of:

- `insights`
- `generate insights report`
- `analyze my sessions`
- `workflow analysis`
- `session report`

The skill will automatically:

1. Scan your session history in `~/.qoder/projects/`
2. Extract statistics (messages, tools, errors, patterns)
3. Run AI analysis on the extracted data
4. Generate an HTML report in drafter blueprint style
5. Open the report in your browser

## Manual Usage

If you prefer to run scripts manually:

```bash
# Step 1: Extract stats from current project
python3 ~/.qoder/skills/qodercli-insights/scripts/extract.py .

# Step 2: Review stats
cat ~/.qoder/skills/qodercli-insights/scripts/stats.json

# Step 3: Run AI analysis (in QoderCLI)
# Read ai_prompt.md + stats.json, generate ai_analysis.json

# Step 4: Assemble report
python3 ~/.qoder/skills/qodercli-insights/scripts/assemble.py

# Step 5: Open report
open ~/.qoder/skills/qodercli-insights/scripts/insights-report.html
```

## Requirements

- Python 3.6+ (for extract.py and assemble.py)
- QoderCLI (for AI analysis pass)
- A browser to view the generated HTML report

## What It Analyzes

- **Message Statistics**: Total messages, sessions, active days
- **Tool Usage**: Distribution of Bash, Read, Write, TodoWrite, etc.
- **Response Times**: Median, average, and distribution
- **Working Hours**: Time of day patterns with timezone support
- **Friction Points**: Tool errors, interruptions, user corrections
- **Success Patterns**: File creation, code commits, multi-step completions
- **Session Types**: Quick questions vs multi-task vs iterative refinement
- **Language Usage**: Detected from code blocks in conversations
- **Multi-Clauding**: Parallel session detection

## Report Style

Reports use the **drafter blueprint** aesthetic:

- Flat, engineering blueprint style
- No gradients, shadows, or rounded corners
- Monochrome palette with semantic accent colors
- Self-contained HTML (no external dependencies)
- Interactive timezone selector for time-of-day charts
- Copy-to-clipboard buttons for prompts

## Project Structure

```
qodercli_insights/
├── SKILL.md              # Skill definition for QoderCLI
├── template.html         # Blueprint-style HTML template
├── ai_prompt.md          # AI analysis prompt template
└── scripts/
    ├── extract.py        # JSONL parser and statistics engine
    └── assemble.py       # HTML report generator
```

## Troubleshooting

### "No session directory found"

Ensure you're running the skill from within a project that has QoderCLI session data. Sessions are stored in `~/.qoder/projects/` with encoded directory names.

### "No sessions found"

Check that `~/.qoder/projects/` contains session JSONL files for your current project. The project path is encoded by replacing `/` with `-` and `_` with `-`.

### AI analysis fails

The AI analysis step requires QoderCLI. If running manually, ensure you have an active QoderCLI session and provide the `ai_prompt.md` content along with `stats.json` as context.

## License

MIT
