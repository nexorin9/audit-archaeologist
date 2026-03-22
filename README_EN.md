# Audit Archaeologist

> Textual archaeology analysis of hospital policy documents, identifying "fossilized policies" and "living policies," generating policy evolution timelines, and helping detect false inspection traces.

## Project Overview

During hospital accreditation reviews, experts not only check the latest policy documents but also review the historical evolution of policies. However, many hospitals have the following issues with their policy documents:

- **Fossilized Policies**: Content that is outdated and replaced by new policies, but remains undeleted, still sitting in folders
- **Version Conflicts**: The same matter has different regulations in new and old versions, which can easily be discovered
- **False Timestamps**: The creation date of policy documents does not match the content (backdating)
- **References to Abolished Standards**: Citations of long-abolished laws and standard numbers

`audit-archaeologist` uses textual archaeology methods to help hospitals discover these "time traps" in policy documents, enabling proactive cleanup before reviews to avoid being exposed by experts.

## Core Features

- **Document Parsing**: Supports Word (.docx), PDF, and TXT format policy documents
- **Version Comparison**: Identifies changes between multiple versions of the same policy
- **Fossil Identification**: Automatically identifies "fossil clauses" whose content has expired but not been deleted
- **Timeline Construction**: Generates a complete timeline of policy evolution
- **Archaeology Reports**: Outputs readable archaeology reports with health scores and improvement suggestions
- **LLM Enhancement**: Optional GPT-4/Claude analysis to improve identification accuracy

## Technical Architecture

- **CLI Interface**: Node.js/TypeScript implementation, supporting command-line analysis
- **Text Processing**: Python implementation for document parsing, text comparison, and fossil identification
- **LLM Analysis**: OpenAI GPT-4 / Anthropic Claude API (optional)

## Installation

### Environment Requirements

- Node.js >= 18.0.0
- Python >= 3.10
- npm or yarn

### Installation Steps

```bash
# Clone the project
git clone <repo-url>
cd audit-archaeologist

# Install Node.js dependencies
npm install

# Install Python dependencies (using virtual environment recommended)
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# or .venv\Scripts\activate  # Windows
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env and fill in API Key
```

## Usage

### Command Line Analysis

```bash
# Analyze a single document
npm run cli -- analyze ./data/sample_documents/medical_quality_management.docx

# Analyze an entire directory
npm run cli -- analyze ./data/sample_documents/

# Output JSON format
npm run cli -- analyze ./data/sample_documents/ --format json --output result.json

# Disable LLM (pure rule mode, suitable for no API Key)
npm run cli -- analyze ./data/sample_documents/ --llm-disabled

# Show detailed process
npm run cli -- analyze ./data/sample_documents/ --verbose
```

### API Service

```bash
# Start API service
npm run serve

# Send analysis request
curl -X POST http://localhost:3000/api/analyze \
  -F "file=@./data/sample_documents/medical_quality_management.docx"
```

## Output Example

```
🔍 Analyzing document...
✅ Analysis complete!

========================================
📜 Accreditation Archaeology Report
========================================

📊 Policy Health Score: 72/100

🏛️ Fossilized Policies:
  [1] Chapter 2, Article 3 - References abolished "Medical Quality Management Regulations" (2015 edition)
  [2] Chapter 5, Article 12 - Standard number GB/T 19568-2017 was abolished in 2023

🌿 Living Policies:
  [1] Chapter 1 General Provisions - Currently effective
  [2] Chapter 3 Personnel Management - Currently effective, consistent with new version

📅 Policy Evolution Timeline:
  2022-03-01 Medical Quality Management Policy v1.0
  2023-06-15 Medical Quality Management Policy v2.0 (+23 clauses, -5 clauses)
  2024-11-20 Medical Quality Management Policy v3.0 (current version)

💡 Improvement Suggestions:
  1. Recommend deleting or updating clauses that reference abolished standards
  2. Recommend adding 2024 policy revision records
```

## Configuration

| Config Item | Description | Default Value |
|------------|-------------|---------------|
| `OPENAI_API_KEY` | OpenAI API Key (optional) | - |
| `ANTHROPIC_API_KEY` | Anthropic API Key (optional) | - |
| `LLM_PROVIDER` | LLM provider | `openai` |
| `LLM_MODEL` | Model to use | `gpt-4` |
| `DATA_DIR` | Data directory | `./data` |
| `OUTPUT_DIR` | Output directory | `./data/output` |

## FAQ

**Q: Can I use it without an API Key?**
A: Yes. Use the `--llm-disabled` parameter to enable pure rule engine mode without an API Key.

**Q: What document formats are supported?**
A: Currently supports .docx, .pdf, and .txt formats.

**Q: How does the system identify if my policy is a "fossil"?**
A: The system detects whether clauses reference known abolished laws or standard numbers, and uses LLM for secondary confirmation.

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
