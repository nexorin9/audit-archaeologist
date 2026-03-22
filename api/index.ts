import express, { Request, Response, NextFunction } from "express";
import multer, { FileFilterCallback } from "multer";
import { spawn } from "child_process";
import { writeFileSync, mkdirSync, existsSync, rmSync, readFileSync } from "fs";
import { join, dirname, extname } from "path";
import { fileURLToPath } from "url";
import { randomUUID } from "crypto";

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = join(__dirname, "..");

const app = express();
const PORT = process.env.PORT || 3000;

// Allowed file types
const ALLOWED_EXTENSIONS = [".docx", ".pdf", ".txt", ".doc"];
const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10MB per file
const MAX_FILES = 20;

// Configure multer for file uploads
const storage = multer.diskStorage({
  destination: (_req, _file, cb) => {
    const tempDir = join(PROJECT_ROOT, "data", "temp");
    if (!existsSync(tempDir)) {
      mkdirSync(tempDir, { recursive: true });
    }
    cb(null, tempDir);
  },
  filename: (_req, file, cb) => {
    const uniqueName = `${randomUUID()}-${file.originalname}`;
    cb(null, uniqueName);
  },
});

// File filter to validate file types
const fileFilter = (
  _req: Request,
  file: Express.Multer.File,
  cb: FileFilterCallback
) => {
  const ext = extname(file.originalname).toLowerCase();
  if (ALLOWED_EXTENSIONS.includes(ext)) {
    cb(null, true);
  } else {
    cb(
      new Error(
        `不支持的文件类型: ${ext}。支持的类型: ${ALLOWED_EXTENSIONS.join(", ")}`
      )
    );
  }
};

// Create multer upload instance with limits
const upload = multer({
  storage,
  fileFilter,
  limits: {
    fileSize: MAX_FILE_SIZE,
    files: MAX_FILES,
  },
});

// Middleware
app.use(express.json({ limit: "50mb" }));
app.use(express.urlencoded({ extended: true }));

// Health check endpoint
app.get("/api/health", (_req: Request, res: Response) => {
  res.json({
    status: "ok",
    service: "audit-archaeologist",
    version: "1.0.0",
    timestamp: new Date().toISOString(),
  });
});

// Multipart file upload endpoint
app.post(
  "/api/analyze",
  upload.array("documents", MAX_FILES),
  async (req: Request, res: Response) => {
    const files = req.files as Express.Multer.File[];

    // Validate files were uploaded
    if (!files || files.length === 0) {
      return res.status(400).json({
        error: "没有上传文件",
        message: "请上传至少一个文档文件（.docx, .pdf, .txt）",
      });
    }

    // Get format option (default: markdown)
    const format = (req.body.format as string) || "markdown";
    if (!["json", "markdown", "html"].includes(format)) {
      return res.status(400).json({
        error: "无效的输出格式",
        message: "支持的格式: json, markdown, html",
      });
    }

    // Get LLM disabled option
    const llmDisabled = req.body.llmDisabled === "true" || req.body.llmDisabled === true;

    // Collect file paths
    const docPaths = files.map((f) => f.path);
    const tempDir = join(PROJECT_ROOT, "data", "temp");

    try {
      // Call Python bridge for analysis
      const result = await callPythonBridge({
        command: "analyze",
        documents: docPaths.join(","),
        format,
        llmDisabled,
      });

      // Return successful result
      res.json({
        success: true,
        result,
        files: files.map((f) => ({
          filename: f.originalname,
          size: f.size,
          path: f.filename,
        })),
      });
    } catch (error) {
      console.error("Analysis error:", error);
      res.status(500).json({
        error: "分析失败",
        message: error instanceof Error ? error.message : String(error),
      });
    } finally {
      // Clean up uploaded files
      for (const file of files) {
        try {
          if (existsSync(file.path)) {
            rmSync(file.path, { recursive: true, force: true });
          }
        } catch {
          // Ignore cleanup errors
        }
      }
    }
    return;
  }
);

