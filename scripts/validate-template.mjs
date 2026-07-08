#!/usr/bin/env node

import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const errors = [];

function readJson(filePath) {
  try {
    const raw = fs.readFileSync(filePath, "utf8");
    return JSON.parse(raw);
  } catch (error) {
    errors.push(`Invalid JSON: ${filePath} (${error.message})`);
    return null;
  }
}

function assertPathExists(targetPath, message) {
  if (!fs.existsSync(targetPath)) {
    errors.push(`${message}: ${targetPath}`);
    return false;
  }
  return true;
}

const marketplacePath = path.join(root, ".cursor-plugin", "marketplace.json");
if (!assertPathExists(marketplacePath, "Missing marketplace config")) {
  process.exit(1);
}

const marketplace = readJson(marketplacePath);
if (!marketplace) {
  process.exit(1);
}

if (!Array.isArray(marketplace.plugins)) {
  errors.push("`.cursor-plugin/marketplace.json` must contain a `plugins` array.");
} else {
  for (const plugin of marketplace.plugins) {
    const pluginName = plugin?.name;
    const pluginPath = plugin?.path;

    if (!pluginName || !pluginPath) {
      errors.push("Each marketplace plugin entry needs `name` and `path`.");
      continue;
    }

    const absolutePluginPath = path.join(root, pluginPath);
    const pluginJsonPath = path.join(
      absolutePluginPath,
      ".cursor-plugin",
      "plugin.json",
    );

    if (!assertPathExists(absolutePluginPath, `Plugin path missing for ${pluginName}`)) {
      continue;
    }
    if (!assertPathExists(pluginJsonPath, `plugin.json missing for ${pluginName}`)) {
      continue;
    }

    const manifest = readJson(pluginJsonPath);
    if (!manifest) {
      continue;
    }
    if (manifest.name !== pluginName) {
      errors.push(
        `Name mismatch: marketplace="${pluginName}" plugin.json="${manifest.name}"`,
      );
    }
  }
}

if (errors.length > 0) {
  console.error("Template validation failed:\n");
  for (const error of errors) {
    console.error(`- ${error}`);
  }
  process.exit(1);
}

console.log("Template validation passed.");
