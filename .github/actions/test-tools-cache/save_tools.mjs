import * as cache from "@actions/cache";
import * as core from "@actions/core";
import { actionInputs } from "./action_inputs.mjs";
import { RESTORED_KEYS_STATE, cacheKey, installsToSave, listInstalls } from "./tool_cache_entries.mjs";

const restoredKeys = JSON.parse(core.getState(RESTORED_KEYS_STATE) || "[]");
for (const install of installsToSave(listInstalls(actionInputs()), restoredKeys)) {
  const tool = `${install.tool} ${install.version}`;
  try {
    await cache.saveCache([install.directory], cacheKey(install));
    core.info(`${tool}: saved to the cache`);
  } catch (error) {
    if (error instanceof cache.ReserveCacheError) {
      core.info(`${tool}: another job saved it to the cache first`);
    } else {
      core.warning(`${tool}: could not save it to the cache: ${error.message}`);
    }
  }
}
