import { execFileSync } from "node:child_process";

export const RESTORED_KEYS_STATE = "restored-keys";

export function cacheKey(install) {
  return `test-tool-${install.tool}-${install.version}-${install.platform}`;
}

export function listInstalls({ installer, toolsFile, toolsDir }, run = execFileSync) {
  const output = run(
    "python3",
    [installer, "--tools-file", toolsFile, "--into", toolsDir, "--list-installs"],
    { encoding: "utf8", env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } },
  );
  return JSON.parse(output);
}

export function installsToSave(installs, restoredKeys) {
  const restored = new Set(restoredKeys);
  return installs.filter((install) => install.installed && !restored.has(cacheKey(install)));
}
