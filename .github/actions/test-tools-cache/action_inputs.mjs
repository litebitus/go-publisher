import * as core from "@actions/core";

export function actionInputs() {
  return {
    installer: core.getInput("installer", { required: true }),
    toolsFile: core.getInput("tools-file", { required: true }),
    toolsDir: core.getInput("tools-dir", { required: true }),
  };
}
