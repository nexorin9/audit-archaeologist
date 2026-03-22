"""Timeline builder - constructs document evolution timeline"""

import json
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.document_parser import Document
from src.version_comparator import VersionComparison, VersionComparator


@dataclass
class TimelineNode:
    """Represents a node in the timeline (one version of the document)"""
    document: Document
    version_label: str
    date_extracted: Optional[str] = None
    changes_from_previous: Optional[VersionComparison] = None


@dataclass
class TimelineEdge:
    """Represents an edge in the timeline (change from one version to next)"""
    from_version: str
    to_version: str
    changes: VersionComparison


@dataclass
class DocumentTimeline:
    """Complete timeline of a document"""
    document_name: str
    nodes: list[TimelineNode] = field(default_factory=list)
    edges: list[TimelineEdge] = field(default_factory=list)


class TimelineBuilder:
    """Builds evolution timelines from multiple document versions"""

    def __init__(self):
        self.comparator = VersionComparator()

    def build(self, documents: list[Document]) -> DocumentTimeline:
        """Build timeline from a list of document versions"""
        if not documents:
            return DocumentTimeline(document_name="")

        # Sort documents by version label or date
        sorted_docs = self._sort_documents(documents)

        # Extract document name (common prefix)
        doc_name = self._extract_common_name([d.filename for d in documents])

        timeline = DocumentTimeline(document_name=doc_name)
        prev_node = None

        for doc in sorted_docs:
            version_label = self._extract_version_label(doc.filename)

            # Extract date from document if possible
            date_str = self._extract_date(doc.content) or self._extract_date_from_filename(doc.filename)

            node = TimelineNode(
                document=doc,
                version_label=version_label,
                date_extracted=date_str,
            )

            # Compare with previous version if exists
            if prev_node:
                comparison = self.comparator.compare(prev_node.document, doc)
                node.changes_from_previous = comparison

                edge = TimelineEdge(
                    from_version=prev_node.version_label,
                    to_version=version_label,
                    changes=comparison,
                )
                timeline.edges.append(edge)

            timeline.nodes.append(node)
            prev_node = node

        return timeline

    def _sort_documents(self, documents: list[Document]) -> list[Document]:
        """Sort documents by version order"""
        def get_sort_key(doc: Document):
            label = self._extract_version_label(doc.filename)
            # Try to extract version number
            match = re.search(r'v?(\d+)', label.lower())
            if match:
                return int(match.group(1))
            # Try to extract date
            date_str = self._extract_date_from_filename(doc.filename)
            if date_str:
                try:
                    return datetime.strptime(date_str, "%Y-%m-%d").timestamp()
                except ValueError:
                    pass
            return 0

        return sorted(documents, key=get_sort_key)

    def _extract_version_label(self, filename: str) -> str:
        """Extract version label from filename"""
        # Try to find version pattern like v1.0, v2, version3, 2024版
        patterns = [
            r'[_\-]v(\d+(?:\.\d+)?)',
            r'[_\-]V(\d+(?:\.\d+)?)',
            r'[_\-]version[_\-]?(\d+)',
            r'[_\-](\d{4})版',
        ]

        for pattern in patterns:
            match = re.search(pattern, filename)
            if match:
                return f"v{match.group(1)}"

        # Use filename without extension as label
        return Path(filename).stem

    def _extract_date(self, content: str) -> Optional[str]:
        """Extract date from document content"""
        patterns = [
            r"(\d{4})年(\d{1,2})月(\d{1,2})日",
            r"(\d{4})-(\d{2})-(\d{2})",
        ]

        for pattern in patterns:
            match = re.search(pattern, content)
            if match:
                if "年" in pattern:
                    return f"{match.group(1)}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"
                else:
                    return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
        return None

    def _extract_date_from_filename(self, filename: str) -> Optional[str]:
        """Extract date from filename"""
        pattern = r'(\d{4})[_\-]?(\d{2})[_\-]?(\d{2})'
        match = re.search(pattern, filename)
        if match:
            return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
        return None

    def _extract_common_name(self, filenames: list[str]) -> str:
        """Extract common name from list of filenames"""
        if not filenames:
            return ""

        # Use version-stripping approach: extract base name from first file
        # This works because all versions of the same document share the same base name
        first_stem = Path(filenames[0]).stem
        base = self._strip_version_suffix(first_stem)
        return base if base else first_stem

    def _strip_version_suffix(self, name: str) -> str:
        """Remove version suffix from a filename stem"""
        patterns = [
            r'[_\-]v\d+(?:\.\d+)?',
            r'[_\-]V\d+(?:\.\d+)?',
            r'[_\-]version[_\-]?\d+',
            r'[_\-]\d{4}版',
        ]
        for pattern in patterns:
            match = re.search(pattern, name)
            if match:
                base = name[:match.start()]
                # Remove trailing separators
                base = re.sub(r'[_\-]+$', '', base)
                return base
        return name

    def to_markdown(self, timeline: DocumentTimeline) -> str:
        """Generate markdown representation of timeline"""
        lines = [f"# 📅 {timeline.document_name} 演进时间轴\n"]

        for i, node in enumerate(timeline.nodes):
            lines.append(f"## {node.version_label}")
            if node.date_extracted:
                lines.append(f"**日期**: {node.date_extracted}")
            lines.append("")

            if node.changes_from_previous and i > 0:
                summary = node.changes_from_previous.summary
                lines.append(f"- 📊 变更统计:")
                lines.append(f"  - ✅ 新增: {summary.added_count} 条")
                lines.append(f"  - ❌ 删除: {summary.deleted_count} 条")
                lines.append(f"  - 🔄 修改: {summary.modified_count} 条")
                lines.append("")

                # Show some modified clauses
                modified = [c for c in node.changes_from_previous.changes if c.change_type.value == "modified"]
                if modified:
                    lines.append("**主要变更:**")
                    for change in modified[:3]:
                        lines.append(f"- {change.clause_number}: 条款内容有修改")
                    lines.append("")
            else:
                lines.append("- 📌 初始版本")
                lines.append("")

        return "\n".join(lines)


