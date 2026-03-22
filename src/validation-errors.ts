/**
 * Validation Errors - User-friendly input error handling
 * 提供友好的用户输入错误提示
 */

import chalk from "chalk";

/**
 * Error severity level
 */
export enum ValidationSeverity {
  ERROR = "error",
  WARNING = "warning",
  INFO = "info",
}

/**
 * Single validation error
 */
export interface ValidationError {
  field?: string;
  message: string;
  code?: string;
  severity: ValidationSeverity;
  suggestions?: string[];
}

/**
 * Validation errors container
 */
export class ValidationErrors extends Error {
  public readonly errors: ValidationError[];
  public readonly message: string;

  constructor(errors: ValidationError[] = [], message: string = "Validation failed") {
    super(message);
    this.name = "ValidationErrors";
    this.errors = errors;
    this.message = message;
  }

  /**
   * Check if there are any errors (not warnings)
   */
  hasErrors(): boolean {
    return this.errors.some((e) => e.severity === ValidationSeverity.ERROR);
  }

  /**
   * Get all errors (excluding warnings)
   */
  getErrors(): ValidationError[] {
    return this.errors.filter((e) => e.severity === ValidationSeverity.ERROR);
  }

  /**
   * Get all warnings
   */
  getWarnings(): ValidationError[] {
    return this.errors.filter((e) => e.severity === ValidationSeverity.WARNING);
  }

  /**
   * Format for console output
   */
  formatConsole(): string {
    if (this.errors.length === 0) {
      return chalk.green("✓ Validation passed");
    }

    const lines: string[] = [];

    lines.push(chalk.red(`\n✖ ${this.message}\n`));

    for (const error of this.errors) {
      if (error.severity === ValidationSeverity.ERROR) {
        const fieldPrefix = error.field ? `${chalk.cyan(error.field)}: ` : "";
        lines.push(chalk.red(`  • ${fieldPrefix}${error.message}`));
      } else if (error.severity === ValidationSeverity.WARNING) {
        const fieldPrefix = error.field ? `${chalk.cyan(error.field)}: ` : "";
        lines.push(chalk.yellow(`  ⚠ ${fieldPrefix}${error.message}`));
      } else {
        const fieldPrefix = error.field ? `${chalk.cyan(error.field)}: ` : "";
        lines.push(chalk.blue(`  • ${fieldPrefix}${error.message}`));
      }

      if (error.suggestions && error.suggestions.length > 0) {
        for (const suggestion of error.suggestions) {
          lines.push(chalk.gray(`    → ${suggestion}`));
        }
      }
    }

    return lines.join("\n");
  }

  /**
   * Format as structured object
   */
  toJSON(): {
    message: string;
    errorCount: number;
    warningCount: number;
    errors: ValidationError[];
  } {
    return {
      message: this.message,
      errorCount: this.getErrors().length,
      warningCount: this.getWarnings().length,
      errors: this.errors,
    };
  }
}

/**
 * Validation rule result
 */
export interface ValidationRuleResult {
  valid: boolean;
  error?: string;
  warning?: string;
  suggestions?: string[];
}

/**
 * Validation rule function
 */
export type ValidationRule<T> = (value: T, context?: Record<string, unknown>) => ValidationRuleResult;

/**
 * Validator class for building complex validation
 */
export class Validator<T> {
  private rules: Map<keyof T | string, ValidationRule<unknown>[]> = new Map();
  private requiredFields: Set<keyof T | string> = new Set();

  /**
   * Add validation rule for a field
   */
  addRule(field: string, rule: ValidationRule<unknown>): this {
    if (!this.rules.has(field)) {
      this.rules.set(field, []);
    }
    this.rules.get(field)!.push(rule);
    return this;
  }

  /**
   * Mark field as required
   */
  require(field: keyof T | string): this {
    this.requiredFields.add(field);
    return this;
  }

