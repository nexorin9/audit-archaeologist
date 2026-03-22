/**
 * Python Bridge - Node.js to Python Inter-Process Communication
 * Enables Node.js CLI to call Python backend for document analysis
 */

import { spawn, ChildProcess } from "child_process";
import { resolve, join } from "path";
import { fileURLToPath } from "url";
import { dirname } from "path";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "..");

/**
 * Result parser for Python CLI output
 */
export class ResultParser {
  /**
   * Parse Python CLI output to extract result and errors
   */
  static parse(stdout: string, stderr: string): { result: string | null; error: string | null } {
    // If stderr has content, it might be warnings or errors
    const hasErrors = stderr && stderr.trim().length > 0;

    if (hasErrors && (!stdout || stdout.trim().length === 0)) {
      return { result: null, error: stderr.trim() };
    }

    return { result: stdout || null, error: hasErrors ? stderr.trim() : null };
  }

  /**
   * Try to parse output as JSON
   */
  static parseJson<T>(output: string): { success: true; data: T } | { success: false; error: string } {
    try {
      const data = JSON.parse(output);
      return { success: true, data };
    } catch (e) {
      return { success: false, error: (e as Error).message };
    }
  }

  /**
   * Extract JSON blocks from output (in case there's extra text)
   */
  static extractJson<T>(output: string): T | null {
    // Try to find JSON object in output
    const jsonMatch = output.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      try {
        return JSON.parse(jsonMatch[0]) as T;
      } catch {
        return null;
      }
    }
    return null;
  }
}

/**
 * Error class for Python bridge failures
 */
export class PythonBridgeError extends Error {
  constructor(
    message: string,
    public code: "PYTHON_NOT_FOUND" | "TIMEOUT" | "EXECUTION_ERROR" | "PARSE_ERROR" | "UNKNOWN",
    public originalError?: Error
  ) {
    super(message);
    this.name = "PythonBridgeError";
  }
}

/**
 * Fallback handler when Python is unavailable
 */
export class FallbackHandler {
  private fallbackMode = false;

  /**
   * Check if system has Python available
   */
  static async checkPythonAvailability(): Promise<boolean> {
    return new Promise((resolve) => {
      const proc = spawn("python", ["--version"], {
        stdio: "pipe",
        shell: true,
      });

      proc.on("close", (code) => {
        resolve(code === 0);
      });

      proc.on("error", () => {
        resolve(false);
      });

      // Timeout after 5 seconds
      setTimeout(() => {
        try {
          proc.kill();
        } catch {
          // ignore
        }
        resolve(false);
      }, 5000);
    });
  }

  /**
   * Get fallback response when Python is unavailable
   */
  getFallbackResult(operation: string): { available: boolean; error: string } {
    this.fallbackMode = true;
    return {
      available: false,
      error: `Python 不可用，无法执行 ${operation}。请确保已安装 Python 3.8+`,
    };
  }

  /**
   * Check if currently in fallback mode
   */
  isFallbackMode(): boolean {
    return this.fallbackMode;
  }
}

/**
 * Process executor for managing Python subprocess
 */
export class ProcessExecutor {
  private pythonPath: string;
  private timeout: number;
  private maxRetries: number;

  constructor(options: { pythonPath?: string; timeout?: number; maxRetries?: number } = {}) {
    this.pythonPath = options.pythonPath || "python";
    this.timeout = options.timeout || 120000; // 2 minutes default
    this.maxRetries = options.maxRetries || 3;
  }

  /**
   * Execute Python script with arguments
   */
  async execute(scriptPath: string, args: string[], options: { verbose?: boolean } = {}): Promise<string> {
    const { verbose = false } = options;
    let lastError: Error | null = null;

    for (let attempt = 1; attempt <= this.maxRetries; attempt++) {
      try {
        return await this.executeOnce(scriptPath, args, verbose);
      } catch (error) {
        lastError = error as Error;
        if (attempt < this.maxRetries) {
          // Wait before retry (exponential backoff)
          await this.sleep(Math.pow(2, attempt) * 100);
        }
      }
    }

    throw lastError || new Error("Python execution failed");
  }

