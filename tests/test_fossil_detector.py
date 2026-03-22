"""Unit tests for fossil detector"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.fossil_detector import FossilDetector, FossilLevel
from src.document_parser import Document, DocumentSection


def test_detect_outdated_law_reference():
    """Test detection of outdated law references"""
    detector = FossilDetector()

    section = DocumentSection(
        title="Test",
        content="根据《医疗机构管理条例》(2008年版)和《医疗事故处理条例》(2002年版)的规定",
        clause_number="第一条",
        line_start=0,
        line_end=0,
    )

    analysis = detector.analyze_section(section)

    assert analysis.fossil_level in [
        FossilLevel.PARTIAL_FOSSIL,
        FossilLevel.COMPLETE_FOSSIL,
    ]
    assert analysis.fossil_score > 0.3
    assert len(analysis.reasons) > 0


def test_detect_outdated_standard_code():
    """Test detection of outdated standard codes"""
    detector = FossilDetector()

    section = DocumentSection(
        title="Test",
        content="医疗器械管理按照GB/T 19568-2017标准执行。",
        clause_number="第五条",
        line_start=0,
        line_end=0,
    )

    analysis = detector.analyze_section(section)

    assert analysis.fossil_level in [
        FossilLevel.QUESTIONABLE,
        FossilLevel.PARTIAL_FOSSIL,
        FossilLevel.COMPLETE_FOSSIL,
    ]
    assert any("GB/T 19568-2017" in r for r in analysis.reasons)


def test_living_clause():
    """Test that valid clauses are marked as living"""
    detector = FossilDetector()

    section = DocumentSection(
        title="Test",
        content="医务人员应当严格遵守医德医风规范，坚持以患者为中心的服务理念。",
        clause_number="第一条",
        line_start=0,
        line_end=0,
    )

    analysis = detector.analyze_section(section)

    assert analysis.fossil_level == FossilLevel.LIVING
    assert analysis.fossil_score < 0.3


def test_fossil_score_normalization():
    """Test that fossil score is normalized to 0-1 range"""
    detector = FossilDetector()

    # Clause with multiple fossil indicators
    section = DocumentSection(
        title="Test",
        content="根据《医疗机构管理条例》(2008年版)和《医疗事故处理条例》(2002年版)，"
               "按照GB/T 19568-2017和YY 0505-2012标准执行，原《医疗质量管理制度》(2015年版)同时废止。",
        clause_number="第一条",
        line_start=0,
        line_end=0,
    )

    analysis = detector.analyze_section(section)

    # Score should be normalized
    assert 0.0 <= analysis.fossil_score <= 1.0


def test_get_fossil_summary():
    """Test fossil summary statistics"""
    detector = FossilDetector()

    sections = [
        DocumentSection(
            title="Valid clause",
            content="医务人员应当严格遵守医德医风规范。",
            clause_number="第一条",
        ),
        DocumentSection(
            title="Outdated law",
            content="根据《医疗机构管理条例》(2008年版)的规定。",
            clause_number="第二条",
        ),
        DocumentSection(
            title="Outdated standard",
            content="按照GB/T 19568-2017标准执行。",
            clause_number="第三条",
        ),
    ]

    analyses = [detector.analyze_section(s) for s in sections]
    summary = detector.get_fossil_summary(analyses)

    assert summary["total_clauses"] == 3
    assert summary["health_score"] >= 0
    assert summary["health_score"] <= 100
