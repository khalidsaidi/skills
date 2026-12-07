#!/usr/bin/env node

const { spawnSync } = require("node:child_process");

const repository = "khalidsaidi/skills";
const marketplace = "khalidsaidi-skills";
const plugin = `tldr@${marketplace}`;
const hosts = [
  {
    cli: "codex",
    name: "Codex",
    refresh: "upgrade",
    install: "add",
    nextStep: "Open Codex and approve tldr when prompted, then send a message.",
  },
  {
    cli: "claude",
    name: "Claude Code",
    refresh: "update",
    install: "install",
    nextStep: "Start a new Claude Code session and send a message.",
  },
];

function run(command, stdio = "inherit") {
  return spawnSync(command, { shell: true, stdio }).status === 0;
}

let foundHost = false;
for (const { cli, name, refresh, install, nextStep } of hosts) {
  if (!run(`${cli} --version`, "ignore")) continue;
  foundHost = true;

  const installed =
    run(`${cli} plugin marketplace add ${repository}`) &&
    run(`${cli} plugin marketplace ${refresh} ${marketplace}`) &&
    run(`${cli} plugin ${install} ${plugin}`);

  if (!installed) {
    console.error(`Could not install tldr in ${name}.`);
    process.exitCode = 1;
  } else {
    console.log(`tldr is installed in ${name}. ${nextStep}`);
  }
}

if (!foundHost) {
  console.error("Install Codex or Claude Code and make its CLI available on PATH.");
  process.exitCode = 1;
}
