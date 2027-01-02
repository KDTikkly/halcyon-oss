#!/usr/bin/env node
// Cross-platform zero-dependency stdio MCP launcher for Alcedra (alcedra-mcp).
import { spawn, spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const script = path.join(here, "alcedra.py");

function canRun(cmd, args) {
  try {
    const res = spawnSync(cmd, [...args, "--version"], {
      stdio: "ignore",
      windowsHide: true,
      timeout: 5000,
    });
    return res.status === 0;
  } catch {
    return false;
  }
}

function findPython() {
  const candidates =
    process.platform === "win32"
      ? [
          ["py", ["-3"]],
          ["python3", []],
          ["python", []],
        ]
      : [
          ["python3", []],
          ["python", []],
        ];
  for (const [cmd, prefix] of candidates) {
    if (canRun(cmd, prefix)) return [cmd, prefix];
  }
  return null;
}

const found = findPython();
if (!found) {
  process.stderr.write(
    "Alcedra MCP launcher error: Python 3.8+ not found. Install Python 3 and retry.\n"
  );
  process.exit(2);
}

const [cmd, prefix] = found;
const child = spawn(cmd, [...prefix, "-u", script, "mcp", ...process.argv.slice(2)], {
  stdio: "inherit",
  windowsHide: true,
});

for (const sig of ["SIGINT", "SIGTERM"]) {
  process.on(sig, () => {
    try {
      child.kill(sig);
    } catch {}
  });
}

child.on("error", (err) => {
  process.stderr.write(`Alcedra MCP launcher failed: ${err.message}\n`);
  process.exit(1);
});

child.on("exit", (code, signal) => {
  if (signal) process.exit(1);
  process.exit(code ?? 0);
});
