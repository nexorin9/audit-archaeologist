"""Report generator - generates archaeological analysis reports"""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from src.document_parser import Document
from src.fossil_detector import FossilAnalysis, FossilLevel
from src.timeline_builder import DocumentTimeline


@dataclass
class ExcavationSummary:
    """Summary of the archaeological excavation"""
    document_name: str
    total_clauses: int
    living_count: int
    fossil_count: int
    health_score: int
    analysis_date: str


class ReportGenerator:
    """Generates archaeological analysis reports in various formats"""

    def generate_markdown(
        self,
        documents: list[Document],
        fossil_analyses: dict[str, list[FossilAnalysis]],
        timeline: Optional[DocumentTimeline] = None,
    ) -> str:
        """Generate markdown format report"""
        lines = ["# 🔍 评审考古报告\n"]
        lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # Summary for each document
        for doc in documents:
            analyses = fossil_analyses.get(doc.filename, [])
            summary = self._get_summary(analyses)

            lines.append(f"---\n\n## 📄 {doc.filename}\n")
            lines.append(f"**制度健康度评分**: {summary.health_score}/100\n\n")
            lines.append(f"| 状态 | 数量 |\n")
            lines.append(f"|------|------|\n")
            lines.append(f"| 🌿 现行有效 | {summary.living_count} |\n")
            lines.append(f"| ❓ 存疑 | {summary.questionable_count} |\n")
            lines.append(f"| 🏛️ 部分化石 | {summary.partial_count} |\n")
            lines.append(f"| 💀 完全化石 | {summary.complete_count} |\n")
            lines.append("")

            # List fossil clauses (FossilInventory)
            fossils = [a for a in analyses if a.fossil_level != FossilLevel.LIVING]
            if fossils:
                lines.append("### 🏛️ 化石条款清单\n")
                for analysis in fossils:
                    level_emoji = {
                        FossilLevel.QUESTIONABLE: "❓",
                        FossilLevel.PARTIAL_FOSSIL: "🏛️",
                        FossilLevel.COMPLETE_FOSSIL: "💀",
                    }[analysis.fossil_level]
                    lines.append(f"**{level_emoji} {analysis.section.clause_number or '条款'}**")
                    lines.append(f"- 化石程度: {int(analysis.fossil_score * 100)}%")
                    if analysis.reasons:
                        lines.append(f"- 原因:")
                        for reason in analysis.reasons:
                            lines.append(f"  - {reason}")
                    if analysis.cited_refs:
                        lines.append(f"- 引用: {', '.join(analysis.cited_refs)}")
                    if analysis.cited_codes:
                        lines.append(f"- 标准号: {', '.join(analysis.cited_codes)}")
                    lines.append("")

            # List living clauses (LivingInventory)
            living = [a for a in analyses if a.fossil_level == FossilLevel.LIVING]
            if living:
                lines.append("### 🌿 活制度清单\n")
                for analysis in living:
                    lines.append(f"**🌿 {analysis.section.clause_number or '条款'}**")
                    if analysis.section.content:
                        preview = analysis.section.content[:80] + ("..." if len(analysis.section.content) > 80 else "")
                        lines.append(f"- {preview}")
                    lines.append("")

        # Add timeline if available
        if timeline and len(timeline.nodes) > 1:
            lines.append("---\n\n## 📅 制度演进时间轴\n")
            for i, node in enumerate(timeline.nodes):
                lines.append(f"### {node.version_label}")
                if node.date_extracted:
                    lines.append(f"📆 {node.date_extracted}")
                lines.append("")

                if node.changes_from_previous and i > 0:
                    summary = node.changes_from_previous.summary
                    lines.append(f"- 新增 {summary.added_count} 条 | 删除 {summary.deleted_count} 条 | 修改 {summary.modified_count} 条")
                    lines.append("")

        # Recommendations
        lines.append("---\n\n## 💡 改进建议\n")
        lines.append(self._generate_recommendations(fossil_analyses))

        return "\n".join(lines)

    def generate_json(
        self,
        documents: list[Document],
        fossil_analyses: dict[str, list[FossilAnalysis]],
        timeline: Optional[DocumentTimeline] = None,
    ) -> str:
        """Generate JSON format report"""
        report = {
            "generated_at": datetime.now().isoformat(),
            "documents": [],
        }

        for doc in documents:
            analyses = fossil_analyses.get(doc.filename, [])
            summary = self._get_summary(analyses)

            doc_report = {
                "filename": doc.filename,
                "health_score": summary.health_score,
                "summary": {
                    "total_clauses": summary.total,
                    "living": summary.living_count,
                    "questionable": summary.questionable_count,
                    "partial_fossil": summary.partial_count,
                    "complete_fossil": summary.complete_count,
                },
                "fossils": [],
            }

            for analysis in analyses:
                if analysis.fossil_level != FossilLevel.LIVING:
                    doc_report["fossils"].append({
                        "clause_number": analysis.section.clause_number,
                        "content_preview": analysis.section.content[:100],
                        "fossil_level": analysis.fossil_level.value,
                        "fossil_score": round(analysis.fossil_score, 2),
                        "reasons": analysis.reasons,
                        "cited_refs": analysis.cited_refs,
                        "cited_codes": analysis.cited_codes,
                    })

            report["documents"].append(doc_report)

        return json.dumps(report, ensure_ascii=False, indent=2)

    def generate_html(
        self,
        documents: list[Document],
        fossil_analyses: dict[str, list[FossilAnalysis]],
        timeline: Optional[DocumentTimeline] = None,
    ) -> str:
        """Generate HTML format report"""
        markdown = self.generate_markdown(documents, fossil_analyses, timeline)
        # Simple markdown to HTML conversion
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>评审考古报告</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; }}
        h1 {{ color: #1a5f7a; }}
        h2 {{ color: #2c7873; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f4f4f4; }}
        code {{ background: #f4f4f4; padding: 2px 6px; }}
        pre {{ background: #f4f4f4; padding: 15px; overflow-x: auto; }}
    </style>
</head>
<body>
    <pre>{self._escape_html(markdown)}</pre>
</body>
</html>
"""
        return html

    def _get_summary(self, analyses: list[FossilAnalysis]) -> "SummaryStats":
        living = sum(1 for a in analyses if a.fossil_level == FossilLevel.LIVING)
        questionable = sum(1 for a in analyses if a.fossil_level == FossilLevel.QUESTIONABLE)
        partial = sum(1 for a in analyses if a.fossil_level == FossilLevel.PARTIAL_FOSSIL)
        complete = sum(1 for a in analyses if a.fossil_level == FossilLevel.COMPLETE_FOSSIL)
        total = len(analyses)

        health_score = int((living / max(total, 1)) * 100) if total > 0 else 100

        return SummaryStats(
            total=total,
            living_count=living,
            questionable_count=questionable,
            partial_count=partial,
            complete_count=complete,
            health_score=health_score,
        )

    def _generate_recommendations(self, fossil_analyses: dict[str, list[FossilAnalysis]]) -> str:
        """Generate recommendations based on analysis"""
        recommendations = []

        total_fossils = sum(
            sum(1 for a in analyses if a.fossil_level != FossilLevel.LIVING)
            for analyses in fossil_analyses.values()
        )

        if total_fossils > 0:
            recommendations.append(f"1. 建议删除或更新 {total_fossils} 个化石条款，避免评审时被专家发现")

        has_outdated_codes = any(
            a.cited_codes
            for analyses in fossil_analyses.values()
            for a in analyses
            if a.fossil_level != FossilLevel.LIVING
        )
        if has_outdated_codes:
            recommendations.append("2. 建议全面检查制度文档中的标准号引用，确保使用最新版本")

        if total_fossils > 5:
            recommendations.append("3. 建议进行制度体系全面梳理，建立制度定期清理机制")

        if not recommendations:
            recommendations.append("✅ 制度文档状态良好，未发现明显化石条款")

        return "\n".join(recommendations) + "\n"

    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters"""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )


from dataclasses import dataclass


@dataclass
class SummaryStats:
    total: int
    living_count: int
    questionable_count: int
    partial_count: int
    complete_count: int
    health_score: int
