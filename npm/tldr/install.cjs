#!/usr/bin/env node

const { spawnSync } = require("node:child_process");

const repository = "khalidsaidi/skills";
const marketplace = "khalidsaidi-skills";
const plugin = `tldr@${marketplace}`;
const hosts = [
  { cli: "codex", refresh: "upgrade", install: "add" },
  { cli: "claude", refresh: "update", install: "install" },
];

function run(command, stdio = "inherit") {
  return spawnSync(command, { shell: true, stdio }).status === 0;
}

let foundHost = false;
for (const { cli, refresh, install } of hosts) {
  if (!run(`${cli} --version`, "ignore")) continue;
  foundHost = true;

  const installed =
    run(`${cli} plugin marketplace add ${repository}`) &&
    run(`${cli} plugin marketplace ${refresh} ${marketplace}`) &&
    run(`${cli} plugin ${install} ${plugin}`);

  if (!installed) {
    console.error(`Could not install tldr in ${cli}.`);
    process.exitCode = 1;
  } else if (cli === "codex") {
    console.log("In Codex, open /hooks to review and trust the tldr hook.");
  }
}

if (!foundHost) {
  console.error("Install Codex or Claude Code and make its CLI available on PATH.");
  process.exitCode = 1;
}
