// Capture a PNG per route into docs/assets/ for the README.
//
// Prereqs (run from the frontend/ dir so Playwright resolves):
//   npx playwright install chromium
// Run:
//   BASE_URL=http://localhost:3000 node ../scripts/capture-screenshots.mjs
//
// Requires a RUNNING frontend (local dev server or the deployed Vercel URL).
// Seed demo data first so pages aren't empty:
//   python -m app.scripts.seed_demo
//
// This is intentionally not wired into CI — it needs a browser and a live UI.

import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const BASE_URL = process.env.BASE_URL || "http://localhost:3000";
const __dirname = dirname(fileURLToPath(import.meta.url));
const OUT_DIR = resolve(__dirname, "..", "docs", "assets");

// route path -> output filename (see docs/screenshots-checklist.md)
const ROUTES = [
  ["/dashboard", "dashboard.png"],
  ["/providers", "providers.png"],
  ["/datasets", "datasets.png"],
  ["/eval-suites", "eval-suites.png"],
  ["/eval-runs", "eval-runs.png"],
  ["/redteam", "redteam-heatmap.png"],
  ["/leaderboard", "leaderboard.png"],
  ["/compare", "compare.png"],
  ["/ci-gates", "ci-gates.png"],
  ["/synthetic", "synthetic.png"],
  ["/reports", "reports.png"],
  ["/settings", "settings.png"],
];

async function main() {
  mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  for (const [route, file] of ROUTES) {
    const url = `${BASE_URL}${route}`;
    try {
      await page.goto(url, { waitUntil: "networkidle", timeout: 30000 });
      await page.waitForTimeout(800); // let charts/animations settle
      await page.screenshot({ path: resolve(OUT_DIR, file), fullPage: true });
      console.log(`captured ${route} -> docs/assets/${file}`);
    } catch (err) {
      console.error(`failed ${route}: ${err.message}`);
    }
  }

  await browser.close();
  console.log(`\nDone. Images in ${OUT_DIR}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
