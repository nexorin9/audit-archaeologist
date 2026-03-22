import { Command } from "commander";
import chalk from "chalk";
import ora from "ora";
import { readdir, stat } from "fs/promises";
import { join, extname } from "path";
import { spawn } from "child_process";
import { fileURLToPath } from "url";
import { dirname, resolve } from "path";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "../..");

export const analyzeCommand = new Command("analyze")
  .description("分析医院制度文档，识别化石制度和活制度")
  .argument("<path>", "文档路径或包含文档的目录")
  .option("-o, --output <file>", "输出报告文件路径")
  .option(
    "-f, --format <format>",
    "输出格式 (json|markdown|html)",
    "markdown"
  )
  .option(
    "--llm-provider <provider>",
    "LLM 提供商 (openai|anthropic)",
    "openai"
  )
  .option("--llm-model <model>", "LLM 模型", "gpt-4")
  .option("--llm-disabled", "禁用 LLM，使用纯规则引擎", false)
  .option("-v, --verbose", "显示详细处理过程", false)
  .option("-q, --quiet", "静默模式，只输出报告", false)
  .action(async (path, options) => {
    const spinner = ora({
      text: chalk.cyan("正在初始化..."),
      spinner: "dots",
    }).start();

    try {
      // Validate path
      const fullPath = resolve(path);
      const pathStat = await stat(fullPath).catch(() => null);

      if (!pathStat) {
        spinner.fail(chalk.red(`路径不存在: ${fullPath}`));
        process.exit(1);
      }

      // Collect documents
      spinner.text = chalk.cyan("正在扫描文档...");
      const documents = [];

      if (pathStat.isDirectory()) {
        const files = await readdir(fullPath);
        for (const file of files) {
          const filePath = join(fullPath, file);
          const fileStat = await stat(filePath);
          if (fileStat.isFile() && isSupportedFile(file)) {
            documents.push(filePath);
          }
        }
      } else if (pathStat.isFile() && isSupportedFile(path)) {
        documents.push(fullPath);
      }

      if (documents.length === 0) {
        spinner.fail(chalk.red("未找到支持的文档格式（.docx, .pdf, .txt）"));
        process.exit(1);
      }

      if (!options.quiet) {
        console.log(chalk.green(`\n📁 发现 ${documents.length} 个文档\n`));
      }

      // Build Python command
      const pythonScript = join(PROJECT_ROOT, "src", "bridge.py");
      const args = [
        pythonScript,
        "analyze",
        "--documents",
        documents.join(","),
        "--format",
        options.format,
        "--llm-disabled",
        options.llmDisabled ? "true" : "false",
      ];

      if (options.output) {
        args.push("--output", options.output);
      }

      spinner.text = chalk.cyan("正在调用分析引擎...");

      // Call Python bridge
      const result = await callPythonBridge(args, options.verbose);

      spinner.succeed(chalk.green("✅ 分析完成！\n"));

      // Output report
      if (options.output) {
        console.log(chalk.blue(`📄 报告已保存至: ${options.output}`));
      } else {
        console.log(result);
      }
    } catch (error) {
      spinner.fail(chalk.red(`分析失败: ${error.message}`));
      if (options.verbose) {
        console.error(error);
      }
      process.exit(1);
    }
  });

function isSupportedFile(filename) {
  const ext = extname(filename).toLowerCase();
  return [".docx", ".pdf", ".txt", ".doc"].includes(ext);
}

function callPythonBridge(args, verbose) {
  return new Promise((resolve, reject) => {
    const pythonProcess = spawn("python", args, {
      cwd: PROJECT_ROOT,
      stdio: verbose ? "inherit" : ["inherit", "pipe", "pipe"],
    });

    let stdout = "";
    let stderr = "";

    if (!verbose) {
      pythonProcess.stdout?.on("data", (data) => {
        stdout += data.toString();
      });
      pythonProcess.stderr?.on("data", (data) => {
        stderr += data.toString();
      });
    }

    pythonProcess.on("close", (code) => {
      if (code === 0) {
        resolve(stdout);
      } else {
        reject(new Error(stderr || `Python 进程退出码: ${code}`));
      }
    });

    pythonProcess.on("error", (error) => {
      reject(error);
    });
  });
}
