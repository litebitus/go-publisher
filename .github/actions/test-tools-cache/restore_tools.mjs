import * as cache from "@actions/cache";
import * as core from "@actions/core";
import { actionInputs } from "./action_inputs.mjs";
import { RESTORED_KEYS_STATE, cacheKey, listInstalls } from "./tool_cache_entries.mjs";

const restoredKeys = [];
for (const install of listInstalls(actionInputs())) {
  const key = cacheKey(install);
  const restoredKey = await cache.restoreCache([install.directory], key);
  if (restoredKey) {
    restoredKeys.push(key);
    core.info(`${install.tool} ${install.version}: restored from the cache`);
  } else {
    core.info(`${install.tool} ${install.version}: not in the cache`);
  }
}
core.saveState(RESTORED_KEYS_STATE, JSON.stringify(restoredKeys));
