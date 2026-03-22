/**
 * Log Rotator - Log file rotation to prevent disk space issues
 * 支持按大小和日期轮转日志文件
 */

import { existsSync, renameSync, unlinkSync, readdirSync, statSync } from "fs";
import { join, dirname, basename, extname } from "path";
import { fileURLToPath } from "url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

/**
 * Rotation trigger type
 */
export enum RotationTrigger {
  SIZE = "size",
  DATE = "date",
  BOTH = "both",
}

/**
 * Log rotator configuration
 */
export interface LogRotatorConfig {
  logDir: string;
  logFileName: string;
  maxFileSize: number;       // Max size per file in bytes (default 10MB)
  maxFiles: number;          // Max number of rotated files to keep
  rotationTrigger: RotationTrigger;
  rotateDaily?: boolean;     // Rotate daily at midnight
  compress?: boolean;        // Compress rotated files (future)
}

/**
 * Default configuration
 */
const DEFAULT_CONFIG: LogRotatorConfig = {
  logDir: "./logs",
  logFileName: "app.log",
  maxFileSize: 10 * 1024 * 1024, // 10MB
  maxFiles: 5,
  rotationTrigger: RotationTrigger.SIZE,
  rotateDaily: false,
  compress: false,
};

/**
 * Log Rotator class
 */
export class LogRotator {
  private config: LogRotatorConfig;
  private currentSize: number = 0;
  private lastRotateDate: string = "";

  constructor(config: Partial<LogRotatorConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
    this.ensureLogDir();
    this.initSizeTracking();
    if (this.config.rotateDaily) {
      this.lastRotateDate = this.getDateString();
    }
  }

  /**
   * Get current file path
   */
  private getCurrentFilePath(): string {
    return join(this.config.logDir, this.config.logFileName);
  }

  /**
   * Get rotated file path
   */
  private getRotatedFilePath(index: number): string {
    const ext = extname(this.config.logFileName);
    const name = basename(this.config.logFileName, ext);
    return join(this.config.logDir, `${name}.${index}${ext}`);
  }

  /**
   * Get archive file path with timestamp
   */
  private getArchiveFilePath(): string {
    const ext = extname(this.config.logFileName);
    const name = basename(this.config.logFileName, ext);
    const timestamp = this.getDateString();
    return join(this.config.logDir, `${name}.${timestamp}.log`);
  }

  /**
   * Ensure log directory exists
   */
  private ensureLogDir(): void {
    if (!existsSync(this.config.logDir)) {
      const { mkdirSync } = require("fs");
      mkdirSync(this.config.logDir, { recursive: true });
    }
  }

  /**
   * Initialize size tracking
   */
  private initSizeTracking(): void {
    const filePath = this.getCurrentFilePath();
    if (existsSync(filePath)) {
      try {
        const stat = statSync(filePath);
        this.currentSize = stat.size;
      } catch {
        this.currentSize = 0;
      }
    }
  }

  /**
   * Get current date string
   */
  private getDateString(): string {
    const now = new Date();
    return `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}`;
  }

  /**
   * Check if rotation is needed based on size
   */
  shouldRotateSize(bytesToWrite: number = 0): boolean {
    return this.currentSize + bytesToWrite > this.config.maxFileSize;
  }

  /**
   * Check if rotation is needed based on date
   */
  shouldRotateDate(): boolean {
    if (!this.config.rotateDaily) {
      return false;
    }
    const currentDate = this.getDateString();
    return currentDate !== this.lastRotateDate;
  }

  /**
   * Check if rotation is needed
   */
  shouldRotate(bytesToWrite: number = 0): boolean {
    if (this.config.rotationTrigger === RotationTrigger.SIZE) {
      return this.shouldRotateSize(bytesToWrite);
    } else if (this.config.rotationTrigger === RotationTrigger.DATE) {
      return this.shouldRotateDate();
    } else {
      return this.shouldRotateSize(bytesToWrite) || this.shouldRotateDate();
    }
  }

