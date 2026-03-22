"""Tests for report_generator module"""

import json
import pytest
from src.report_generator import ReportGenerator, SummaryStats
from src.document_parser import Document, DocumentSection
from src.fossil_detector import FossilAnalysis, FossilLevel


def _make_doc(filename: str = "test.txt", sections: list[DocumentSection] = None) -> Document:
    if sections is None:
        sections = [DocumentSection(title="条款1", content="测试内容", clause_number="1.1", line_start=1, line_end=1)]
    return Document(path="/test", filename=filename, content="test content", sections=sections, metadata={})


def _make_analysis(clause_number: str, content: str, level: FossilLevel, score: float, reasons: list[str] = None, refs: list[str] = None, codes: list[str] = None) -> FossilAnalysis:
    section = DocumentSection(title=clause_number, content=content, clause_number=clause_number, line_start=1, line_end=1)
    return FossilAnalysis(
        section=section,
        fossil_score=score,
        fossil_level=level,
        reasons=reasons or [],
        cited_refs=refs or [],
        cited_codes=codes or [],
    )


def test_generate_markdown_with_fossils():
    """Test markdown report contains fossil clauses"""
    doc = _make_doc("制度.txt", [
        DocumentSection(title="第一条", content="现行条款内容", clause_number="第一条", line_start=1, line_end=1),
        DocumentSection(title="第二条", content="引用已废止的旧法规", clause_number="第二条", line_start=2, line_end=2),
    ])
    analyses = {
        "制度.txt": [
            _make_analysis("第一条", "现行条款内容", FossilLevel.LIVING, 0.0),
            _make_analysis("第二条", "引用已废止的旧法规", FossilLevel.COMPLETE_FOSSIL, 0.85, reasons=["引用已废止法规"], refs=["旧法规"]),
        ]
    }
    rg = ReportGenerator()
    md = rg.generate_markdown([doc], analyses)
    assert "评审考古报告" in md
    assert "化石条款清单" in md
    assert "第二条" in md
    assert "旧法规" in md
    assert "85%" in md


def test_generate_markdown_with_living_inventory():
    """Test markdown report contains living clause inventory"""
    doc = _make_doc("制度.txt", [
        DocumentSection(title="第一条", content="现行有效条款", clause_number="第一条", line_start=1, line_end=1),
    ])
    analyses = {
        "制度.txt": [
            _make_analysis("第一条", "现行有效条款", FossilLevel.LIVING, 0.0),
        ]
    }
    rg = ReportGenerator()
    md = rg.generate_markdown([doc], analyses)
    assert "活制度清单" in md
    assert "第一条" in md
    assert "现行有效条款" in md


def test_generate_markdown_health_score():
    """Test health score calculation in markdown"""
    doc = _make_doc("test.txt", [
        DocumentSection(title="条1", content="c1", clause_number="1.1", line_start=1, line_end=1),
        DocumentSection(title="条2", content="c2", clause_number="1.2", line_start=2, line_end=2),
    ])
    analyses = {
        "test.txt": [
            _make_analysis("1.1", "c1", FossilLevel.LIVING, 0.0),
            _make_analysis("1.2", "c2", FossilLevel.COMPLETE_FOSSIL, 1.0),
        ]
    }
    rg = ReportGenerator()
    md = rg.generate_markdown([doc], analyses)
    assert "50/100" in md  # 1 living out of 2 = 50%


def test_generate_json_format():
    """Test JSON report format"""
    doc = _make_doc("制度.txt", [
        DocumentSection(title="第一条", content="内容A", clause_number="1.1", line_start=1, line_end=1),
    ])
    analyses = {
        "制度.txt": [
            _make_analysis("1.1", "内容A", FossilLevel.LIVING, 0.0),
        ]
    }
    rg = ReportGenerator()
    json_str = rg.generate_json([doc], analyses)
    data = json.loads(json_str)
    assert "generated_at" in data
    assert "documents" in data
    assert data["documents"][0]["filename"] == "制度.txt"
    assert data["documents"][0]["health_score"] == 100


def test_generate_json_contains_fossils():
    """Test JSON report includes fossil clauses"""
    doc = _make_doc("制度.txt", [
        DocumentSection(title="第一条", content="失效内容", clause_number="1.1", line_start=1, line_end=1),
    ])
    analyses = {
        "制度.txt": [
            _make_analysis("1.1", "失效内容", FossilLevel.PARTIAL_FOSSIL, 0.5, reasons=["过时"], refs=["旧规"], codes=["GB/T 1234"]),
        ]
    }
    rg = ReportGenerator()
    json_str = rg.generate_json([doc], analyses)
    data = json.loads(json_str)
    fossils = data["documents"][0]["fossils"]
    assert len(fossils) == 1
    assert fossils[0]["clause_number"] == "1.1"
    assert fossils[0]["fossil_level"] == "partial_fossil"
    assert fossils[0]["reasons"] == ["过时"]


