#!/usr/bin/env python3
"""
Bridge script - CLI interface for Python backend
Called by Node.js CLI to perform document analysis
"""

import argparse
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.document_parser import DocumentFactory
from src.fossil_detector import FossilDetector
from src.timeline_builder import TimelineBuilder
from src.report_generator import ReportGenerator
from src.config import config


def main():
    parser = argparse.ArgumentParser(description="Audit Archaeologist - Document Analysis Bridge")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Analyze command
    analyze_parser = subparsers.add_parser("analyze", help="Analyze documents")
    analyze_parser.add_argument("--documents", required=True, help="Comma-separated list of document paths")
    analyze_parser.add_argument("--format", choices=["json", "markdown", "html"], default="markdown", help="Output format")
    analyze_parser.add_argument("--output", help="Output file path")
    analyze_parser.add_argument("--llm-disabled", default="false", help="Disable LLM")

    args = parser.parse_args()

    if args.command == "analyze":
        result = analyze_documents(args.documents, args.format, args.llm_disabled == "true")
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(result)
        else:
            print(result)
    else:
        parser.print_help()
        sys.exit(1)


def analyze_documents(documents_str: str, output_format: str = "markdown", llm_disabled: bool = False) -> str:
    """Analyze documents and return report"""
    # Parse document paths
    doc_paths = [Path(p.strip()) for p in documents_str.split(",") if p.strip()]

    if not doc_paths:
        return "Error: No documents found"

    # Filter to supported formats
    supported_exts = {".docx", ".pdf", ".txt"}
    doc_paths = [p for p in doc_paths if p.suffix.lower() in supported_exts]

    if not doc_paths:
        return "Error: No supported documents found (.docx, .pdf, .txt)"

    # Parse documents
    documents = []
    for path in doc_paths:
        try:
            doc = DocumentFactory.parse(path)
            documents.append(doc)
        except Exception as e:
            print(f"Warning: Failed to parse {path}: {e}", file=sys.stderr)

    if not documents:
        return "Error: No documents could be parsed"

    # Analyze documents for fossils
    detector = FossilDetector()
    fossil_analyses = {}

    for doc in documents:
        analyses = detector.analyze_document(doc)
        fossil_analyses[doc.filename] = analyses

    # Try to build timeline if multiple versions detected
    timeline = None
    timeline_builder = TimelineBuilder()
    try:
        timeline = timeline_builder.build(documents)
    except Exception:
        pass

    # Generate report
    generator = ReportGenerator()

    if output_format == "json":
        return generator.generate_json(documents, fossil_analyses, timeline)
    elif output_format == "html":
        return generator.generate_html(documents, fossil_analyses, timeline)
    else:
        return generator.generate_markdown(documents, fossil_analyses, timeline)


if __name__ == "__main__":
    main()
