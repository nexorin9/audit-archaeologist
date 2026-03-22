/**
 * Error Tracker - Capture and record unhandled exceptions
 * 捕获和记录未处理的异常和拒绝的 Promise
 */

import { appendFileSync, existsSync, mkdirSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";
import chalk from "chalk";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

/**
 * Error entry structure
 */
export interface ErrorEntry {
  timestamp: string;
  type: "uncaughtException" | "unhandledRejection" | "warning";
  message: string;
  stack?: string;
  context?: Record<string, unknown>;
}

/**
 * Error tracker configuration
 */
export interface ErrorTrackerConfig {
  logDir: string;
  logFileName: string;
  maxErrors: number;
  includeContext: boolean;
  colors: boolean;
}

/**
 * Default configuration
 */
const DEFAULT_CONFIG: ErrorTrackerConfig = {
  logDir: "./logs",
  logFileName: "errors.log",
  maxErrors: 100,
  includeContext: true,
  colors: true,
};

/**
 * Error Tracker class
 */
export class ErrorTracker {
  private config: ErrorTrackerConfig;
  private errorCount: number = 0;
  private listenersAttached: boolean = false;
  private customContext: Record<string, unknown> = {};
  private onErrorCallbacks: Array<(entry: ErrorEntry) => void> = [];

  constructor(config: Partial<ErrorTrackerConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
    this.ensureLogDir();
  }

  /**
   * Ensure log directory exists
   */
  private ensureLogDir(): void {
    if (!existsSync(this.config.logDir)) {
      mkdirSync(this.config.logDir, { recursive: true });
    }
  }

  /**
   * Get error log file path
   */
  private getErrorLogPath(): string {
    return join(this.config.logDir, this.config.logFileName);
  }

  /**
   * Format error entry for output
   */
  private formatError(entry: ErrorEntry, useColor: boolean = true): string {
    const parts: string[] = [];

    if (useColor && this.config.colors) {
      parts.push(chalk.red(`[${entry.type.toUpperCase()}]`));
      parts.push(chalk.gray(`[${entry.timestamp}]`));
      parts.push(chalk.yellow(entry.message));
      if (entry.stack) {
        parts.push(chalk.gray(entry.stack));
      }
    } else {
      parts.push(`[${entry.type.toUpperCase()}]`);
      parts.push(`[${entry.timestamp}]`);
      parts.push(entry.message);
      if (entry.stack) {
        parts.push(entry.stack);
      }
    }

    if (entry.context && Object.keys(entry.context).length > 0) {
      parts.push(`Context: ${JSON.stringify(entry.context)}`);
    }

    return parts.join("\n");
  }

  /**
   * Write error to file
   */
  private writeError(entry: ErrorEntry): void {
    try {
      const line = JSON.stringify(entry) + "\n";
      appendFileSync(this.getErrorLogPath(), line, "utf-8");
      this.errorCount++;

      // Check if we need to truncate
      if (this.errorCount > this.config.maxErrors * 2) {
        this.truncateErrors();
      }
    } catch (err) {
      console.error("Failed to write error to log file:", err);
    }
  }

  /**
   * Truncate old errors
   */
  private truncateErrors(): void {
    // Simple truncation: just reset count
    // In production, you'd want to actually trim the file
    this.errorCount = Math.floor(this.config.maxErrors / 2);
  }

  /**
   * Create error entry
   */
  private createEntry(
    type: ErrorEntry["type"],
    message: string,
    error?: Error | unknown,
    context?: Record<string, unknown>
  ): ErrorEntry {
    const err = error instanceof Error ? error : error ? new Error(String(error)) : undefined;

    return {
      timestamp: new Date().toISOString(),
      type,
      message,
      stack: err?.stack,
      context: this.config.includeContext
        ? { ...this.customContext, ...context }
        : undefined,
    };
  }

  /**
   * Track an error
   */
  track(
    type: ErrorEntry["type"],
    message: string,
    error?: Error | unknown,
    context?: Record<string, unknown>
  ): ErrorEntry {
    const entry = this.createEntry(type, message, error, context);

    // Console output
    console.error(this.formatError(entry));

    // File output
    this.writeError(entry);

    // Call callbacks
    for (const callback of this.onErrorCallbacks) {
      try {
        callback(entry);
      } catch {
        // Ignore callback errors
      }
    }

    return entry;
  }

  /**
   * Track uncaught exception
   */
  trackUncaughtException(error: Error, context?: Record<string, unknown>): ErrorEntry {
    return this.track("uncaughtException", error.message, error, context);
  }

  /**
   * Track unhandled promise rejection
   */
  trackUnhandledRejection(reason: unknown, context?: Record<string, unknown>): ErrorEntry {
    const message = reason instanceof Error ? reason.message : String(reason);
    const error = reason instanceof Error ? reason : undefined;
    return this.track("unhandledRejection", message, error, context);
  }

  /**
   * Track warning
   */
  trackWarning(message: string, context?: Record<string, unknown>): ErrorEntry {
    return this.track("warning", message, undefined, context);
  }

  /**
   * Add custom context to all future errors
   */
  addContext(context: Record<string, unknown>): void {
    this.customContext = { ...this.customContext, ...context };
  }

  /**
   * Clear custom context
   */
  clearContext(): void {
    this.customContext = {};
  }

  /**
   * Register error callback
   */
  onError(callback: (entry: ErrorEntry) => void): void {
    this.onErrorCallbacks.push(callback);
  }

  /**
   * Remove error callback
   */
  offError(callback: (entry: ErrorEntry) => void): void {
    const index = this.onErrorCallbacks.indexOf(callback);
    if (index > -1) {
      this.onErrorCallbacks.splice(index, 1);
    }
  }

  /**
   * Start listening for unhandled errors
   */
  startListening(): void {
    if (this.listenersAttached) {
      return;
    }

    // Uncaught exceptions
    process.on("uncaughtException", (error: Error) => {
      this.trackUncaughtException(error, {
        pid: process.pid,
        nodeVersion: process.version,
        platform: process.platform,
      });
      // Don't exit - let the error tracker handle it
    });

    // Unhandled promise rejections
    process.on("unhandledRejection", (reason: unknown) => {
      this.trackUnhandledRejection(reason, {
        pid: process.pid,
        nodeVersion: process.version,
        platform: process.platform,
      });
    });

    this.listenersAttached = true;
  }

  /**
   * Stop listening for unhandled errors
   */
  stopListening(): void {
    if (!this.listenersAttached) {
      return;
    }

    process.removeAllListeners("uncaughtException");
    process.removeAllListeners("unhandledRejection");
    this.listenersAttached = false;
  }

  /**
   * Get error count
   */
  getErrorCount(): number {
    return this.errorCount;
  }

  /**
   * Reset error count
   */
  resetErrorCount(): void {
    this.errorCount = 0;
  }
}

// Default tracker instance
let defaultTracker: ErrorTracker | null = null;

/**
 * Get or create default error tracker
 */
export function getErrorTracker(config?: Partial<ErrorTrackerConfig>): ErrorTracker {
  if (!defaultTracker) {
    defaultTracker = new ErrorTracker(config);
    defaultTracker.startListening();
  }
  return defaultTracker;
}

/**
 * Set default error tracker
 */
export function setErrorTracker(tracker: ErrorTracker): void {
  if (defaultTracker) {
    defaultTracker.stopListening();
  }
  defaultTracker = tracker;
  tracker.startListening();
}

export default ErrorTracker;
