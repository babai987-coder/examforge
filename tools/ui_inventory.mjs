#!/usr/bin/env node
/**
 * Playwright UI Inventory entrypoint (Prompt 21 Part 0).
 * Captures every route/stage, interactive control, layout metrics, contrast checks, and screenshots.
 * Runs via Python Playwright in .venv when Node playwright is not installed locally.
 */
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const pyBin = path.join(rootDir, ".venv", "bin", "python");
const runner = path.join(__dirname, "ui_inventory_runner.py");

const args = process.argv.slice(2);
const res = spawnSync(pyBin, [runner, ...args], {
  cwd: rootDir,
  stdio: "inherit",
});
process.exit(res.status ?? 1);

