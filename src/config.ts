/**
 * Configuration management for Audit Archaeologist (TypeScript/Node.js side)
 * 加载 .env 文件和环境变量，支持 YAML 配置文件
 */

import { config as loadEnv } from "dotenv";
import { readFileSync, existsSync } from "fs";
import { join, resolve, dirname } from "path";
import { fileURLToPath } from "url";
import { parse as parseYaml } from "yaml";

// Load .env file
loadEnv();

// Get project root directory
const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "..");

/**
 * LLM Configuration
 */
export interface LLMConfig {
  provider: string;
  model: string;
  apiKey: string;
  enabled: boolean;
}

/**
 * Path Configuration
 */
export interface PathConfig {
  dataDir: string;
  outputDir: string;
}

/**
 * Feature Flags
 */
export interface FeatureFlags {
  enableLlm: boolean;
  enableVerbose: boolean;
  enableFileLog: boolean;
  enableTimeline: boolean;
  enableFossilDetection: boolean;
}

/**
 * Analysis Settings
 */
export interface AnalysisConfig {
  similarityThreshold: number;
  fossilScoreThreshold: number;
  maxClauseLength: number;
}

/**
 * API Settings
 */
export interface ApiConfig {
  port: number;
  maxFileSize: number;
  maxFiles: number;
}

/**
 * Logging Settings
 */
export interface LoggingConfig {
  level: string;
  consoleColors: boolean;
}

/**
 * Full Configuration
 */
export interface Config {
  llm: LLMConfig;
  paths: PathConfig;
  features: FeatureFlags;
  analysis: AnalysisConfig;
  api: ApiConfig;
  logging: LoggingConfig;
}

/**
 * Default configuration values
 */
const DEFAULT_CONFIG: Config = {
  llm: {
    provider: process.env.LLM_PROVIDER || "openai",
    model: process.env.LLM_MODEL || "gpt-4",
    apiKey: process.env.OPENAI_API_KEY || process.env.ANTHROPIC_API_KEY || "",
    enabled: process.env.ENABLE_LLM !== "false",
  },
  paths: {
    dataDir: process.env.DATA_DIR || "./data",
    outputDir: process.env.OUTPUT_DIR || "./data/output",
  },
  features: {
    enableLlm: process.env.ENABLE_LLM !== "false",
    enableVerbose: process.env.ENABLE_VERBOSE === "true",
    enableFileLog: process.env.ENABLE_FILE_LOG === "true",
    enableTimeline: process.env.ENABLE_TIMELINE !== "false",
    enableFossilDetection: process.env.ENABLE_FOSSIL_DETECTION !== "false",
  },
  analysis: {
    similarityThreshold: 70,
    fossilScoreThreshold: 60,
    maxClauseLength: 5000,
  },
  api: {
    port: parseInt(process.env.PORT || "3000", 10),
    maxFileSize: 10 * 1024 * 1024, // 10MB
    maxFiles: 20,
  },
  logging: {
    level: process.env.LOG_LEVEL || "info",
    consoleColors: process.env.LOG_COLORS !== "false",
  },
};

/**
 * Load YAML configuration file
 */
