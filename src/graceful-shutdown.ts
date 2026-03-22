/**
 * Graceful Shutdown - Handle SIGTERM/SIGINT signals properly
 * 确保进程在收到终止信号时能安全关闭
 */

import chalk from "chalk";

/**
 * Shutdown handler type
 */
export type ShutdownHandler = () => Promise<void> | void;

/**
 * Shutdown event type
 */
export type ShutdownEvent = "SIGTERM" | "SIGINT" | "SIGUSR1" | "SIGUSR2" | "exit";

/**
 * Graceful shutdown configuration
 */
export interface GracefulShutdownConfig {
  timeout: number;           // Max time to wait for cleanup (ms)
  forceExit: boolean;        // Force exit after timeout
  logEnabled: boolean;      // Enable shutdown logging
  signals: ShutdownEvent[]; // Signals to listen for
}

/**
 * Default configuration
 */
const DEFAULT_CONFIG: GracefulShutdownConfig = {
  timeout: 30000, // 30 seconds
  forceExit: true,
  logEnabled: true,
  signals: ["SIGTERM", "SIGINT"],
};

/**
 * Graceful Shutdown Manager class
 */
export class GracefulShutdown {
  private config: GracefulShutdownConfig;
  private handlers: ShutdownHandler[] = [];
  private isShuttingDown: boolean = false;
  private shutdownInProgress: Promise<void> | null = null;
  private logger: (msg: string) => void;

  constructor(config: Partial<GracefulShutdownConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
    this.logger = this.config.logEnabled
      ? (msg: string) => console.log(chalk.cyan(`[Shutdown] ${msg}`))
      : () => {};
  }

  /**
   * Register a shutdown handler
   * Handlers are executed in reverse order of registration (LIFO)
   */
  registerHandler(handler: ShutdownHandler): void {
    this.handlers.push(handler);
  }

  /**
   * Unregister a shutdown handler
   */
  unregisterHandler(handler: ShutdownHandler): void {
    const index = this.handlers.indexOf(handler);
    if (index > -1) {
      this.handlers.splice(index, 1);
    }
  }

  /**
   * Execute all shutdown handlers
   */
  private async executeHandlers(): Promise<void> {
    this.logger("Starting shutdown handlers...");

    const errors: Error[] = [];

    // Execute handlers in reverse order
    for (let i = this.handlers.length - 1; i >= 0; i--) {
      const handler = this.handlers[i];
      try {
        this.logger(`Executing handler ${i + 1}/${this.handlers.length}...`);
        const result = handler();
        if (result instanceof Promise) {
          await result;
        }
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err));
        errors.push(error);
        this.logger(`Handler ${i + 1} failed: ${error.message}`);
      }
    }

    if (errors.length > 0) {
      this.logger(`Shutdown completed with ${errors.length} error(s)`);
    } else {
      this.logger("Shutdown completed successfully");
    }
  }

  /**
   * Start listening for shutdown signals
   */
  startListening(): void {
    for (const signal of this.config.signals) {
      if (signal === "exit") continue;

      process.on(signal, () => {
        this.shutdown(signal);
      });
    }

    // Also handle manual exit
    process.on("exit", (code: number) => {
      this.logger(`Process exiting with code ${code}`);
    });

    this.logger(`Listening for signals: ${this.config.signals.join(", ")}`);
  }

  /**
   * Stop listening for shutdown signals
   */
  stopListening(): void {
    for (const signal of this.config.signals) {
      if (signal === "exit") continue;
      process.removeListener(signal, this.shutdown.bind(this));
    }
  }

  /**
   * Perform shutdown
   */
  async shutdown(event: ShutdownEvent): Promise<void> {
    if (this.isShuttingDown) {
      this.logger("Shutdown already in progress, ignoring signal");
      return;
    }

    this.isShuttingDown = true;
    this.logger(`Received ${event}, initiating graceful shutdown...`);

    // Don't wait for timeout if already done
    const timeoutPromise = new Promise<void>((resolve) => {
      setTimeout(() => {
        this.logger("Shutdown timeout reached");
        resolve();
      }, this.config.timeout);
    });

    try {
      this.shutdownInProgress = this.executeHandlers();

      await Promise.race([this.shutdownInProgress, timeoutPromise]);

      this.logger("Shutting down process...");
      process.exit(0);
    } catch (err) {
      this.logger(`Shutdown error: ${err}`);
      if (this.config.forceExit) {
        this.logger("Forcing exit...");
        process.exit(1);
      }
    }
  }

  /**
   * Check if shutdown is in progress
   */
  isShuttingDownNow(): boolean {
    return this.isShuttingDown;
  }

  /**
   * Wait for shutdown to complete
   */
  async waitForShutdown(): Promise<void> {
    if (this.shutdownInProgress) {
      await this.shutdownInProgress;
    }
  }

  /**
   * Create a shutdown guard that prevents shutdown during critical operations
   */
  createShutdownGuard(): {
    beginCriticalOperation: () => void;
    endCriticalOperation: () => void;
    isInCriticalOperation: () => boolean;
  } {
    let criticalOperations = 0;

    return {
      beginCriticalOperation: () => {
        criticalOperations++;
        this.logger(`Critical operation started (${criticalOperations} active)`);
      },
      endCriticalOperation: () => {
        criticalOperations--;
        this.logger(`Critical operation ended (${criticalOperations} remaining)`);
      },
      isInCriticalOperation: () => criticalOperations > 0,
    };
  }
}

// Default instance
let defaultManager: GracefulShutdown | null = null;

/**
 * Get or create default graceful shutdown manager
 */
export function getGracefulShutdown(config?: Partial<GracefulShutdownConfig>): GracefulShutdown {
  if (!defaultManager) {
    defaultManager = new GracefulShutdown(config);
    defaultManager.startListening();
  }
  return defaultManager;
}

/**
 * Set default graceful shutdown manager
 */
export function setGracefulShutdown(manager: GracefulShutdown): void {
  if (defaultManager) {
    defaultManager.stopListening();
  }
  defaultManager = manager;
  manager.startListening();
}

/**
 * Convenience function to register a shutdown handler with default manager
 */
export function onShutdown(handler: ShutdownHandler): void {
  getGracefulShutdown().registerHandler(handler);
}

export default GracefulShutdown;
