import { Command } from "commander";
import chalk from "chalk";
import { spawn } from "child_process";
import { fileURLToPath } from "url";
import { dirname, resolve } from "path";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "../..");

export const serveCommand = new Command("serve")
  .description("启动 HTTP API 服务器")
  .option("-p, --port <port>", "服务器端口", "3000")
  .option("--host <host>", "服务器主机", "localhost")
  .action(async (options) => {
    console.log(chalk.cyan("🔍 启动 Audit Archaeologist API 服务器..."));
    console.log(chalk.blue(`📡 端口: ${options.port}`));
    console.log(chalk.blue(`🌐 主机: ${options.host}\n`));

    const apiPath = resolve(PROJECT_ROOT, "api", "index.ts");

    const child = spawn(
      "npx",
      [
        "tsx",
        "api/index.ts",
      ],
      {
        cwd: PROJECT_ROOT,
        stdio: "inherit",
        shell: true,
        env: {
          ...process.env,
          PORT: options.port,
          HOST: options.host,
        },
      }
    );

    child.on("error", (error) => {
      console.error(chalk.red(`❌ 启动失败: ${error.message}`));
      process.exit(1);
    });

    child.on("close", (code) => {
      if (code !== 0 && code !== null) {
        console.error(chalk.red(`❌ 服务器意外退出，退出码: ${code}`));
        process.exit(1);
      }
    });

    // Handle shutdown signals
    process.on("SIGINT", () => {
      console.log(chalk.yellow("\n🛑 正在关闭服务器..."));
      child.kill("SIGINT");
    });

    process.on("SIGTERM", () => {
      console.log(chalk.yellow("\n🛑 正在关闭服务器..."));
      child.kill("SIGTERM");
    });
  });