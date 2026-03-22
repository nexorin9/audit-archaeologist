/**
 * Logger - Chalk-colored logging with multiple levels
 * 支持 debug/info/warn/error 四个级别，颜色输出
 */

import chalk from "chalk";
import { existsSync, mkdirSync, appendFileSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

// Current file directory
const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

/**
 * Log levels
 */
export enum LogLevel {
  DEBUG = 0,
  INFO = 1,
  WARN = 2,
  ERROR = 3,
}

/**
 * Log entry structure
 */
export interface LogEntry {
  timestamp: string;
  level: LogLevel;
  levelName: string;
  message: string;
  context?: Record<string, unknown>;
  error?: Error;
}

/**
 * Logger configuration
 */
export interface LoggerConfig {
  level: LogLevel;
  consoleColors: boolean;
  logDir?: string;
  logFile?: string;
  enableTimestamp?: boolean;
}

/**
 * Default logger configuration
 */
const DEFAULT_CONFIG: LoggerConfig = {
  level: LogLevel.INFO,
  consoleColors: true,
  enableTimestamp: true,
};

/**
 * Level names for display
 */
const LEVEL_NAMES: Record<LogLevel, string> = {
  [LogLevel.DEBUG]: "DEBUG",
  [LogLevel.INFO]: "INFO",
  [LogLevel.WARN]: "WARN",
  [LogLevel.ERROR]: "ERROR",
};

/**
 * Chalk colors for each level
 */
const LEVEL_COLORS: Record<LogLevel, (msg: string) => string> = {
  [LogLevel.DEBUG]: chalk.gray,
  [LogLevel.INFO]: chalk.blue,
  [LogLevel.WARN]: chalk.yellow,
  [LogLevel.ERROR]: chalk.red,
};

/**
 * ANSI color codes for file output (stripped)
 */
const STRIP_ANSI_REGEX = /\x1B\[[0-9;]*m/g;

/**
 * Logger class
 */
export class Logger {
  private config: LoggerConfig;
  private logFilePath: string | null = null;

  constructor(config: Partial<LoggerConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
    this.ensureLogDir();
  }

  /**
   * Ensure log directory exists
   */
  private ensureLogDir(): void {
    if (this.config.logDir && this.config.logFile) {
      const logDir = this.config.logDir;
      if (!existsSync(logDir)) {
        mkdirSync(logDir, { recursive: true });
      }
      this.logFilePath = join(logDir, this.config.logFile);
    }
  }

  /**
   * Set log level
   */
  setLevel(level: LogLevel): void {
    this.config.level = level;
  }

  /**
   * Get current log level
   */
  getLevel(): LogLevel {
    return this.config.level;
  }

  /**
   * Parse level string to LogLevel
   */
  static parseLevel(levelStr: string): LogLevel {
    const upper = levelStr.toUpperCase();
    switch (upper) {
      case "DEBUG":
        return LogLevel.DEBUG;
      case "INFO":
        return LogLevel.INFO;
      case "WARN":
      case "WARNING":
        return LogLevel.WARN;
      case "ERROR":
        return LogLevel.ERROR;
      default:
        return LogLevel.INFO;
    }
  }

  /**
   * Format timestamp
   */
  private formatTimestamp(): string {
    const now = new Date();
    return now.toISOString();
  }

  /**
   * Format log entry for console
   */
  private formatForConsole(entry: LogEntry): string {
    const parts: string[] = [];

    if (this.config.enableTimestamp) {
      parts.push(chalk.gray(`[${entry.timestamp}]`));
    }

    const colorFn = LEVEL_COLORS[entry.level];
    parts.push(colorFn(`[${entry.levelName}]`));

    if (entry.context && Object.keys(entry.context).length > 0) {
      parts.push(chalk.cyan(JSON.stringify(entry.context)));
    }

    parts.push(entry.message);

    return parts.join(" ");
  }

  /**
   * Format log entry for file (strip ANSI codes)
   */
  private formatForFile(entry: LogEntry): string {
    const parts: string[] = [];

    parts.push(`[${entry.timestamp}]`);
    parts.push(`[${entry.levelName}]`);

    if (entry.context && Object.keys(entry.context).length > 0) {
      parts.push(JSON.stringify(entry.context));
    }

    let line = parts.join(" ") + " " + entry.message;

    if (entry.error) {
      line += `\n  Stack: ${entry.error.stack}`;
    }

    return line.replace(STRIP_ANSI_REGEX, "");
  }

  /**
   * Write log entry to file
   */
  private writeToFile(entry: LogEntry): void {
    if (this.logFilePath) {
      try {
        appendFileSync(this.logFilePath, this.formatForFile(entry) + "\n", "utf-8");
      } catch (err) {
        console.error("Failed to write to log file:", err);
      }
    }
  }

  /**
   * Create log entry and output
   */
  private log(level: LogLevel, message: string, context?: Record<string, unknown>, error?: Error): void {
    if (level < this.config.level) {
      return;
    }

    const entry: LogEntry = {
      timestamp: this.formatTimestamp(),
      level,
      levelName: LEVEL_NAMES[level],
      message,
      context,
      error,
    };

    // Console output
    console.log(this.formatForConsole(entry));

    // File output
    this.writeToFile(entry);
  }

  /**
   * Debug level log
   */
  debug(message: string, context?: Record<string, unknown>): void {
    this.log(LogLevel.DEBUG, message, context);
  }

  /**
   * Info level log
   */
  info(message: string, context?: Record<string, unknown>): void {
    this.log(LogLevel.INFO, message, context);
  }

  /**
   * Warn level log
   */
  warn(message: string, context?: Record<string, unknown>): void {
    this.log(LogLevel.WARN, message, context);
  }

  /**
   * Error level log
   */
  error(message: string, error?: Error | unknown, context?: Record<string, unknown>): void {
    const err = error instanceof Error ? error : error ? new Error(String(error)) : undefined;
    this.log(LogLevel.ERROR, message, context, err);
  }

  /**
   * Create a child logger with additional context
   */
  child(context: Record<string, unknown>): ChildLogger {
    return new ChildLogger(this, context);
  }
}

/**
 * Child logger with inherited context
 */
export class ChildLogger {
  private parent: Logger;
  private context: Record<string, unknown>;

  constructor(parent: Logger, context: Record<string, unknown>) {
    this.parent = parent;
    this.context = context;
  }

  debug(message: string, additionalContext?: Record<string, unknown>): void {
    this.parent.debug(message, { ...this.context, ...additionalContext });
  }

  info(message: string, additionalContext?: Record<string, unknown>): void {
    this.parent.info(message, { ...this.context, ...additionalContext });
  }

  warn(message: string, additionalContext?: Record<string, unknown>): void {
    this.parent.warn(message, { ...this.context, ...additionalContext });
  }

  error(message: string, error?: Error | unknown, additionalContext?: Record<string, unknown>): void {
    this.parent.error(message, error, { ...this.context, ...additionalContext });
  }
}

// Default logger instance
let defaultLogger: Logger | null = null;

/**
 * Get or create default logger
 */
export function getLogger(config?: Partial<LoggerConfig>): Logger {
  if (!defaultLogger) {
    defaultLogger = new Logger(config);
  }
  return defaultLogger;
}

/**
 * Set default logger
 */
export function setLogger(logger: Logger): void {
  defaultLogger = logger;
}

/**
 * Convenience functions using default logger
 */
export const log = {
  debug: (msg: string, ctx?: Record<string, unknown>) => getLogger().debug(msg, ctx),
  info: (msg: string, ctx?: Record<string, unknown>) => getLogger().info(msg, ctx),
  warn: (msg: string, ctx?: Record<string, unknown>) => getLogger().warn(msg, ctx),
  error: (msg: string, err?: Error | unknown, ctx?: Record<string, unknown>) => getLogger().error(msg, err, ctx),
};

export default Logger;
