# Screenshots & GIF checklist

Capture these for the README / portfolio. Seed demo data first
(`python -m app.scripts.seed_demo`) so every screen has realistic content.
Target 1600×1000 (or 2× retina). Store under `docs/assets/` and reference them
from the README.

| # | File | Screen | What to show |
|---|------|--------|--------------|
| 1 | `dashboard.png` | `/dashboard` | Headline metric cards + trend charts + recent activity. |
| 2 | `providers.png` | `/providers` | Provider list + "Add provider" form (masked key hint). |
| 3 | `dataset-upload.png` | `/datasets` | Upload dialog mid-validation with preview rows. |
| 4 | `eval-run-progress.gif` | `/eval-runs/[id]` | Run progressing to completed (or the scorecard). |
| 5 | `trace-viewer.png` | `/eval-runs/[id]` | Expanded result trace with judge reasoning. |
| 6 | `failure-explorer.png` | `/eval-runs/[id]/failures` | Filtered failures + severity badges. |
| 7 | `redteam-heatmap.png` | `/redteam/[id]` | Category × severity risk heatmap + risk score. |
| 8 | `leaderboard.png` | `/leaderboard` | Composite-ranked table + score-formula panel. |
| 9 | `compare.png` | `/compare` | Two runs side-by-side with the delta table. |
| 10 | `ci-gates.png` | `/ci-gates` | Gate Check tab: pass/fail + violations + CLI command. |
| 11 | `synthetic.png` | `/synthetic` | Generator form + preview/edit table. |
| 12 | `reports.png` | `/reports` | Report cards + Generate dialog with preview. |
| 13 | `shared-report.png` | `/reports/shared/[token]` | Public report with downloads + footer. |
| 14 | `cli-gate-check.png` | terminal | `evalforge gate check … --json` exiting non-zero. |
| 15 | `github-actions.png` | GitHub | The eval-gate workflow run + PR scorecard artifact. |

**Hero GIF idea (`hero.gif`):** dashboard → run a gate check → generate a report
→ open the shared report, ~10–15s.

Tips:
- Use the seeded "Demo GPT-4o" / "Demo Claude" data for believable numbers.
- Hide any real keys (there are none in demo data, but double-check the
  Providers screen shows only masked hints).
- Prefer light mode for legibility in a README.