// JSON body analyze endpoint (alternative to multipart)
app.post("/api/analyze/json", async (req: Request, res: Response) => {
  const {
    documents,
    format = "markdown",
    llmDisabled = false,
  } = req.body as {
    documents: string[];
    format?: "json" | "markdown" | "html";
    llmDisabled?: boolean;
  };

  if (!documents || !Array.isArray(documents) || documents.length === 0) {
    return res.status(400).json({
      error: "没有提供文档",
      message: "请提供文档路径数组",
    });
  }

  if (!["json", "markdown", "html"].includes(format)) {
    return res.status(400).json({
      error: "无效的输出格式",
      message: "支持的格式: json, markdown, html",
    });
  }

  // Verify all documents exist
  for (const docPath of documents) {
    if (!existsSync(docPath)) {
      return res.status(400).json({
        error: "文档不存在",
        message: `找不到文件: ${docPath}`,
      });
    }
  }

  try {
    const result = await callPythonBridge({
      command: "analyze",
      documents: documents.join(","),
      format,
      llmDisabled,
    });

    res.json({
      success: true,
      result,
    });
  } catch (error) {
    console.error("Analysis error:", error);
    res.status(500).json({
      error: "分析失败",
      message: error instanceof Error ? error.message : String(error),
    });
  }
  return;
});

// Multer error handler
app.use((err: any, _req: Request, res: Response, _next: NextFunction) => {
  if (err instanceof multer.MulterError) {
    if (err.code === "LIMIT_FILE_SIZE") {
      return res.status(400).json({
        error: "文件过大",
        message: `每个文件大小不能超过 ${MAX_FILE_SIZE / 1024 / 1024}MB`,
      });
    }
    if (err.code === "LIMIT_FILE_COUNT") {
      return res.status(400).json({
        error: "文件数量过多",
        message: `最多只能上传 ${MAX_FILES} 个文件`,
      });
    }
    return res.status(400).json({
      error: "上传错误",
      message: err.message,
    });
  }

  if (err.message && err.message.includes("不支持的文件类型")) {
    return res.status(400).json({
      error: "不支持的文件类型",
      message: err.message,
    });
  }

  console.error("Unhandled error:", err);
  res.status(500).json({
    error: "服务器内部错误",
    message: err.message || "未知错误",
  });
  return;
});

// 404 handler
app.use((_req: Request, res: Response) => {
  res.status(404).json({
    error: "接口不存在",
    message: "请访问 /api/health 检查服务状态",
  });
});

// Call Python bridge for analysis
function callPythonBridge(params: {
  command: string;
  documents: string;
  format: string;
  llmDisabled: boolean;
}): Promise<string> {
  return new Promise((resolve, reject) => {
    const args = [
      join(PROJECT_ROOT, "src", "bridge.py"),
      params.command,
      "--documents",
      params.documents,
      "--format",
      params.format,
      ...(params.llmDisabled ? ["--llm-disabled", "true"] : []),
    ];

    const pythonProcess = spawn("python", args, {
      cwd: PROJECT_ROOT,
    });

    let stdout = "";
    let stderr = "";

    pythonProcess.stdout?.on("data", (data) => {
      stdout += data.toString();
    });

    pythonProcess.stderr?.on("data", (data) => {
      stderr += data.toString();
    });

    pythonProcess.on("close", (code) => {
      if (code === 0) {
        resolve(stdout);
      } else {
        reject(new Error(stderr || `Python process exited with code ${code}`));
      }
    });

    pythonProcess.on("error", (error) => {
      reject(error);
    });
  });
}

// Start server
const server = app.listen(PORT, () => {
  console.log(`🔍 Audit Archaeologist API running on http://localhost:${PORT}`);
  console.log(`📋 Health check: http://localhost:${PORT}/api/health`);
  console.log(`📤 Upload endpoint: POST http://localhost:${PORT}/api/analyze`);
  console.log(`📥 JSON endpoint: POST http://localhost:${PORT}/api/analyze/json`);
});

// Graceful shutdown
process.on("SIGTERM", () => {
  console.log("Shutting down gracefully...");
  server.close(() => {
    process.exit(0);
  });
});

process.on("SIGINT", () => {
  console.log("Shutting down gracefully...");
  server.close(() => {
    process.exit(0);
  });
});

export default app;