function loadYamlConfig(): Partial<Config> {
  const yamlPath = join(PROJECT_ROOT, "config.yaml");
  if (!existsSync(yamlPath)) {
    return {};
  }

  try {
    const yamlContent = readFileSync(yamlPath, "utf-8");
    const yamlConfig = parseYaml(yamlContent);

    const result: Partial<Config> = {};

    if (yamlConfig.llm) {
      result.llm = {
        provider: yamlConfig.llm.provider || DEFAULT_CONFIG.llm.provider,
        model: yamlConfig.llm.model || DEFAULT_CONFIG.llm.model,
        apiKey: yamlConfig.llm.api_key || DEFAULT_CONFIG.llm.apiKey,
        enabled: yamlConfig.llm.enabled ?? DEFAULT_CONFIG.llm.enabled,
      };
    }

    if (yamlConfig.paths) {
      result.paths = {
        dataDir: yamlConfig.paths.data_dir || DEFAULT_CONFIG.paths.dataDir,
        outputDir: yamlConfig.paths.output_dir || DEFAULT_CONFIG.paths.outputDir,
      };
    }

    if (yamlConfig.features) {
      result.features = {
        enableLlm: yamlConfig.features.enable_llm ?? DEFAULT_CONFIG.features.enableLlm,
        enableVerbose: yamlConfig.features.enable_verbose ?? DEFAULT_CONFIG.features.enableVerbose,
        enableFileLog: yamlConfig.features.enable_file_log ?? DEFAULT_CONFIG.features.enableFileLog,
        enableTimeline: yamlConfig.features.enable_timeline ?? DEFAULT_CONFIG.features.enableTimeline,
        enableFossilDetection: yamlConfig.features.enable_fossil_detection ?? DEFAULT_CONFIG.features.enableFossilDetection,
      };
    }

    if (yamlConfig.analysis) {
      result.analysis = {
        similarityThreshold: yamlConfig.analysis.similarity_threshold || DEFAULT_CONFIG.analysis.similarityThreshold,
        fossilScoreThreshold: yamlConfig.analysis.fossil_score_threshold || DEFAULT_CONFIG.analysis.fossilScoreThreshold,
        maxClauseLength: yamlConfig.analysis.max_clause_length || DEFAULT_CONFIG.analysis.maxClauseLength,
      };
    }

    if (yamlConfig.api) {
      result.api = {
        port: yamlConfig.api.port || DEFAULT_CONFIG.api.port,
        maxFileSize: yamlConfig.api.max_file_size || DEFAULT_CONFIG.api.maxFileSize,
        maxFiles: yamlConfig.api.max_files || DEFAULT_CONFIG.api.maxFiles,
      };
    }

    if (yamlConfig.logging) {
      result.logging = {
        level: yamlConfig.logging.level || DEFAULT_CONFIG.logging.level,
        consoleColors: yamlConfig.logging.console_colors ?? DEFAULT_CONFIG.logging.consoleColors,
      };
    }

    return result;
  } catch (error) {
    console.warn("Warning: Failed to load config.yaml, using defaults:", error);
    return {};
  }
}

/**
 * Deep merge objects (second overwrites first)
 */
function deepMerge<T extends Record<string, any>>(target: T, source: Partial<T>): T {
  const result = { ...target };
  for (const key of Object.keys(source) as (keyof T)[]) {
    if (source[key] !== undefined) {
      if (
        typeof source[key] === "object" &&
        source[key] !== null &&
        !Array.isArray(source[key]) &&
        typeof target[key] === "object" &&
        target[key] !== null
      ) {
        result[key] = deepMerge(target[key], source[key] as any);
      } else {
        result[key] = source[key] as T[keyof T];
      }
    }
  }
  return result;
}

/**
 * Load configuration from YAML + environment variables
 * Environment variables take precedence over YAML config
 */
function loadConfig(): Config {
  const yamlConfig = loadYamlConfig();

  // Start with defaults, merge YAML, then merge environment variables
  let config = deepMerge(DEFAULT_CONFIG, yamlConfig);

  // Override with environment variables (highest priority)
  config = {
    ...config,
    llm: {
      ...config.llm,
      provider: process.env.LLM_PROVIDER || config.llm.provider,
      model: process.env.LLM_MODEL || config.llm.model,
      apiKey: process.env.OPENAI_API_KEY || process.env.ANTHROPIC_API_KEY || config.llm.apiKey,
      enabled: process.env.ENABLE_LLM !== "false",
    },
    paths: {
      ...config.paths,
      dataDir: process.env.DATA_DIR || config.paths.dataDir,
      outputDir: process.env.OUTPUT_DIR || config.paths.outputDir,
    },
    features: {
      ...config.features,
      enableLlm: process.env.ENABLE_LLM !== "false",
      enableVerbose: process.env.ENABLE_VERBOSE === "true",
      enableFileLog: process.env.ENABLE_FILE_LOG === "true",
      enableTimeline: process.env.ENABLE_TIMELINE !== "false",
      enableFossilDetection: process.env.ENABLE_FOSSIL_DETECTION !== "false",
    },
    api: {
      ...config.api,
      port: parseInt(process.env.PORT || String(config.api.port), 10),
    },
    logging: {
      ...config.logging,
      level: process.env.LOG_LEVEL || config.logging.level,
      consoleColors: process.env.LOG_COLORS !== "false",
    },
  };

  return config;
}

// Global config instance
export const config = loadConfig();

// Convenience accessors
export const llmConfig: LLMConfig = config.llm;
export const pathConfig: PathConfig = config.paths;
export const featureFlags: FeatureFlags = config.features;
export const analysisConfig: AnalysisConfig = config.analysis;
export const apiConfig: ApiConfig = config.api;
export const loggingConfig: LoggingConfig = config.logging;

/**
 * Check if LLM is enabled
 */
export function isLlmEnabled(): boolean {
  return config.llm.enabled && !!config.llm.apiKey;
}

/**
 * Get effective LLM provider
 */
export function getLlmProvider(): string {
  return config.llm.provider;
}

/**
 * Get effective LLM model
 */
export function getLlmModel(): string {
  return config.llm.model;
}
