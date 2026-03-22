/**
 * Retry Handler - API call retry logic with exponential backoff
 * 最多重试3次的 API 调用重试逻辑
 */

import chalk from "chalk";

/**
 * Retry configuration
 */
export interface RetryConfig {
  maxAttempts: number;       // Maximum number of attempts (default 3)
  initialDelay: number;     // Initial delay in ms (default 1000)
  maxDelay: number;         // Maximum delay in ms (default 10000)
  backoffMultiplier: number; // Backoff multiplier (default 2)
  jitter: boolean;          // Add random jitter
  retryableErrors: string[]; // Error codes/messages that should trigger retry
  onRetry?: (attempt: number, error: Error, delay: number) => void;
  onSuccess?: (attempt: number, result: unknown) => void;
  onFailure?: (error: Error, attempts: number) => void;
}

/**
 * Default configuration
 */
const DEFAULT_CONFIG: RetryConfig = {
  maxAttempts: 3,
  initialDelay: 1000,
  maxDelay: 10000,
  backoffMultiplier: 2,
  jitter: true,
  retryableErrors: [
    "ECONNRESET",
    "ECONNREFUSED",
    "ETIMEDOUT",
    "ENOTFOUND",
    "ENETUNREACH",
    "EAI_AGAIN",
    "network",
    "timeout",
    "503",
    "502",
    "429",
    "rate limit",
  ],
};

/**
 * Retry error class
 */
export class RetryError extends Error {
  public readonly attempts: number;
  public readonly lastError: Error;
  public readonly results: unknown[];

  constructor(message: string, attempts: number, lastError: Error, results: unknown[] = []) {
    super(message);
    this.name = "RetryError";
    this.attempts = attempts;
    this.lastError = lastError;
    this.results = results;
  }
}

/**
 * Check if an error is retryable
 */
function isRetryable(error: unknown, retryableErrors: string[]): boolean {
  if (!error) return false;

  const errorStr = error instanceof Error ? error.message : String(error);
  const errorCode = error instanceof Error && (error as any).code ? (error as any).code : "";

  for (const retryable of retryableErrors) {
    if (errorStr.toLowerCase().includes(retryable.toLowerCase()) ||
        errorCode.includes(retryable)) {
      return true;
    }
  }

  return false;
}

/**
 * Calculate delay with exponential backoff
 */
function calculateDelay(
  attempt: number,
  config: RetryConfig
): number {
  let delay = config.initialDelay * Math.pow(config.backoffMultiplier, attempt - 1);
  delay = Math.min(delay, config.maxDelay);

  if (config.jitter) {
    // Add random jitter: 0-25% of current delay
    const jitterAmount = delay * Math.random() * 0.25;
    delay += jitterAmount;
  }

  return Math.floor(delay);
}

/**
 * Sleep for specified duration
 */
function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Retry Handler class
 */
export class RetryHandler {
  private config: RetryConfig;

  constructor(config: Partial<RetryConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
  }

  /**
   * Update configuration
   */
  setConfig(config: Partial<RetryConfig>): void {
    this.config = { ...this.config, ...config };
  }

  /**
   * Execute a function with retry logic
   */
  async execute<T>(
    fn: () => Promise<T>,
    options?: Partial<RetryConfig>
  ): Promise<T> {
    const config = { ...this.config, ...options };
    const results: unknown[] = [];
    let lastError: Error | undefined;

    for (let attempt = 1; attempt <= config.maxAttempts; attempt++) {
      try {
        const result = await fn();
        results.push(result);

        if (config.onSuccess && attempt > 1) {
          config.onSuccess(attempt, result);
        }

        return result;
      } catch (error) {
        lastError = error instanceof Error ? error : new Error(String(error));

        if (config.onRetry && attempt < config.maxAttempts) {
          const isRetryableError = isRetryable(error, config.retryableErrors);

          if (isRetryableError) {
            const delay = calculateDelay(attempt, config);
            config.onRetry(attempt, lastError, delay);
            await sleep(delay);
          } else {
            // Non-retryable error, throw immediately
            if (config.onFailure) {
              config.onFailure(lastError, attempt);
            }
            throw lastError;
          }
        } else if (attempt === config.maxAttempts) {
          // Max attempts reached
          if (config.onFailure) {
            config.onFailure(lastError, attempt);
          }
        }
      }
    }

    // This should never be reached, but just in case
    throw new RetryError(
      `Failed after ${config.maxAttempts} attempts`,
      config.maxAttempts,
      lastError!,
      results
    );
  }

  /**
   * Execute with automatic console logging
   */
  async executeWithLogging<T>(
    fn: () => Promise<T>,
    operationName: string = "Operation",
    options?: Partial<RetryConfig>
  ): Promise<T> {
    const config = { ...this.config, ...options };

    config.onRetry = (attempt, error, delay) => {
      console.log(
        chalk.yellow(`⚠ ${operationName} failed (attempt ${attempt}/${config.maxAttempts}): ${error.message}`)
      );
      console.log(chalk.gray(`  Retrying in ${Math.round(delay / 1000)}s...`));
    };

    config.onSuccess = (attempt, result) => {
      if (attempt > 1) {
        console.log(
          chalk.green(`✓ ${operationName} succeeded on attempt ${attempt}`)
        );
      }
    };

    config.onFailure = (error, attempts) => {
      console.log(
        chalk.red(`✖ ${operationName} failed after ${attempts} attempts: ${error.message}`)
      );
    };

    return this.execute(fn, config);
  }

  /**
   * Static convenience method
   */
  static async withRetry<T>(
    fn: () => Promise<T>,
    options?: Partial<RetryConfig>
  ): Promise<T> {
    const handler = new RetryHandler(options);
    return handler.execute(fn, options);
  }

  /**
   * Static convenience method with logging
   */
  static async withRetryLogging<T>(
    fn: () => Promise<T>,
    operationName: string,
    options?: Partial<RetryConfig>
  ): Promise<T> {
    const handler = new RetryHandler(options);
    return handler.executeWithLogging(fn, operationName, options);
  }
}

/**
 * Create a retry decorator for class methods
 */
export function retryable(options?: Partial<RetryConfig>) {
  return function <T>(
    _target: object,
    propertyKey: string,
    descriptor: PropertyDescriptor
  ) {
    const originalMethod = descriptor.value;
    const handler = new RetryHandler(options);

    descriptor.value = async function (...args: unknown[]) {
      return handler.execute(() => originalMethod.apply(this, args));
    };

    return descriptor;
  };
}

export default RetryHandler;
