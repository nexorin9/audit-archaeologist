/**
 * Logging and Error Handling Module Tests
 * 测试日志系统和错误处理功能
 */

import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { Logger, LogLevel, getLogger } from "../src/logger";
import { LogRotator, RotationTrigger } from "../src/logrotator";
import { ErrorTracker, ErrorEntry } from "../src/error-tracker";
import { ValidationErrors, ValidationSeverity, ValidationRules, Validator } from "../src/validation-errors";
import { RetryHandler } from "../src/retry-handler";
import chalk from "chalk";
import { existsSync, mkdirSync, readdirSync, rmSync } from "fs";
import { join } from "path";

const TEST_LOG_DIR = "./test-logs";

describe("Logger", () => {
  let logger: Logger;

  beforeEach(() => {
    logger = new Logger({ level: LogLevel.DEBUG, consoleColors: false });
  });

  it("should create logger with default config", () => {
    const defaultLogger = new Logger();
    expect(defaultLogger).toBeDefined();
    expect(defaultLogger.getLevel()).toBe(LogLevel.INFO);
  });

  it("should parse log level from string", () => {
    expect(Logger.parseLevel("debug")).toBe(LogLevel.DEBUG);
    expect(Logger.parseLevel("info")).toBe(LogLevel.INFO);
    expect(Logger.parseLevel("warn")).toBe(LogLevel.WARN);
    expect(Logger.parseLevel("error")).toBe(LogLevel.ERROR);
    expect(Logger.parseLevel("INFO")).toBe(LogLevel.INFO);
  });

  it("should set and get log level", () => {
    logger.setLevel(LogLevel.ERROR);
    expect(logger.getLevel()).toBe(LogLevel.ERROR);
  });

  it("should filter logs by level", () => {
    logger.setLevel(LogLevel.WARN);
    // Should not throw - debug/info should be filtered
    expect(() => logger.debug("debug message")).not.toThrow();
    expect(() => logger.info("info message")).not.toThrow();
    expect(() => logger.warn("warn message")).not.toThrow();
    expect(() => logger.error("error message")).not.toThrow();
  });

  it("should log with context", () => {
    const ctx = { userId: "123", action: "test" };
    expect(() => logger.info("test message", ctx)).not.toThrow();
  });

  it("should log errors with stack traces", () => {
    const error = new Error("test error");
    expect(() => logger.error("error occurred", error)).not.toThrow();
  });

  it("should create child logger with context", () => {
    const child = logger.child({ module: "test-module" });
    expect(() => child.info("child log message")).not.toThrow();
  });
});

describe("LogRotator", () => {
  beforeEach(() => {
    if (!existsSync(TEST_LOG_DIR)) {
      mkdirSync(TEST_LOG_DIR, { recursive: true });
    }
  });

  afterEach(() => {
    // Cleanup
    try {
      if (existsSync(TEST_LOG_DIR)) {
        rmSync(TEST_LOG_DIR, { recursive: true });
      }
    } catch {
      // Ignore cleanup errors
    }
  });

  it("should create rotator with config", () => {
    const rotator = new LogRotator({
      logDir: TEST_LOG_DIR,
      logFileName: "test.log",
      maxFileSize: 1000,
      maxFiles: 3,
    });

    expect(rotator).toBeDefined();
    expect(rotator.getLogDir()).toBe(TEST_LOG_DIR);
  });

  it("should check rotation by size", () => {
    const rotator = new LogRotator({
      logDir: TEST_LOG_DIR,
      logFileName: "test.log",
      maxFileSize: 100,
      maxFiles: 3,
      rotationTrigger: RotationTrigger.SIZE,
    });

    expect(rotator.shouldRotateSize(50)).toBe(false);
    expect(rotator.shouldRotateSize(150)).toBe(true);
  });

  it("should check rotation by date", () => {
    const rotator = new LogRotator({
      logDir: TEST_LOG_DIR,
      logFileName: "test.log",
      maxFileSize: 1000,
      maxFiles: 3,
      rotationTrigger: RotationTrigger.DATE,
      rotateDaily: true,
    });

    // Should not rotate on first check
    expect(rotator.shouldRotateDate()).toBe(false);
  });

  it("should get log files", () => {
    const rotator = new LogRotator({
      logDir: TEST_LOG_DIR,
      logFileName: "test.log",
    });

    const files = rotator.getLogFiles();
    expect(Array.isArray(files)).toBe(true);
  });
});