  /**
   * Validate a value
   */
  validate(value: T, context?: Record<string, unknown>): ValidationErrors {
    const errors: ValidationError[] = [];
    const valueObj = value as Record<string, unknown>;

    // Check required fields
    for (const fieldKey of this.requiredFields) {
      const field = String(fieldKey);
      if (valueObj[field] === undefined || valueObj[field] === null || valueObj[field] === "") {
        errors.push({
          field,
          message: `Field is required`,
          code: "REQUIRED",
          severity: ValidationSeverity.ERROR,
          suggestions: [`Please provide a value for ${field}`],
        });
      }
    }

    // Run rules
    for (const [fieldKey, rules] of this.rules.entries()) {
      const field = String(fieldKey);
      const fieldValue = valueObj[field];

      for (const rule of rules) {
        try {
          const result = rule(fieldValue as T[keyof T], context as Record<string, unknown>);

          if (!result.valid) {
            errors.push({
              field: String(field),
              message: result.error || "Validation failed",
              severity: ValidationSeverity.ERROR,
              suggestions: result.suggestions,
            });
          } else if (result.warning) {
            errors.push({
              field: String(field),
              message: result.warning,
              severity: ValidationSeverity.WARNING,
              suggestions: result.suggestions,
            });
          }
        } catch (err) {
          errors.push({
            field: String(field),
            message: `Validation error: ${err instanceof Error ? err.message : String(err)}`,
            severity: ValidationSeverity.ERROR,
          });
        }
      }
    }

    return new ValidationErrors(errors);
  }
}

/**
 * Common validation rules
 */
export const ValidationRules = {
  /**
   * String must not be empty
   */
  notEmpty: (message?: string): ValidationRule<string> => {
    return (value) => ({
      valid: value !== undefined && value !== null && value.toString().trim() !== "",
      error: message || "Value cannot be empty",
    });
  },

  /**
   * String length range
   */
  lengthRange: (min: number, max: number, fieldName?: string): ValidationRule<string> => {
    return (value) => ({
      valid: value === undefined || value === null || (value.length >= min && value.length <= max),
      error: `${fieldName || "Value"} must be between ${min} and ${max} characters`,
    });
  },

  /**
   * Number range
   */
  numberRange: (min: number, max: number, fieldName?: string): ValidationRule<number> => {
    return (value) => ({
      valid: value === undefined || value === null || (value >= min && value <= max),
      error: `${fieldName || "Value"} must be between ${min} and ${max}`,
    });
  },

  /**
   * Must be one of allowed values
   */
  oneOf: <T>(allowed: T[], fieldName?: string): ValidationRule<T> => {
    return (value) => ({
      valid: value === undefined || value === null || allowed.includes(value),
      error: `${fieldName || "Value"} must be one of: ${allowed.join(", ")}`,
    });
  },

  /**
   * Must match pattern
   */
  pattern: (regex: RegExp, message?: string): ValidationRule<string> => {
    return (value) => ({
      valid: value === undefined || value === null || regex.test(value),
      error: message || "Value does not match required format",
    });
  },

  /**
   * File must exist (path check)
   */
  fileExists: (message?: string): ValidationRule<string> => {
    return (value) => {
      if (value === undefined || value === null) {
        return { valid: true };
      }
      try {
        const { existsSync } = require("fs");
        const exists = existsSync(value);
        return {
          valid: exists,
          error: message || `File does not exist: ${value}`,
          suggestions: exists ? undefined : ["Check the file path and try again"],
        };
      } catch {
        return { valid: true };
      }
    };
  },

  /**
   * Must be valid file extension
   */
  fileExtension: (allowed: string[], message?: string): ValidationRule<string> => {
    return (value) => {
      if (value === undefined || value === null) {
        return { valid: true };
      }
      const ext = value.includes(".") ? value.split(".").pop()!.toLowerCase() : "";
      const valid = allowed.map((e) => e.toLowerCase()).includes(ext);
      return {
        valid,
        error: message || `File extension must be one of: ${allowed.join(", ")}`,
        suggestions: [`Allowed extensions: ${allowed.join(", ")}`],
      };
    };
  },
};

/**
 * Format validation error for display
 */
export function formatValidationError(error: ValidationError, index: number): string {
  const lines: string[] = [];
  const prefix = `${index + 1}.`;

  if (error.severity === ValidationSeverity.ERROR) {
    const fieldPart = error.field ? `${chalk.cyan(error.field)}: ` : "";
    lines.push(`${chalk.red(prefix)} ${fieldPart}${chalk.white(error.message)}`);
  } else if (error.severity === ValidationSeverity.WARNING) {
    const fieldPart = error.field ? `${chalk.cyan(error.field)}: ` : "";
    lines.push(`${chalk.yellow(prefix)} ${fieldPart}${chalk.white(error.message)}`);
  } else {
    const fieldPart = error.field ? `${chalk.cyan(error.field)}: ` : "";
    lines.push(`${chalk.blue(prefix)} ${fieldPart}${chalk.white(error.message)}`);
  }

  if (error.suggestions) {
    for (const suggestion of error.suggestions) {
      lines.push(chalk.gray(`   → ${suggestion}`));
    }
  }

  return lines.join("\n");
}

export default ValidationErrors;
