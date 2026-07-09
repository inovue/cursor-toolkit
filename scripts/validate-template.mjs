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

function readSkillFrontmatter(skillPath) {
  const raw = fs.readFileSync(skillPath, "utf8");
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!match) {
    return null;
  }
  const frontmatter = {};
  for (const line of match[1].split("\n")) {
    const idx = line.indexOf(":");
    if (idx === -1) {
      continue;
    }
    const key = line.slice(0, idx).trim();
    const value = line.slice(idx + 1).trim();
    frontmatter[key] = value;
  }
  return frontmatter;
}

function validateReferencedPath(manifest, manifestPath, field, pluginName) {
  const relativePath = manifest[field];
  if (!relativePath || typeof relativePath !== "string") {
    return;
  }

  const pluginRoot = path.dirname(path.dirname(manifestPath));
  const absolutePath = path.join(pluginRoot, relativePath);

  if (!fs.existsSync(absolutePath)) {
    errors.push(
      `${pluginName}: manifest field "${field}" points to missing path: ${relativePath}`,
    );
  }
}

function validateSkills(pluginRoot, pluginName) {
  const skillsDir = path.join(pluginRoot, "skills");
  if (!fs.existsSync(skillsDir)) {
    return;
  }

  const entries = fs.readdirSync(skillsDir, { withFileTypes: true });
  for (const entry of entries) {
    if (!entry.isDirectory()) {
      continue;
    }
    const skillFile = path.join(skillsDir, entry.name, "SKILL.md");
    if (!assertPathExists(skillFile, `${pluginName}: missing SKILL.md`)) {
      continue;
    }

    const frontmatter = readSkillFrontmatter(skillFile);
    if (!frontmatter) {
      errors.push(`${pluginName}: ${skillFile} missing YAML frontmatter`);
      continue;
    }
    if (!frontmatter.name) {
      errors.push(`${pluginName}: ${skillFile} frontmatter missing "name"`);
    }
    if (!frontmatter.description) {
      errors.push(`${pluginName}: ${skillFile} frontmatter missing "description"`);
    }
  }
}

// --- Repo-level checks ---

if (!assertPathExists(path.join(root, "AGENTS.md"), "Missing AGENTS.md")) {
  // continue — collect all errors
}

const marketplacePath = path.join(root, ".cursor-plugin", "marketplace.json");
if (!assertPathExists(marketplacePath, "Missing marketplace config")) {
  reportAndExit();
}

const marketplace = readJson(marketplacePath);
if (!marketplace) {
  reportAndExit();
}

if (!Array.isArray(marketplace.plugins)) {
  errors.push("`.cursor-plugin/marketplace.json` must contain a `plugins` array.");
} else {
  const seenNames = new Set();

  for (const plugin of marketplace.plugins) {
    const pluginName = plugin?.name;
    const pluginPath = plugin?.path;

    if (!pluginName || !pluginPath) {
      errors.push("Each marketplace plugin entry needs `name` and `path`.");
      continue;
    }

    if (seenNames.has(pluginName)) {
      errors.push(`Duplicate marketplace plugin name: ${pluginName}`);
    }
    seenNames.add(pluginName);

    const absolutePluginPath = path.join(root, pluginPath);
    const pluginJsonPath = path.join(
      absolutePluginPath,
      ".cursor-plugin",
      "plugin.json",
    );
    const pluginReadmePath = path.join(absolutePluginPath, "README.md");

    if (!assertPathExists(absolutePluginPath, `Plugin path missing for ${pluginName}`)) {
      continue;
    }
    if (!assertPathExists(pluginJsonPath, `plugin.json missing for ${pluginName}`)) {
      continue;
    }
    if (!assertPathExists(pluginReadmePath, `README.md missing for ${pluginName}`)) {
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

    for (const field of ["skills", "hooks", "agents", "commands"]) {
      if (manifest[field]) {
        validateReferencedPath(manifest, pluginJsonPath, field, pluginName);
      }
    }

    if (manifest.skills) {
      validateSkills(absolutePluginPath, pluginName);
    }
  }
}

reportAndExit();

function reportAndExit() {
  if (errors.length > 0) {
    console.error("Template validation failed:\n");
    for (const error of errors) {
      console.error(`- ${error}`);
    }
    process.exit(1);
  }

  console.log("Template validation passed.");
  process.exit(0);
}
