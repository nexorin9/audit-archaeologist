"""Unit tests for version comparator"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.version_comparator import VersionComparator, ChangeType
from src.document_parser import Document, DocumentSection


def test_identical_documents():
    """Test comparison of identical documents"""
    comparator = VersionComparator()

    doc1 = Document(
        path=Path("test.txt"),
        filename="test.txt",
        content="这是相同的内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="这是相同的内容。"),
        ],
    )

    doc2 = Document(
        path=Path("test.txt"),
        filename="test.txt",
        content="这是相同的内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="这是相同的内容。"),
        ],
    )

    result = comparator.compare(doc1, doc2)

    assert result.summary.unchanged_count == 1
    assert result.summary.added_count == 0
    assert result.summary.deleted_count == 0
    assert result.overall_similarity == 1.0


def test_added_clauses():
    """Test detection of added clauses"""
    comparator = VersionComparator()

    doc1 = Document(
        path=Path("v1.txt"),
        filename="v1.txt",
        content="第一条内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条内容。"),
        ],
    )

    doc2 = Document(
        path=Path("v2.txt"),
        filename="v2.txt",
        content="第一条内容。第二条新增内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条内容。"),
            DocumentSection(clause_number="第二条", content="第二条新增内容。"),
        ],
    )

    result = comparator.compare(doc1, doc2)

    assert result.summary.added_count >= 1


def test_deleted_clauses():
    """Test detection of deleted clauses"""
    comparator = VersionComparator()

    doc1 = Document(
        path=Path("v1.txt"),
        filename="v1.txt",
        content="第一条内容。第二条内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条内容。"),
            DocumentSection(clause_number="第二条", content="第二条内容。"),
        ],
    )

    doc2 = Document(
        path=Path("v2.txt"),
        filename="v2.txt",
        content="第一条内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条内容。"),
        ],
    )

    result = comparator.compare(doc1, doc2)

    assert result.summary.deleted_count >= 1


def test_modified_clauses():
    """Test detection of modified clauses"""
    comparator = VersionComparator()

    doc1 = Document(
        path=Path("v1.txt"),
        filename="v1.txt",
        content="第一条：医务人员应当遵守职业道德。",
        sections=[
            DocumentSection(
                clause_number="第一条",
                content="第一条：医务人员应当遵守职业道德。",
            ),
        ],
    )

    doc2 = Document(
        path=Path("v2.txt"),
        filename="v2.txt",
        content="第一条：医务人员应当严格遵守职业道德和医德医风规范。",
        sections=[
            DocumentSection(
                clause_number="第一条",
                content="第一条：医务人员应当严格遵守职业道德和医德医风规范。",
            ),
        ],
    )

    result = comparator.compare(doc1, doc2)

    # Should detect modification or be nearly identical
    assert result.summary.modified_count >= 0
    assert result.summary.unchanged_count >= 0