  /**
   * Rotate log files
   */
  rotate(): void {
    const filePath = this.getCurrentFilePath();

    if (!existsSync(filePath)) {
      this.currentSize = 0;
      return;
    }

    // Check if daily rotation and rename with date
    if (this.config.rotateDaily && this.shouldRotateDate()) {
      const archivePath = this.getArchiveFilePath();
      try {
        renameSync(filePath, archivePath);
        this.currentSize = 0;
        this.lastRotateDate = this.getDateString();
      } catch (err) {
        console.error("Failed to rotate log by date:", err);
      }
      this.cleanOldFiles();
      return;
    }

    // Rotate by size (rename existing to .1, .2, etc.)
    try {
      // Remove oldest file if exists
      const maxIndex = this.config.maxFiles - 1;
      const oldestFile = this.getRotatedFilePath(maxIndex);
      if (existsSync(oldestFile)) {
        unlinkSync(oldestFile);
      }

      // Shift all files
      for (let i = maxIndex - 1; i >= 0; i--) {
        const currentFile = this.getRotatedFilePath(i);
        const nextFile = this.getRotatedFilePath(i + 1);
        if (existsSync(currentFile)) {
          renameSync(currentFile, nextFile);
        }
      }

      // Rename current to .1
      const firstRotated = this.getRotatedFilePath(1);
      renameSync(filePath, firstRotated);

      this.currentSize = 0;
    } catch (err) {
      console.error("Failed to rotate log files:", err);
    }

    this.cleanOldFiles();
  }

  /**
   * Clean old rotated files beyond maxFiles
   */
  private cleanOldFiles(): void {
    try {
      const files = readdirSync(this.config.logDir);
      const baseName = basename(this.config.logFileName, extname(this.config.logFileName));
      const ext = extname(this.config.logFileName);

      for (const file of files) {
        if (file === this.config.logFileName) continue;

        // Match rotated files like app.1.log, app.2.log
        const match = file.match(new RegExp(`^${baseName}\\.(\\d+)${ext}$`));
        if (match) {
          const index = parseInt(match[1], 10);
          if (index >= this.config.maxFiles) {
            unlinkSync(join(this.config.logDir, file));
          }
        }

        // Match date-archived files
        const dateMatch = file.match(new RegExp(`^${baseName}\\.(\\d{8})\\.log$`));
        if (dateMatch) {
          const fileDate = dateMatch[1];
          const cutoff = this.getCutoffDate();
          if (fileDate < cutoff) {
            unlinkSync(join(this.config.logDir, file));
          }
        }
      }
    } catch (err) {
      console.error("Failed to clean old log files:", err);
    }
  }

  /**
   * Get cutoff date string for cleaning old date-archived files
   */
  private getCutoffDate(): string {
    const now = new Date();
    now.setDate(now.getDate() - this.config.maxFiles);
    return `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}`;
  }

  /**
   * Update current size after write
   */
  updateSize(bytesWritten: number): void {
    this.currentSize += bytesWritten;

    // Check if we need to rotate after write
    if (this.shouldRotate(0)) {
      this.rotate();
    }
  }

  /**
   * Get current size
   */
  getCurrentSize(): number {
    return this.currentSize;
  }

  /**
   * Get log directory
   */
  getLogDir(): string {
    return this.config.logDir;
  }

  /**
   * Get all log file paths
   */
  getLogFiles(): string[] {
    const files: string[] = [];
    const currentFile = this.getCurrentFilePath();
    if (existsSync(currentFile)) {
      files.push(currentFile);
    }

    try {
      const dirFiles = readdirSync(this.config.logDir);
      for (const file of dirFiles) {
        if (file !== this.config.logFileName) {
          files.push(join(this.config.logDir, file));
        }
      }
    } catch {
      // Ignore directory read errors
    }

    return files;
  }
}

// Default rotator instance
let defaultRotator: LogRotator | null = null;

/**
 * Get or create default rotator
 */
export function getLogRotator(config?: Partial<LogRotatorConfig>): LogRotator {
  if (!defaultRotator) {
    defaultRotator = new LogRotator(config);
  }
  return defaultRotator;
}

export default LogRotator;