  /**
   * Execute Python script once
   */
  private executeOnce(scriptPath: string, args: string[], verbose: boolean): Promise<string> {
    return new Promise((resolve, reject) => {
      const fullArgs = [scriptPath, ...args];
      const proc = spawn(this.pythonPath, fullArgs, {
        cwd: PROJECT_ROOT,
        stdio: verbose ? "inherit" : ["inherit", "pipe", "pipe"],
        shell: false,
      });

      let stdout = "";
      let stderr = "";
      let timedOut = false;

      // Set timeout
      const timeoutId = setTimeout(() => {
        timedOut = true;
        proc.kill("SIGTERM");
        reject(new PythonBridgeError("Python 执行超时", "TIMEOUT"));
      }, this.timeout);

      if (!verbose) {
        proc.stdout?.on("data", (data) => {
          stdout += data.toString();
        });

        proc.stderr?.on("data", (data) => {
          stderr += data.toString();
        });
      }

      proc.on("close", (code) => {
        clearTimeout(timeoutId);

        if (timedOut) {
          return; // Already rejected
        }

        if (code === 0) {
          resolve(stdout);
        } else {
          reject(new PythonBridgeError(stderr || `Python 进程退出码: ${code}`, "EXECUTION_ERROR"));
        }
      });

      proc.on("error", (error) => {
        clearTimeout(timeoutId);

        if (error.message.includes("ENOENT")) {
          reject(new PythonBridgeError("找不到 Python，请确保已安装 Python", "PYTHON_NOT_FOUND", error));
        } else {
          reject(new PythonBridgeError(error.message, "UNKNOWN", error));
        }
      });
    });
  }

  /**
   * Sleep helper
   */
  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}

/**
 * Main Python Bridge class
 * Provides interface for Node.js to call Python backend
 */
export class PythonBridge {
  private executor: ProcessExecutor;
  private fallbackHandler: FallbackHandler;
  private scriptPath: string;

  constructor(options: {
    pythonPath?: string;
    timeout?: number;
    maxRetries?: number;
    scriptPath?: string;
  } = {}) {
    this.executor = new ProcessExecutor({
      pythonPath: options.pythonPath,
      timeout: options.timeout,
      maxRetries: options.maxRetries,
    });
    this.fallbackHandler = new FallbackHandler();
    this.scriptPath = options.scriptPath || join(PROJECT_ROOT, "src", "bridge.py");
  }

  /**
   * Analyze documents using Python backend
   */
  async analyze(
    documents: string[],
    options: {
      format?: "json" | "markdown" | "html";
      output?: string;
      llmDisabled?: boolean;
      verbose?: boolean;
    } = {}
  ): Promise<string> {
    const { format = "markdown", output, llmDisabled = false, verbose = false } = options;

    // Check Python availability first
    const pythonAvailable = await FallbackHandler.checkPythonAvailability();
    if (!pythonAvailable) {
      const fallback = this.fallbackHandler.getFallbackResult("文档分析");
      throw new PythonBridgeError(fallback.error, "PYTHON_NOT_FOUND");
    }

    const scriptArgs = [
      "analyze",
      "--documents",
      documents.join(","),
      "--format",
      format,
      "--llm-disabled",
      llmDisabled ? "true" : "false",
    ];

    if (output) {
      scriptArgs.push("--output", output);
    }

    const stdout = await this.executor.execute(this.scriptPath, scriptArgs, { verbose });

    const { result, error } = ResultParser.parse(stdout, "");
    if (!result && error) {
      throw new PythonBridgeError(error, "EXECUTION_ERROR");
    }

    return result || "";
  }

  /**
   * Parse Python output and handle errors
   */
  parseResult<T>(stdout: string, stderr: string): { success: true; data: T } | { success: false; error: string } {
    const { result, error } = ResultParser.parse(stdout, stderr);

    if (!result) {
      return { success: false, error: error || "Unknown error" };
    }

    return ResultParser.parseJson<T>(result);
  }

  /**
   * Check if Python bridge is available
   */
  async isAvailable(): Promise<boolean> {
    return FallbackHandler.checkPythonAvailability();
  }
}

// Default export for convenience
export default PythonBridge;
