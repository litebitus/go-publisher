import assert from "node:assert/strict";
import { test } from "node:test";
import { cacheKey, installsToSave, listInstalls } from "./tool_cache_entries.mjs";

const mockInstall = (tool, installed) => ({
  tool,
  version: "1.2.3",
  platform: "linux-arm64",
  directory: `/mock-tools/${tool}-1.2.3`,
  installed,
});

test("a tool's cache key names the tool, its version and the platform", () => {
  assert.equal(cacheKey(mockInstall("mock-tool", true)), "test-tool-mock-tool-1.2.3-linux-arm64");
});

test("only a tool installed in this job and not restored from the cache is saved", () => {
  const installs = [
    mockInstall("mock-restored", true),
    mockInstall("mock-installed", true),
    mockInstall("mock-missing", false),
  ];

  const saved = installsToSave(installs, ["test-tool-mock-restored-1.2.3-linux-arm64"]);

  assert.deepEqual(saved.map((install) => install.tool), ["mock-installed"]);
});

test("the installs are listed by the installer", () => {
  const calls = [];
  const run = (command, args) => {
    calls.push([command, ...args]);
    return JSON.stringify([mockInstall("mock-tool", false)]);
  };

  const installs = listInstalls(
    { installer: "mock-installer.py", toolsFile: "mock-tools.json", toolsDir: "mock-dir" },
    run,
  );

  assert.deepEqual(calls, [
    [
      "python3",
      "mock-installer.py",
      "--tools-file",
      "mock-tools.json",
      "--into",
      "mock-dir",
      "--list-installs",
    ],
  ]);
  assert.equal(installs[0].tool, "mock-tool");
});
