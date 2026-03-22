"""Unit tests for text preprocessor"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.text_preprocessor import TextPreprocessor, Citation, ClauseExtractor, CitationParser


def test_chinese_segmentation():
    """Test Chinese word segmentation"""
    preprocessor = TextPreprocessor()

    text = "医疗质量管理是医院管理的重要组成部分。"
    words = preprocessor.segment(text)

    assert len(words) > 0
    assert "医疗" in words or "医疗质量" in words


def test_extract_citations():
    """Test citation extraction"""
    preprocessor = TextPreprocessor()

    text = "根据《医疗机构管理条例》和《医疗事故处理条例》的规定，结合GB/T 19568-2017标准执行。"

    citations = preprocessor.extract_citations(text)

    ref_names = [c.ref_name for c in citations]
    assert any("医疗机构管理条例" in r for r in ref_names)
    assert any("医疗事故处理条例" in r for r in ref_names)


def test_extract_standard_codes():
    """Test standard code extraction"""
    preprocessor = TextPreprocessor()

    text = "按照GB/T 19568-2017和YY/T 0505-2012标准执行"

    codes = preprocessor.extract_standard_codes(text)

    assert len(codes) >= 1
    assert any("GB/T" in c.upper() for c in codes)


def test_extract_dates():
    """Test date extraction"""
    preprocessor = TextPreprocessor()

    text = "本制度自2017年6月1日起执行，至2024年12月31日废止。"

    dates = preprocessor.extract_dates(text)

    assert len(dates) >= 1
    assert any("2017" in d for d in dates)


def test_normalize_text():
    """Test text normalization"""
    preprocessor = TextPreprocessor()

    text = "这是  文本   ，包含  多个   空格 和——破折号。"
    normalized = preprocessor.normalize_text(text)

    assert "  " not in normalized
    assert "———" not in normalized


def test_classify_ref_type():
    """Test reference type classification"""
    parser = CitationParser()

    assert parser._classify_ref_type("医疗机构管理条例") == "law"
    assert parser._classify_ref_type("医疗质量管理标准") == "standard"
    assert parser._classify_ref_type("临床诊疗指南") == "guideline"
    assert parser._classify_ref_type("关于加强医疗质量的通知") == "regulation"


# ============ ClauseExtractor Tests ============


def test_clause_extractor_chinese_chapter():
    """Test extraction of Chinese chapter format (第一章)"""
    extractor = ClauseExtractor()
    text = "第一章 总则\n第一条 为了加强医疗质量管理，制定本制度。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 2
    assert clauses[0].clause_type == "chapter"
    assert clauses[0].clause_number == "第一章"


def test_clause_extractor_chinese_article():
    """Test extraction of Chinese article format (第一条)"""
    extractor = ClauseExtractor()
    text = "第一条 为了加强医疗质量管理。\n第二条 为了规范医疗行为。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 2
    assert clauses[0].clause_type == "article"
    assert clauses[0].clause_number == "第一条"
    assert clauses[1].clause_number == "第二条"


def test_clause_extractor_numeric_dotted():
    """Test extraction of numeric dotted format (1.2.3)"""
    extractor = ClauseExtractor()
    text = "1.2.3 医疗器械采购应当遵循公开、公平、公正原则。\n1.2.4 医疗器械验收应当严格按照标准执行。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 2
    assert clauses[0].clause_type == "section"
    assert clauses[0].clause_number == "1.2.3"


def test_clause_extractor_numeric_dotted_two_level():
    """Test extraction of two-level dotted format (1.2)"""
    extractor = ClauseExtractor()
    text = "3.1 医疗质量评价应当客观公正。\n3.2 医疗质量改进应当持续进行。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 2
    assert clauses[0].clause_type == "section"
    assert clauses[0].clause_number == "3.1"


def test_clause_extractor_simple_numeric():
    """Test extraction of simple numeric format (1, 2, 3)"""
    extractor = ClauseExtractor()
    text = "1 医务人员应当遵守职业道德。\n2 医务人员应当保护患者隐私。\n3 医务人员应当不断学习新技术。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 3
    assert clauses[0].clause_type == "subsection"
    assert clauses[0].clause_number == "1"
    assert clauses[2].clause_number == "3"


def test_clause_extractor_chinese_large_numbers():
    """Test extraction of large Chinese numbers (第一百条)"""
    extractor = ClauseExtractor()
    text = "第一百条 本制度由院长负责解释。\n第二百条 本制度自发布之日起施行。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 1
    assert clauses[0].clause_type == "article"
    assert "第一百" in clauses[0].clause_number


def test_clause_extractor_mixed_formats():
    """Test extraction with mixed clause formats in same document"""
    extractor = ClauseExtractor()
    text = "第一章 总则\n第一条 制定目的。\n1.1 基本要求。\n2 适用范围。"

    clauses = extractor.extract_clauses(text)

    # Should find at least 4 clauses
    assert len(clauses) >= 4
    clause_types = {c.clause_type for c in clauses}
    assert "chapter" in clause_types
    assert "article" in clause_types
    assert "section" in clause_types
    assert "subsection" in clause_types


def test_clause_extractor_normalize_clause_number():
    """Test clause number normalization"""
    extractor = ClauseExtractor()

    # Chinese to Arabic numeral conversion
    assert extractor.normalize_clause_number("第一章") == "第1章"
    assert extractor.normalize_clause_number("第一条") == "第1条"
    assert extractor.normalize_clause_number("第十条") == "第10条"
    assert extractor.normalize_clause_number("第二十条") == "第20条"


def test_clause_extractor_extract_clause_numbers():
    """Test extracting only clause numbers"""
    extractor = ClauseExtractor()
    text = "第一章 总则\n第一条 目的\n第二条 依据\n第三章 附则"

    numbers = extractor.extract_clause_numbers(text)

    assert "第一章" in numbers
    assert "第一条" in numbers
    assert "第二条" in numbers
    assert "第三章" in numbers


def test_clause_extractor_no_clauses():
    """Test text with no recognizable clauses"""
    extractor = ClauseExtractor()
    text = "这是一段普通文本，没有条款编号。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) == 0


def test_clause_extractor_continuation_lines():
    """Test that continuation lines are attached to previous clause within chapter context"""
    extractor = ClauseExtractor()
    # Note: Continuation lines only work within chapter context
    text = "第一章 总则\n第一条 医务人员应当遵守职业道德。\n热爱本职工作，忠于职守。\n勤勉尽责，精益求精。\n第二条 患者权利保护。"

    clauses = extractor.extract_clauses(text)

    assert len(clauses) >= 3
    # First article clause (第一条) should have continuation content attached
    # Note: clauses[0] is the chapter "第一章", clauses[1] is "第一条" with continuations
    first_article_clause = clauses[1]  # This is "第一条"
    assert "热爱本职工作" in first_article_clause.content
    assert "勤勉尽责" in first_article_clause.content
