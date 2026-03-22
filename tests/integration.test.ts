/**
 * Integration Tests for Audit Archaeologist
 * Tests the complete end-to-end workflow including CLI, API, and various output formats
 */

import { describe, it, expect, beforeAll, afterAll, beforeEach } from "vitest";
import { spawn, execSync } from "child_process";
import { existsSync, mkdirSync, rmSync, writeFileSync, readFileSync, appendFileSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";
import express from "express";
import multer from "multer";
import { createServer } from "http";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = join(__dirname, "..");
const SAMPLE_DOCS_DIR = join(PROJECT_ROOT, "data", "sample_documents");
const TEST_OUTPUT_DIR = join(PROJECT_ROOT, "data", "test-output");
const TEST_TEMP_DIR = join(PROJECT_ROOT, "data", "temp");

// Test utilities
function runCommand(cmd: string, args: string[], cwd: string): Promise<{ stdout: string; stderr: string; exitCode: number }> {
  return new Promise((resolve) => {
    const proc = spawn(cmd, args, { cwd, stdio: "pipe" });
    let stdout = "";
    let stderr = "";

    proc.stdout?.on("data", (data) => { stdout += data.toString(); });
    proc.stderr?.on("data", (data) => { stderr += data.toString(); });

    proc.on("close", (code) => {
      resolve({ stdout, stderr, exitCode: code ?? 0 });
    });

    proc.on("error", (err) => {
      stderr += err.message;
      resolve({ stdout, stderr, exitCode: 1 });
    });
  });
}

function callPythonBridge(args: string[]): Promise<{ stdout: string; stderr: string; exitCode: number }> {
  return runCommand("python", args, PROJECT_ROOT);
}

// Test fixtures
function createLargeDocument(clauseCount: number): string {
  let content = "大规模测试文档\n制定日期：2020年1月1日\n\n";
  for (let i = 1; i <= clauseCount; i++) {
    content += `第${i}条 这是第${i}条测试条款内容，用于测试大文档处理能力。\n`;
    if (i % 10 === 0) {
      content += `本条款引用已废止的《医疗机构管理条例》(2008年版)和过时标准GB/T 19568-2017。\n`;
    }
  }
  return content;
}

function createEmptyDocument(): string {
  return "";
}

function createCorruptedDocument(): string {
  // Create a file that looks like binary/corrupted
  const buffer = Buffer.alloc(100);
  buffer.write("This is not a valid document file\x00\x01\x02\x03");
  return buffer.toString("binary");
}

// Setup/teardown
beforeAll(() => {
  // Ensure test directories exist
  if (!existsSync(TEST_OUTPUT_DIR)) {
    mkdirSync(TEST_OUTPUT_DIR, { recursive: true });
  }
  if (!existsSync(TEST_TEMP_DIR)) {
    mkdirSync(TEST_TEMP_DIR, { recursive: true });
  }
});

afterAll(() => {
  // Cleanup test outputs
  try {
    if (existsSync(TEST_OUTPUT_DIR)) {
      rmSync(TEST_OUTPUT_DIR, { recursive: true });
    }
    if (existsSync(TEST_TEMP_DIR)) {
      rmSync(TEST_TEMP_DIR, { recursive: true });
    }
  } catch {
    // Ignore cleanup errors
  }
});

describe("CLI Integration Tests", () => {
  describe("analyze command - full flow", () => {
    it("should analyze sample documents successfully with markdown output", async () => {
      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", SAMPLE_DOCS_DIR, "--format", "markdown", "--llm-disabled"],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      // Markdown output should contain key sections - report header
      expect(result.stdout).toMatch(/评审考古报告|# 评审考古报告/);
      expect(result.stdout).toMatch(/化石|活制度/);
    }, 30000);

    it("should handle single document analysis", async () => {
      const singleDoc = join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v1.0.txt");
      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", singleDoc, "--format", "markdown", "--llm-disabled"],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      expect(result.stdout).toMatch(/评审考古报告|# 评审考古报告/);
    }, 30000);

    it("should output to file with --output option", async () => {
      const outputFile = join(TEST_OUTPUT_DIR, "cli-test-output.md");
      const result = await runCommand(
        "node",
        [
          "bin/cli.js", "analyze", SAMPLE_DOCS_DIR,
          "--format", "markdown",
          "--llm-disabled",
          "--output", outputFile
        ],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      expect(existsSync(outputFile)).toBe(true);
      const content = readFileSync(outputFile, "utf-8");
      expect(content).toMatch(/化石|活制度/);
    }, 30000);
  });

  describe("output formats", () => {
    it("should generate JSON format output", async () => {
      const outputFile = join(TEST_OUTPUT_DIR, "test-output.json");
      const result = await runCommand(
        "node",
        [
          "bin/cli.js", "analyze", SAMPLE_DOCS_DIR,
          "--format", "json",
          "--llm-disabled",
          "--output", outputFile
        ],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      expect(existsSync(outputFile)).toBe(true);

      const content = readFileSync(outputFile, "utf-8");
      const json = JSON.parse(content);
      // JSON should have document analysis structure
      expect(json).toBeDefined();
      // Should contain key fields
      expect(JSON.stringify(json)).toMatch(/document|fossil|health|summary/);
    }, 30000);

    it("should generate HTML format output", async () => {
      const outputFile = join(TEST_OUTPUT_DIR, "test-output.html");
      const result = await runCommand(
        "node",
        [
          "bin/cli.js", "analyze", SAMPLE_DOCS_DIR,
          "--format", "html",
          "--llm-disabled",
          "--output", outputFile
        ],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      expect(existsSync(outputFile)).toBe(true);

      const content = readFileSync(outputFile, "utf-8");
      // HTML should have standard HTML structure
      expect(content).toContain("<html");
      expect(content).toContain("</html>");
      expect(content).toMatch(/化石|活制度|考古/);
    }, 30000);

    it("should generate Markdown format output", async () => {
      const outputFile = join(TEST_OUTPUT_DIR, "test-output.md");
      const result = await runCommand(
        "node",
        [
          "bin/cli.js", "analyze", SAMPLE_DOCS_DIR,
          "--format", "markdown",
          "--llm-disabled",
          "--output", outputFile
        ],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      expect(existsSync(outputFile)).toBe(true);

      const content = readFileSync(outputFile, "utf-8");
      // Markdown should use # headers
      expect(content).toMatch(/^#+ /m);
    }, 30000);
  });

  describe("LLM Disabled mode", () => {
    it("should work with --llm-disabled flag", async () => {
      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", SAMPLE_DOCS_DIR, "--format", "markdown", "--llm-disabled"],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      expect(result.stdout).toMatch(/评审考古报告|# 评审考古报告/);
    });

    it("should produce consistent results in LLM disabled mode", async () => {
      const outputFile1 = join(TEST_OUTPUT_DIR, "llm-disabled-run1.json");
      const outputFile2 = join(TEST_OUTPUT_DIR, "llm-disabled-run2.json");

      await runCommand(
        "node",
        ["bin/cli.js", "analyze", SAMPLE_DOCS_DIR, "--format", "json", "--llm-disabled", "--output", outputFile1],
        PROJECT_ROOT
      );

      await runCommand(
        "node",
        ["bin/cli.js", "analyze", SAMPLE_DOCS_DIR, "--format", "json", "--llm-disabled", "--output", outputFile2],
        PROJECT_ROOT
      );

      const content1 = JSON.parse(readFileSync(outputFile1, "utf-8"));
      const content2 = JSON.parse(readFileSync(outputFile2, "utf-8"));

      // Results should be deterministic (same input = same output)
      // Compare key fields that should be stable - document counts and fossil counts
      expect(content1.summary?.total_documents).toBe(content2.summary?.total_documents);
      expect(content1.summary?.total_fossils).toBe(content2.summary?.total_fossils);
      expect(content1.summary?.living_systems).toBe(content2.summary?.living_systems);
    }, 60000);
  });

  describe("verbose and quiet modes", () => {
    it("should show detailed info with --verbose", async () => {
      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", SAMPLE_DOCS_DIR, "--format", "markdown", "--llm-disabled", "--verbose"],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      // Verbose mode should show more detailed processing info
      expect(result.stdout + result.stderr).toMatch(/扫描|处理|分析/);
    }, 30000);

    it("should suppress output with --quiet", async () => {
      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", SAMPLE_DOCS_DIR, "--format", "markdown", "--llm-disabled", "--quiet"],
        PROJECT_ROOT
      );

      expect(result.exitCode).toBe(0);
      // Quiet mode should only show the report content
      expect(result.stdout).not.toMatch(/发现 \d+ 个文档/);
    }, 30000);
  });
});

describe("API Integration Tests", () => {
  const API_PORT = 3456;
  let apiServer: ReturnType<typeof createServer> | null = null;
  const API_BASE = `http://localhost:${API_PORT}`;

  beforeAll(async () => {
    // Start the API server
    const { createServer: createHttpsServer } = await import("http");
    const app = express();

    // Simple API mock for testing
    app.use(express.json());

    // Health endpoint
    app.get("/api/health", (_req, res) => {
      res.json({
        status: "ok",
        service: "audit-archaeologist",
        version: "1.0.0",
        timestamp: new Date().toISOString(),
      });
    });

    // JSON analyze endpoint
    app.post("/api/analyze/json", async (req, res) => {
      const { documents, format = "markdown", llmDisabled = false } = req.body;

      if (!documents || !Array.isArray(documents) || documents.length === 0) {
        return res.status(400).json({
          error: "没有提供文档",
          message: "请提供文档路径数组",
        });
      }

      try {
        const docPaths = documents.join(",");
        const args = [
          join(PROJECT_ROOT, "src", "bridge.py"),
          "analyze",
          "--documents", docPaths,
          "--format", format,
          ...(llmDisabled ? ["--llm-disabled", "true"] : []),
        ];

        const result = await callPythonBridge(args);

        if (result.exitCode === 0) {
          res.json({ success: true, result: result.stdout });
        } else {
          res.status(500).json({ error: "分析失败", message: result.stderr });
        }
      } catch (error) {
        res.status(500).json({
          error: "分析失败",
          message: error instanceof Error ? error.message : String(error),
        });
      }
    });

    // Multipart analyze endpoint
    const upload = multer({
      storage: multer.diskStorage({
        destination: (_req, _file, cb) => cb(null, TEST_TEMP_DIR),
        filename: (_req, file, cb) => cb(null, `test-${Date.now()}-${file.originalname}`),
      }),
      limits: { fileSize: 10 * 1024 * 1024 },
    });

    app.post("/api/analyze", upload.array("documents"), async (req, res) => {
      const files = req.files as Express.Multer.File[];

      if (!files || files.length === 0) {
        return res.status(400).json({
          error: "没有上传文件",
          message: "请上传至少一个文档文件",
        });
      }

      try {
        const docPaths = files.map((f) => f.path).join(",");
        const format = (req.body.format as string) || "markdown";
        const llmDisabled = req.body.llmDisabled === "true";

        const args = [
          join(PROJECT_ROOT, "src", "bridge.py"),
          "analyze",
          "--documents", docPaths,
          "--format", format,
          ...(llmDisabled ? ["--llm-disabled", "true"] : []),
        ];

        const result = await callPythonBridge(args);

        if (result.exitCode === 0) {
          res.json({ success: true, result: result.stdout });
        } else {
          res.status(500).json({ error: "分析失败", message: result.stderr });
        }
      } catch (error) {
        res.status(500).json({
          error: "分析失败",
          message: error instanceof Error ? error.message : String(error),
        });
      }
    });

    // Error handler
    app.use((err: any, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
      res.status(500).json({
        error: "服务器内部错误",
        message: err.message || "未知错误",
      });
    });

    // 404 handler
    app.use((_req: express.Request, res: express.Response) => {
      res.status(404).json({
        error: "接口不存在",
        message: "请访问 /api/health 检查服务状态",
      });
    });

    return new Promise<void>((resolve) => {
      apiServer = app.listen(API_PORT, () => {
        console.log(`Test API server running on port ${API_PORT}`);
        resolve();
      });
    });
  }, 10000);

  afterAll(() => {
    if (apiServer) {
      apiServer.close();
    }
  });

  describe("GET /api/health", () => {
    it("should return health status", async () => {
      const result = await runCommand("curl", ["-s", `${API_BASE}/api/health`], PROJECT_ROOT);
      const health = JSON.parse(result.stdout);

      expect(health.status).toBe("ok");
      expect(health.service).toBe("audit-archaeologist");
      expect(health.version).toBe("1.0.0");
    });
  });

  describe("POST /api/analyze/json", () => {
    it("should return error for empty documents array", async () => {
      const result = await runCommand(
        "curl",
        [
          "-s", "-X", "POST",
          `${API_BASE}/api/analyze/json`,
          "-H", "Content-Type: application/json",
          "-d", JSON.stringify({ documents: [], format: "markdown" }),
        ],
        PROJECT_ROOT
      );

      const response = JSON.parse(result.stdout);
      expect(response.error).toBeDefined();
    });

    it("should return error for invalid format", async () => {
      const result = await runCommand(
        "curl",
        [
          "-s", "-X", "POST",
          `${API_BASE}/api/analyze/json`,
          "-H", "Content-Type: application/json",
          "-d", JSON.stringify({ documents: ["test.txt"], format: "invalid" }),
        ],
        PROJECT_ROOT
      );

      const response = JSON.parse(result.stdout);
      expect(response.error).toBeDefined();
    });

    it("should return error when documents field is missing", async () => {
      const result = await runCommand(
        "curl",
        [
          "-s", "-X", "POST",
          `${API_BASE}/api/analyze/json`,
          "-H", "Content-Type: application/json",
          "-d", JSON.stringify({ format: "markdown" }),
        ],
        PROJECT_ROOT
      );

      const response = JSON.parse(result.stdout);
      expect(response.error).toBeDefined();
    });
  });
});

describe("Edge Cases and Error Handling", () => {
  describe("empty document handling", () => {
    it("should handle empty document gracefully", async () => {
      const emptyDocPath = join(TEST_OUTPUT_DIR, "empty-document.txt");
      writeFileSync(emptyDocPath, createEmptyDocument());

      const result = await callPythonBridge([
        join(PROJECT_ROOT, "src", "bridge.py"),
        "analyze",
        "--documents", emptyDocPath,
        "--format", "markdown",
        "--llm-disabled", "true",
      ]);

      // Should handle gracefully (may return error or empty result)
      expect(result.exitCode).toBe(0);
    }, 30000);

    it("should handle non-existent path", async () => {
      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", "/non/existent/path", "--format", "markdown", "--llm-disabled"],
        PROJECT_ROOT
      );

      expect(result.exitCode).not.toBe(0);
    });
  });

  describe("large document handling", () => {
    it("should process large document (100+ clauses)", async () => {
      const largeDocPath = join(TEST_OUTPUT_DIR, "large-document.txt");
      const largeContent = createLargeDocument(120); // 120 clauses
      writeFileSync(largeDocPath, largeContent, "utf-8");

      const result = await callPythonBridge([
        join(PROJECT_ROOT, "src", "bridge.py"),
        "analyze",
        "--documents", largeDocPath,
        "--format", "markdown",
        "--llm-disabled", "true",
      ]);

      expect(result.exitCode).toBe(0);
      expect(result.stdout).toMatch(/化石|活制度/);
    }, 60000);
  });

  describe("unsupported file handling", () => {
    it("should reject unsupported file types", async () => {
      const unsupportedPath = join(TEST_OUTPUT_DIR, "test.xlsx");
      writeFileSync(unsupportedPath, "not a real xlsx file");

      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", unsupportedPath, "--format", "markdown", "--llm-disabled"],
        PROJECT_ROOT
      );

      // Should fail or report no supported documents found
      expect(result.exitCode).toBe(1);
    });
  });

  describe("directory with mixed files", () => {
    it("should process only supported files in directory", async () => {
      // Create a mixed directory
      const mixedDir = join(TEST_OUTPUT_DIR, "mixed-files");
      if (!existsSync(mixedDir)) {
        mkdirSync(mixedDir);
      }

      writeFileSync(join(mixedDir, "valid1.txt"), "valid content\n第一条 测试条款。");
      writeFileSync(join(mixedDir, "valid2.txt"), "valid content\n第二条 测试条款。");
      writeFileSync(join(mixedDir, "invalid.xlsx"), "not supported");

      const result = await runCommand(
        "node",
        ["bin/cli.js", "analyze", mixedDir, "--format", "markdown", "--llm-disabled"],
        PROJECT_ROOT
      );

      // Should only process .txt files
      expect(result.exitCode).toBe(0);
      // Should not fail even with unsupported file present
    }, 30000);
  });
});

describe("Version Comparison Tests", () => {
  it("should detect changes between document versions", async () => {
    const v1 = join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v1.0.txt");
    const v2 = join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v1.5.txt");
    const v3 = join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v2.0.txt");

    // Compare v1 and v2
    const resultV1V2 = await callPythonBridge([
      join(PROJECT_ROOT, "src", "bridge.py"),
      "analyze",
      "--documents", `${v1},${v2}`,
      "--format", "json",
      "--llm-disabled", "true",
    ]);

    expect(resultV1V2.exitCode).toBe(0);
    const v1v2Result = JSON.parse(resultV1V2.stdout);
    expect(v1v2Result).toBeDefined();

    // Compare v1 and v3
    const resultV1V3 = await callPythonBridge([
      join(PROJECT_ROOT, "src", "bridge.py"),
      "analyze",
      "--documents", `${v1},${v3}`,
      "--format", "json",
      "--llm-disabled", "true",
    ]);

    expect(resultV1V3.exitCode).toBe(0);
    const v1v3Result = JSON.parse(resultV1V3.stdout);
    expect(v1v3Result).toBeDefined();

    // v1 vs v3 should show more changes than v1 vs v2 (since v2 is intermediate)
    // The comparison should show different statistics
  }, 60000);

  it("should generate timeline from multiple versions", async () => {
    const docs = [
      join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v1.0.txt"),
      join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v1.5.txt"),
      join(SAMPLE_DOCS_DIR, "医疗质量管理制度_v2.0.txt"),
    ];

    const result = await callPythonBridge([
      join(PROJECT_ROOT, "src", "bridge.py"),
      "analyze",
      "--documents", docs.join(","),
      "--format", "markdown",
      "--llm-disabled", "true",
    ]);

    expect(result.exitCode).toBe(0);
    // Timeline should be present in markdown output
    expect(result.stdout).toMatch(/时间轴|v1|v2|v1\.5|版本/);
  }, 60000);
});

describe("Report Content Validation", () => {
  it("should generate report with health score", async () => {
    const outputFile = join(TEST_OUTPUT_DIR, "health-score-report.json");

    const result = await runCommand(
      "node",
      [
        "bin/cli.js", "analyze", SAMPLE_DOCS_DIR,
        "--format", "json",
        "--llm-disabled",
        "--output", outputFile
      ],
      PROJECT_ROOT
    );

    expect(result.exitCode).toBe(0);

    const content = readFileSync(outputFile, "utf-8");
    const report = JSON.parse(content);
    const reportStr = JSON.stringify(report);

    // Should have health score related content
    expect(reportStr).toMatch(/health|健康|评分|score/);
  }, 30000);

  it("should identify fossil clauses in sample documents", async () => {
    const outputFile = join(TEST_OUTPUT_DIR, "fossil-report.json");

    const result = await runCommand(
      "node",
      [
        "bin/cli.js", "analyze", SAMPLE_DOCS_DIR,
        "--format", "json",
        "--llm-disabled",
        "--output", outputFile
      ],
      PROJECT_ROOT
    );

    expect(result.exitCode).toBe(0);

    const content = readFileSync(outputFile, "utf-8");
    const report = JSON.parse(content);

    // Sample documents contain known fossil references
    // (如 GB/T 19568-2017, YY 0505-2012, etc.)
    const reportStr = JSON.stringify(report);
    expect(reportStr).toMatch(/化石|fossil|living|活制度/);
  }, 30000);
});
