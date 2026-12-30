#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const SKILL_NAME = "paper2db";
const SUPPORTED_PLATFORMS = ["antigravity", "cursor", "claude", "codex", "workbuddy"];

export function resolveInstallTargets({
  platform = "all",
  scope = "workspace",
  targetDir = process.cwd(),
  homeDir = os.homedir(),
}) {
  const rawList = platform === "all" ? SUPPORTED_PLATFORMS : platform.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);
  const map = new Map();

  for (const p of rawList) {
    let dest;
    if (scope === "global") {
      if (p === "codex") dest = path.join(homeDir, ".codex", "skills", SKILL_NAME);
      else if (p === "antigravity") dest = path.join(homeDir, ".gemini", "config", "skills", SKILL_NAME);
      else if (p === "claude") dest = path.join(homeDir, ".claude", "skills", SKILL_NAME);
      else if (p === "cursor") dest = path.join(homeDir, ".cursor", "skills", SKILL_NAME);
      else if (p === "workbuddy") dest = path.join(homeDir, ".workbuddy", "skills", SKILL_NAME);
      else throw new Error(`Unsupported platform: ${p}. Supported: ${SUPPORTED_PLATFORMS.join(", ")}`);
    } else if (scope === "workspace") {
      if (p === "codex" || p === "antigravity") dest = path.join(targetDir, ".agents", "skills", SKILL_NAME);
      else if (p === "claude") dest = path.join(targetDir, ".claude", "skills", SKILL_NAME);
      else if (p === "cursor") dest = path.join(targetDir, ".cursor", "skills", SKILL_NAME);
      else if (p === "workbuddy") dest = path.join(targetDir, ".workbuddy", "skills", SKILL_NAME);
      else throw new Error(`Unsupported platform: ${p}. Supported: ${SUPPORTED_PLATFORMS.join(", ")}`);
    } else {
      throw new Error(`Unsupported scope: ${scope}. Use 'workspace' or 'global'.`);
    }

    if (!map.has(dest)) {
      map.set(dest, []);
    }
    map.get(dest).push(p);
  }

  return Array.from(map.entries()).map(([dest, plats]) => ({ dest, platforms: plats }));
}

function copyDirRecursive(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    if (entry.name === "__pycache__" || entry.name === ".pytest_cache") continue;
    const s = path.join(src, entry.name);
    const d = path.join(dst, entry.name);
    if (entry.isDirectory()) {
      copyDirRecursive(s, d);
    } else {
      fs.copyFileSync(s, d);
      if ((entry.name.endsWith(".sh") || entry.name.endsWith(".py")) && process.platform !== "win32") {
        try {
          fs.chmodSync(d, 0o755);
        } catch {}
      }
    }
  }
}

export function runInstall(argv) {
  let platform = "all";
  let scope = "workspace";
  let targetDir = process.cwd();
  let dryRun = false;

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--platform" && i + 1 < argv.length) platform = argv[++i];
    else if (a === "--scope" && i + 1 < argv.length) scope = argv[++i];
    else if (a === "--target" && i + 1 < argv.length) targetDir = path.resolve(argv[++i]);
    else if (a === "--dry-run") dryRun = true;
    else if (a === "-h" || a === "--help") {
      console.log(
        `Usage: node install.mjs [--platform antigravity|cursor|claude|codex|workbuddy|all] [--scope workspace|global] [--target <dir>] [--dry-run]`
      );
      return [];
    }
  }

  const srcSkill = path.join(__dirname, "skills", SKILL_NAME);
  if (!fs.existsSync(path.join(srcSkill, "SKILL.md"))) {
    throw new Error(`Source skill not found at ${srcSkill}`);
  }

  const targets = resolveInstallTargets({ platform, scope, targetDir });
  for (const t of targets) {
    if (dryRun) {
      console.log(`[dry-run] Would install ${SKILL_NAME} for [${t.platforms.join(", ")}] -> ${t.dest}`);
    } else {
      if (fs.existsSync(t.dest)) {
        fs.rmSync(t.dest, { recursive: true, force: true });
      }
      copyDirRecursive(srcSkill, t.dest);
      console.log(`Installed ${SKILL_NAME} for [${t.platforms.join(", ")}] -> ${t.dest}`);
    }
  }

  return targets;
}

const isEntrypoint =
  process.argv[1] &&
  pathToFileURL(fs.realpathSync(process.argv[1])).href === pathToFileURL(fs.realpathSync(__filename)).href;

if (isEntrypoint) {
  runInstall(process.argv.slice(2));
}
