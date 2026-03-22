# Audit Archaeologist（评审考古学家）

> 对医院制度文档进行文本考古分析，识别"化石制度"和"活制度"，生成制度演进时间轴，帮助发现虚假迎检痕迹。

## 项目简介

医院等级评审时，专家除了检查最新的制度文件，还会审查制度的历史演变。但很多医院的制度文档存在以下问题：

- **化石制度**：内容已过时、被新制度替代，但未被删除，依然躺在文件夹里
- **版本矛盾**：同一事项在新旧版本中有不同规定，容易被发现
- **虚假时间戳**：制度文档的创建时间与内容不匹配（倒填日期）
- **引用废止标准**：引用了早已废止的法规、标准号

`audit-archaeologist` 通过文本考古的方法，帮助医院发现这些制度文档中的"时间陷阱"，在评审前主动清理，避免被专家识破。

## 核心功能

- **文档解析**：支持 Word(.docx)、PDF、TXT 格式的制度文档
- **版本对比**：识别同一制度的多个版本之间的变更点
- **化石识别**：自动识别内容已失效但未被删除的"化石条款"
- **时间轴构建**：生成制度演进的完整时间轴
- **考古报告**：输出可读的考古报告，包含健康度评分和改进建议
- **LLM 增强**：可选 GPT-4/Claude 分析，提升识别准确率

## 技术架构

- **CLI 界面**：Node.js/TypeScript 实现，支持命令行分析
- **文本处理**：Python 实现文档解析、文本对比、化石识别
- **LLM 分析**：OpenAI GPT-4 / Anthropic Claude API（可选）

## 安装

### 环境要求

- Node.js >= 18.0.0
- Python >= 3.10
- npm 或 yarn

### 安装步骤

```bash
# 克隆项目
git clone <repo-url>
cd audit-archaeologist

# 安装 Node.js 依赖
npm install

# 安装 Python 依赖（建议使用虚拟环境）
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# 或 .venv\Scripts\activate  # Windows
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入 API Key
```

## 使用方法

### 命令行分析

```bash
# 分析单个文档
npm run cli -- analyze ./data/sample_documents/medical_quality_management.docx

# 分析整个目录
npm run cli -- analyze ./data/sample_documents/

# 输出 JSON 格式
npm run cli -- analyze ./data/sample_documents/ --format json --output result.json

# 禁用 LLM（纯规则模式，适合无 API Key）
npm run cli -- analyze ./data/sample_documents/ --llm-disabled

# 显示详细过程
npm run cli -- analyze ./data/sample_documents/ --verbose
```

### API 服务

```bash
# 启动 API 服务
npm run serve

# 发送分析请求
curl -X POST http://localhost:3000/api/analyze \
  -F "file=@./data/sample_documents/medical_quality_management.docx"
```

## 输出示例

```
🔍 正在分析文档...
✅ 分析完成！

========================================
📜 评审考古报告
========================================

📊 制度健康度评分: 72/100

🏛️ 化石制度清单:
  [1] 第二章第三条 - 引用已废止的《医疗质量管理条例》(2015版)
  [2] 第五章第十二条 - 标准号 GB/T 19568-2017 已于2023年废止

🌿 活制度清单:
  [1] 第一章总则 - 现行有效
  [2] 第三章人员管理 - 现行有效，与新版保持一致

📅 制度演进时间轴:
  2022-03-01 医疗质量管理制度 v1.0
  2023-06-15 医疗质量管理制度 v2.0 (+23条款, -5条款)
  2024-11-20 医疗质量管理制度 v3.0 (现行版)

💡 改进建议:
  1. 建议删除或更新引用已废止标准的条款
  2. 建议补充 2024 年度制度修订记录
```

## 配置

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `OPENAI_API_KEY` | OpenAI API Key（可选） | - |
| `ANTHROPIC_API_KEY` | Anthropic API Key（可选） | - |
| `LLM_PROVIDER` | LLM 提供商 | `openai` |
| `LLM_MODEL` | 使用的模型 | `gpt-4` |
| `DATA_DIR` | 数据目录 | `./data` |
| `OUTPUT_DIR` | 输出目录 | `./data/output` |

## 常见问题

**Q: 没有 API Key 还能用吗？**
A: 可以。使用 `--llm-disabled` 参数即可启用纯规则引擎模式，无需 API Key。

**Q: 支持哪些文档格式？**
A: 目前支持 .docx、.pdf、.txt 格式。

**Q: 如何识别自己的制度是不是"化石"？**
A: 系统会检测条款中是否引用了已知废止的法规、标准号，并结合 LLM 进行二次确认。

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
