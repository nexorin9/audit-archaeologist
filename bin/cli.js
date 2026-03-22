#!/usr/bin/env node

/**
 * Audit Archaeologist CLI
 * 对医院制度文档进行文本考古分析
 */

import { Command } from "commander";
import chalk from "chalk";
import { analyzeCommand } from "./commands/analyze.js";
import { serveCommand } from "./commands/serve.js";
import { readFileSync } from "fs";
import { resolve, dirname } from "path";
import { fileURLToPath } from "url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const pkg = JSON.parse(readFileSync(resolve(__dirname, "../package.json"), "utf-8"));
const version = pkg.version;

const program = new Command();

program
  .name("audit-archaeologist")
  .description(
    "🔍 Audit Archaeologist - 医院制度文档考古分析工具\n识别化石制度，发现虚假迎检痕迹"
  )
  .version(pkg.version)
  .hook("preAction", (thisCommand) => {
    // Global pre-action hook
  });

// Register commands
program.addCommand(analyzeCommand);
program.addCommand(serveCommand);

program.parse(process.argv);