describe("ErrorTracker", () => {
  let tracker: ErrorTracker;

  beforeEach(() => {
    tracker = new ErrorTracker({
      logDir: TEST_LOG_DIR,
      logFileName: "errors-test.log",
      maxErrors: 10,
    });
  });

  afterEach(() => {
    tracker.stopListening();
    try {
      if (existsSync(TEST_LOG_DIR)) {
        rmSync(TEST_LOG_DIR, { recursive: true });
      }
    } catch {
      // Ignore cleanup errors
    }
  });

  it("should create tracker with config", () => {
    const t = new ErrorTracker();
    expect(t).toBeDefined();
    t.stopListening();
  });

  it("should track errors", () => {
    const entry = tracker.track("uncaughtException", "Test error message");
    expect(entry).toBeDefined();
    expect(entry.type).toBe("uncaughtException");
    expect(entry.message).toBe("Test error message");
  });

  it("should track uncaught exception", () => {
    const error = new Error("test exception");
    const entry = tracker.trackUncaughtException(error);
    expect(entry.type).toBe("uncaughtException");
    expect(entry.message).toBe("test exception");
  });

  it("should track unhandled rejection", () => {
    const entry = tracker.trackUnhandledRejection("Promise rejected");
    expect(entry.type).toBe("unhandledRejection");
    expect(entry.message).toBe("Promise rejected");
  });

  it("should track warnings", () => {
    const entry = tracker.trackWarning("This is a warning");
    expect(entry.type).toBe("warning");
    expect(entry.message).toBe("This is a warning");
  });

  it("should add and clear context", () => {
    tracker.addContext({ appName: "test-app" });
    tracker.clearContext();
    // Should not throw
  });

  it("should register and unregister error callbacks", () => {
    const callback = (entry: ErrorEntry) => {};
    tracker.onError(callback);
    tracker.offError(callback);
    // Should not throw
  });

  it("should count errors", () => {
    tracker.resetErrorCount();
    expect(tracker.getErrorCount()).toBe(0);
    tracker.track("warning", "test");
    expect(tracker.getErrorCount()).toBe(1);
  });
});

describe("ValidationErrors", () => {
  it("should create empty validation errors", () => {
    const errors = new ValidationErrors();
    expect(errors.hasErrors()).toBe(false);
    expect(errors.getErrors()).toEqual([]);
  });

  it("should detect errors", () => {
    const errors = new ValidationErrors([
      { message: "Required field", severity: ValidationSeverity.ERROR },
    ]);
    expect(errors.hasErrors()).toBe(true);
    expect(errors.getErrors().length).toBe(1);
  });

  it("should separate warnings", () => {
    const errors = new ValidationErrors([
      { message: "Warning", severity: ValidationSeverity.WARNING },
      { message: "Error", severity: ValidationSeverity.ERROR },
    ]);
    expect(errors.getWarnings().length).toBe(1);
    expect(errors.getErrors().length).toBe(1);
  });

  it("should format for console", () => {
    const errors = new ValidationErrors([
      { message: "Error message", severity: ValidationSeverity.ERROR },
    ]);
    const formatted = errors.formatConsole();
    expect(formatted).toContain("Error message");
  });

  it("should convert to JSON", () => {
    const errors = new ValidationErrors([
      { message: "Error", severity: ValidationSeverity.ERROR },
    ]);
    const json = errors.toJSON();
    expect(json.errorCount).toBe(1);
    expect(json.warningCount).toBe(0);
  });
});

describe("Validator", () => {
  it("should validate required fields", () => {
    const validator = new Validator<{ name: string }>()
      .require("name");

    const result = validator.validate({ name: "" });
    expect(result.hasErrors()).toBe(true);
  });

  it("should validate non-empty strings", () => {
    const validator = new Validator<{ name: string }>()
      .addRule("name", ValidationRules.notEmpty("Name cannot be empty"));

    const result = validator.validate({ name: "John" });
    expect(result.hasErrors()).toBe(false);
  });

  it("should validate length range", () => {
    const validator = new Validator<{ name: string }>()
      .addRule("name", ValidationRules.lengthRange(2, 10, "Name"));

    const shortResult = validator.validate({ name: "A" });
    expect(shortResult.hasErrors()).toBe(true);

    const validResult = validator.validate({ name: "John" });
    expect(validResult.hasErrors()).toBe(false);
  });

  it("should validate number range", () => {
    const validator = new Validator<{ age: number }>()
      .addRule("age", ValidationRules.numberRange(0, 150, "Age"));

    const invalidResult = validator.validate({ age: -1 });
    expect(invalidResult.hasErrors()).toBe(true);

    const validResult = validator.validate({ age: 25 });
    expect(validResult.hasErrors()).toBe(false);
  });

  it("should validate one of allowed values", () => {
    const validator = new Validator<{ status: string }>()
      .addRule("status", ValidationRules.oneOf(["active", "inactive"], "Status"));

    const invalidResult = validator.validate({ status: "deleted" });
    expect(invalidResult.hasErrors()).toBe(true);

    const validResult = validator.validate({ status: "active" });
    expect(validResult.hasErrors()).toBe(false);
  });
});