def test_generate_html_format():
    """Test HTML report format"""
    doc = _make_doc()
    analyses = {"test.txt": [_make_analysis("1.1", "c", FossilLevel.LIVING, 0.0)]}
    rg = ReportGenerator()
    html = rg.generate_html([doc], analyses)
    assert "<html>" in html
    assert "评审考古报告" in html
    assert "test.txt" in html


def test_summary_stats_calculation():
    """Test SummaryStats health score calculation"""
    doc = _make_doc()
    analyses = {
        "test.txt": [
            _make_analysis("1.1", "c1", FossilLevel.LIVING, 0.0),
            _make_analysis("1.2", "c2", FossilLevel.LIVING, 0.0),
            _make_analysis("1.3", "c3", FossilLevel.QUESTIONABLE, 0.3),
            _make_analysis("1.4", "c4", FossilLevel.COMPLETE_FOSSIL, 0.9),
        ]
    }
    rg = ReportGenerator()
    summary = rg._get_summary(analyses["test.txt"])
    assert summary.total == 4
    assert summary.living_count == 2
    assert summary.questionable_count == 1
    assert summary.complete_count == 1
    assert summary.health_score == 50  # 2/4 = 50%


def test_recommendations_with_fossils():
    """Test recommendations generation when fossils exist"""
    doc = _make_doc()
    analyses = {
        "test.txt": [
            _make_analysis("1.1", "c1", FossilLevel.LIVING, 0.0),
            _make_analysis("1.2", "c2", FossilLevel.COMPLETE_FOSSIL, 0.9, codes=["GB/T 1234"]),
            _make_analysis("1.3", "c3", FossilLevel.COMPLETE_FOSSIL, 0.9),
            _make_analysis("1.4", "c4", FossilLevel.COMPLETE_FOSSIL, 0.9),
            _make_analysis("1.5", "c5", FossilLevel.PARTIAL_FOSSIL, 0.6),
            _make_analysis("1.6", "c6", FossilLevel.PARTIAL_FOSSIL, 0.6),
        ]
    }
    rg = ReportGenerator()
    rec = rg._generate_recommendations(analyses)
    assert "删除或更新" in rec
    assert "化石条款" in rec


def test_recommendations_clean():
    """Test recommendations when no fossils"""
    doc = _make_doc()
    analyses = {
        "test.txt": [
            _make_analysis("1.1", "c1", FossilLevel.LIVING, 0.0),
            _make_analysis("1.2", "c2", FossilLevel.LIVING, 0.0),
        ]
    }
    rg = ReportGenerator()
    rec = rg._generate_recommendations(analyses)
    assert "状态良好" in rec


def test_html_escape():
    """Test HTML special character escaping in content"""
    doc = _make_doc("test.txt", [
        DocumentSection(title="标题", content="XSS <test> and \"quotes\"", clause_number="1.1", line_start=1, line_end=1),
    ])
    analyses = {
        "test.txt": [
            _make_analysis("1.1", "XSS <test> and \"quotes\"", FossilLevel.LIVING, 0.0),
        ]
    }
    rg = ReportGenerator()
    html = rg.generate_html([doc], analyses)
    # Content is escaped in the <pre> block
    assert "&lt;test&gt;" in html
    assert "&quot;quotes&quot;" in html


def test_multiple_documents():
    """Test report with multiple documents"""
    doc1 = _make_doc("制度A.txt", [DocumentSection(title="条1", content="c1", clause_number="1.1", line_start=1, line_end=1)])
    doc2 = _make_doc("制度B.txt", [DocumentSection(title="条1", content="c1", clause_number="1.1", line_start=1, line_end=1)])
    analyses = {
        "制度A.txt": [_make_analysis("1.1", "c1", FossilLevel.LIVING, 0.0)],
        "制度B.txt": [_make_analysis("1.1", "c1", FossilLevel.COMPLETE_FOSSIL, 0.9)],
    }
    rg = ReportGenerator()
    md = rg.generate_markdown([doc1, doc2], analyses)
    assert "制度A.txt" in md
    assert "制度B.txt" in md
    assert "100/100" in md  # doc1: all living
    assert "0/100" in md    # doc2: all fossil