class VersionGrouper:
    """Groups multiple version documents by their base name"""

    def __init__(self):
        self.builder = TimelineBuilder()

    def group(self, documents: list[Document]) -> dict[str, list[Document]]:
        """
        Group documents by their base name (excluding version suffix).
        Returns a dict mapping base_name -> list of document versions.
        """
        groups: dict[str, list[Document]] = {}

        for doc in documents:
            base_name = self._extract_base_name(doc.filename)
            if base_name not in groups:
                groups[base_name] = []
            groups[base_name].append(doc)

        # Sort each group by version order
        for base_name in groups:
            groups[base_name] = self.builder._sort_documents(groups[base_name])

        return groups

    def _extract_base_name(self, filename: str) -> str:
        """Extract base name by removing version suffix"""
        # Process the stem (without extension) for version stripping
        stem = Path(filename).stem

        # Try to find and remove version pattern from stem
        patterns = [
            r'[_\-]v\d+(?:\.\d+)?',
            r'[_\-]V\d+(?:\.\d+)?',
            r'[_\-]version[_\-]?\d+',
            r'[_\-]\d{4}版',
        ]

        base = stem
        for pattern in patterns:
            match = re.search(pattern, base)
            if match:
                base = base[:match.start()]
                # Remove trailing separators
                base = re.sub(r'[_\-]+$', '', base)
                return base

        # No version pattern found, return stem
        return stem

    def get_timelines(self, documents: list[Document]) -> list[DocumentTimeline]:
        """Build timelines for all grouped document versions"""
        groups = self.group(documents)
        timelines = []

        for base_name, docs in groups.items():
            if len(docs) >= 2:
                timeline = self.builder.build(docs)
                timelines.append(timeline)

        return timelines


class TimelineSerializer:
    """Serializes timeline to JSON format"""

    def to_json(self, timeline: DocumentTimeline) -> str:
        """Serialize timeline to JSON string"""
        data = self._timeline_to_dict(timeline)
        return json.dumps(data, ensure_ascii=False, indent=2)

    def to_dict(self, timeline: DocumentTimeline) -> dict:
        """Convert timeline to dictionary"""
        return self._timeline_to_dict(timeline)

    def _timeline_to_dict(self, timeline: DocumentTimeline) -> dict:
        """Convert DocumentTimeline to serializable dict"""
        return {
            "document_name": timeline.document_name,
            "node_count": len(timeline.nodes),
            "edge_count": len(timeline.edges),
            "nodes": [self._node_to_dict(node) for node in timeline.nodes],
            "edges": [self._edge_to_dict(edge) for edge in timeline.edges],
        }

    def _node_to_dict(self, node: TimelineNode) -> dict:
        """Convert TimelineNode to dict"""
        result = {
            "version_label": node.version_label,
            "filename": node.document.filename,
            "date_extracted": node.date_extracted,
            "clause_count": len(node.document.sections),
            "content_preview": node.document.content[:200] if node.document.content else "",
        }

        if node.changes_from_previous:
            result["changes"] = {
                "overall_similarity": round(node.changes_from_previous.overall_similarity, 3),
                "summary": node.changes_from_previous.summary.to_dict(),
                "changed_clauses": [
                    {
                        "clause_number": c.clause_number,
                        "change_type": c.change_type.value,
                        "similarity": round(c.similarity, 2),
                    }
                    for c in node.changes_from_previous.changes
                ],
            }

        return result

    def _edge_to_dict(self, edge: TimelineEdge) -> dict:
        """Convert TimelineEdge to dict"""
        return {
            "from_version": edge.from_version,
            "to_version": edge.to_version,
            "overall_similarity": round(edge.changes.overall_similarity, 3),
            "summary": edge.changes.summary.to_dict(),
        }

    def save_to_file(self, timeline: DocumentTimeline, output_path: str) -> None:
        """Save timeline JSON to file"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(self.to_json(timeline))