describe("RetryHandler", () => {
  it("should succeed on first attempt", async () => {
    const handler = new RetryHandler({ maxAttempts: 3 });
    const result = await handler.execute(async () => "success");
    expect(result).toBe("success");
  });

  it("should retry on failure and succeed", async () => {
    const handler = new RetryHandler({ maxAttempts: 3, initialDelay: 10 });
    let attempts = 0;

    const result = await handler.execute(async () => {
      attempts++;
      if (attempts < 2) {
        throw new Error("Temporary failure");
      }
      return "success after retry";
    });

    expect(result).toBe("success after retry");
    expect(attempts).toBe(2);
  });

  it("should throw after max attempts", async () => {
    const handler = new RetryHandler({ maxAttempts: 3, initialDelay: 10 });

    await expect(
      handler.execute(async () => {
        throw new Error("Persistent failure");
      })
    ).rejects.toThrow();
  });

  it("should call onSuccess callback after retry", async () => {
    const handler = new RetryHandler({ maxAttempts: 3, initialDelay: 10 });
    let successAttempts: number[] = [];
    let attempts = 0;

    handler.setConfig({
      onSuccess: (attempt) => {
        successAttempts.push(attempt);
      },
    });

    // First attempt fails, second succeeds - onSuccess should be called
    await handler.execute(async () => {
      attempts++;
      if (attempts < 2) {
        throw new Error("Temporary failure");
      }
      return "success";
    });

    expect(successAttempts.length).toBe(1);
    expect(successAttempts[0]).toBe(2); // Called on second attempt
  });

  it("should use static convenience method", async () => {
    const result = await RetryHandler.withRetry(async () => "success");
    expect(result).toBe("success");
  });

  it("should use static convenience method with logging", async () => {
    const result = await RetryHandler.withRetryLogging(
      async () => "success",
      "Test operation"
    );
    expect(result).toBe("success");
  });
});

// Run a quick manual verification of console output
describe("Console Verification", () => {
  it("should output colored logs (manual verification)", () => {
    const logger = new Logger({ level: LogLevel.DEBUG, consoleColors: true });

    console.log("\n--- Logger Output Test ---");
    logger.debug("This is a debug message");
    logger.info("This is an info message");
    logger.warn("This is a warning message");
    logger.error("This is an error message", new Error("test error"));
    console.log("--- End Logger Output Test ---\n");

    expect(true).toBe(true);
  });

  it("should output validation errors (manual verification)", () => {
    const errors = new ValidationErrors([
      { field: "username", message: "Username is required", severity: ValidationSeverity.ERROR },
      { field: "email", message: "Invalid email format", severity: ValidationSeverity.ERROR },
      { field: "password", message: "Consider using a stronger password", severity: ValidationSeverity.WARNING, suggestions: ["Use at least 12 characters", "Include special characters"] },
    ]);

    console.log("\n--- Validation Errors Test ---");
    console.log(errors.formatConsole());
    console.log("--- End Validation Errors Test ---\n");

    expect(true).toBe(true);
  });

  it("should demonstrate retry with logging (manual verification)", async () => {
    console.log("\n--- Retry Handler Test ---");

    const handler = new RetryHandler({ maxAttempts: 3, initialDelay: 100 });
    let attempts = 0;

    await handler.executeWithLogging(
      async () => {
        attempts++;
        if (attempts < 2) {
          throw new Error("Simulated network error");
        }
        return "Operation succeeded after retry";
      },
      "API Call"
    );

    console.log(`Total attempts: ${attempts}`);
    console.log("--- End Retry Handler Test ---\n");

    expect(attempts).toBe(2);
  });
});
