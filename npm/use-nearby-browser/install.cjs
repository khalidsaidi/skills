#!/usr/bin/env node

const { spawnSync } = require("node:child_process");

const repository = "khalidsaidi/skills";
const marketplace = "khalidsaidi-skills";
const hosts = [
  { cli: "codex", name: "Codex", refresh: "upgrade", install: "add", plugin: "khalidsaidi-skills" },
  { cli: "claude", name: "Claude Code", refresh: "update", install: "install", plugin: "automation-skills" },
];

function run(command, stdio = "inherit") {
  return spawnSync(command, { shell: true, stdio }).status === 0;
}

let foundHost = false;
for (const { cli, name, refresh, install, plugin } of hosts) {
  if (!run(`${cli} --version`, "ignore")) continue;
  foundHost = true;
  const pluginId = `${plugin}@${marketplace}`;

  const installed =
    run(`${cli} plugin marketplace add ${repository}`) &&
    run(`${cli} plugin marketplace ${refresh} ${marketplace}`) &&
    run(`${cli} plugin ${install} ${pluginId}`) &&
    (cli !== "claude" || run(`claude plugin update ${pluginId} --scope user`));

  if (installed) {
    console.log(`use-nearby-browser is installed in ${name}. Start a new session and ask about an existing browser tab.`);
  } else {
    console.error(`Could not install use-nearby-browser in ${name}.`);
    process.exitCode = 1;
  }
}

if (!foundHost) {
  console.error("Install Codex or Claude Code and make its CLI available on PATH.");
  process.exitCode = 1;
}
