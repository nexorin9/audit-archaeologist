"""Unit tests for timeline builder"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.timeline_builder import (
    TimelineBuilder,
    TimelineNode,
    TimelineEdge,
    DocumentTimeline,
    VersionGrouper,
    TimelineSerializer,
)
from src.document_parser import Document, DocumentSection


def test_timeline_builder_empty():
    """Test building timeline with empty document list"""
    builder = TimelineBuilder()
    timeline = builder.build([])
    assert timeline.document_name == ""
    assert len(timeline.nodes) == 0


def test_timeline_builder_single_document():
    """Test building timeline with single document"""
    builder = TimelineBuilder()

    doc = Document(
        path=Path("test_v1.txt"),
        filename="test_v1.txt",
        content="第一条 内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 内容。")],
    )

    timeline = builder.build([doc])

    assert timeline.document_name == "test"
    assert len(timeline.nodes) == 1
    assert timeline.nodes[0].version_label == "v1"
    assert timeline.nodes[0].changes_from_previous is None


def test_timeline_builder_multiple_versions():
    """Test building timeline with multiple versions"""
    builder = TimelineBuilder()

    doc1 = Document(
        path=Path("test_v1.txt"),
        filename="test_v1.txt",
        content="第一条 初始内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 初始内容。")],
    )

    doc2 = Document(
        path=Path("test_v2.txt"),
        filename="test_v2.txt",
        content="第一条 修改后内容。第二条 新增内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条 修改后内容。"),
            DocumentSection(clause_number="第二条", content="第二条 新增内容。"),
        ],
    )

    timeline = builder.build([doc1, doc2])

    assert timeline.document_name == "test"
    assert len(timeline.nodes) == 2
    assert len(timeline.edges) == 1
    assert timeline.nodes[0].version_label == "v1"
    assert timeline.nodes[1].version_label == "v2"
    assert timeline.nodes[1].changes_from_previous is not None


def test_extract_version_label():
    """Test version label extraction from filenames"""
    builder = TimelineBuilder()

    assert builder._extract_version_label("test_v1.txt") == "v1"
    assert builder._extract_version_label("test_v2.0.txt") == "v2.0"
    assert builder._extract_version_label("test_V3.txt") == "v3"
    assert builder._extract_version_label("test_version_5.txt") == "v5"
    assert builder._extract_version_label("test_2024版.txt") == "v2024"
    assert builder._extract_version_label("no_version.txt") == "no_version"


def test_extract_date_from_filename():
    """Test date extraction from filenames"""
    builder = TimelineBuilder()

    assert builder._extract_date_from_filename("test_2024_01_15.txt") == "2024-01-15"
    assert builder._extract_date_from_filename("test_20240115.txt") == "2024-01-15"
    assert builder._extract_date_from_filename("test_no_date.txt") is None


def test_extract_date_from_content():
    """Test date extraction from document content"""
    builder = TimelineBuilder()

    content1 = "本文制定于2023年5月10日"
    assert builder._extract_date(content1) == "2023-05-10"

    content2 = "日期：2024-01-15"
    assert builder._extract_date(content2) == "2024-01-15"

    content3 = "没有日期"
    assert builder._extract_date(content3) is None


def test_extract_common_name():
    """Test common name extraction from filenames"""
    builder = TimelineBuilder()

    names = ["医疗质量管理制度_v1.txt", "医疗质量管理制度_v2.txt", "医疗质量管理制度_v3.txt"]
    assert builder._extract_common_name(names) == "医疗质量管理制度"

    names2 = ["test_v1.txt", "test_v2.txt"]
    assert builder._extract_common_name(names2) == "test"


def test_sort_documents():
    """Test document sorting by version"""
    builder = TimelineBuilder()

    doc_v3 = Document(path=Path("test_v3.txt"), filename="test_v3.txt", content="v3", sections=[])
    doc_v1 = Document(path=Path("test_v1.txt"), filename="test_v1.txt", content="v1", sections=[])
    doc_v2 = Document(path=Path("test_v2.txt"), filename="test_v2.txt", content="v2", sections=[])

    sorted_docs = builder._sort_documents([doc_v3, doc_v1, doc_v2])

    assert sorted_docs[0].filename == "test_v1.txt"
    assert sorted_docs[1].filename == "test_v2.txt"
    assert sorted_docs[2].filename == "test_v3.txt"


def test_to_markdown():
    """Test markdown output"""
    builder = TimelineBuilder()

    doc1 = Document(
        path=Path("test_v1.txt"),
        filename="test_v1.txt",
        content="第一条 初始内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 初始内容。")],
    )

    doc2 = Document(
        path=Path("test_v2.txt"),
        filename="test_v2.txt",
        content="第一条 修改后内容。第二条 新增内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条 修改后内容。"),
            DocumentSection(clause_number="第二条", content="第二条 新增内容。"),
        ],
    )

    timeline = builder.build([doc1, doc2])
    markdown = builder.to_markdown(timeline)

    assert "#" in markdown
    assert "test" in markdown
    assert "v1" in markdown
    assert "v2" in markdown


def test_version_grouper():
    """Test VersionGrouper groups documents correctly"""
    grouper = VersionGrouper()

    doc1 = Document(path=Path("医疗质量管理制度_v1.txt"), filename="医疗质量管理制度_v1.txt", content="v1", sections=[])
    doc2 = Document(path=Path("医疗质量管理制度_v2.txt"), filename="医疗质量管理制度_v2.txt", content="v2", sections=[])
    doc3 = Document(path=Path("其他制度_v1.txt"), filename="其他制度_v1.txt", content="other", sections=[])

    groups = grouper.group([doc1, doc2, doc3])

    assert len(groups) == 2
    assert "医疗质量管理制度" in groups
    assert "其他制度" in groups
    assert len(groups["医疗质量管理制度"]) == 2
    assert len(groups["其他制度"]) == 1


def test_version_grouper_extract_base_name():
    """Test base name extraction"""
    grouper = VersionGrouper()

    assert grouper._extract_base_name("医疗质量管理制度_v1.txt") == "医疗质量管理制度"
    assert grouper._extract_base_name("test_V2.0.txt") == "test"
    assert grouper._extract_base_name("test_version_5.txt") == "test"
    assert grouper._extract_base_name("test_2024版.txt") == "test"


def test_version_grouper_get_timelines():
    """Test building timelines from grouped documents"""
    grouper = VersionGrouper()

    doc1 = Document(path=Path("test_v1.txt"), filename="test_v1.txt", content="v1", sections=[])
    doc2 = Document(path=Path("test_v2.txt"), filename="test_v2.txt", content="v2", sections=[])
    doc3 = Document(path=Path("alone_v1.txt"), filename="alone_v1.txt", content="alone", sections=[])

    timelines = grouper.get_timelines([doc1, doc2, doc3])

    # Should only create timeline for 'test' which has 2 versions
    assert len(timelines) == 1
    assert timelines[0].document_name == "test"
    assert len(timelines[0].nodes) == 2


def test_timeline_serializer_to_json():
    """Test TimelineSerializer JSON output"""
    builder = TimelineBuilder()
    serializer = TimelineSerializer()

    doc1 = Document(
        path=Path("test_v1.txt"),
        filename="test_v1.txt",
        content="第一条 初始内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 初始内容。")],
    )

    doc2 = Document(
        path=Path("test_v2.txt"),
        filename="test_v2.txt",
        content="第一条 修改后内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 修改后内容。")],
    )

    timeline = builder.build([doc1, doc2])
    json_str = serializer.to_json(timeline)

    assert '"document_name"' in json_str
    assert '"nodes"' in json_str
    assert '"edges"' in json_str
    assert "test" in json_str


def test_timeline_serializer_to_dict():
    """Test TimelineSerializer dict output"""
    builder = TimelineBuilder()
    serializer = TimelineSerializer()

    doc1 = Document(
        path=Path("test_v1.txt"),
        filename="test_v1.txt",
        content="第一条。",
        sections=[DocumentSection(clause_number="第一条", content="第一条。")],
    )

    timeline = builder.build([doc1])
    data = serializer.to_dict(timeline)

    assert isinstance(data, dict)
    assert data["document_name"] == "test"
    assert data["node_count"] == 1
    assert data["edge_count"] == 0


def test_timeline_serializer_node_changes():
    """Test TimelineSerializer includes changes in node output"""
    builder = TimelineBuilder()
    serializer = TimelineSerializer()

    doc1 = Document(
        path=Path("test_v1.txt"),
        filename="test_v1.txt",
        content="第一条 初始内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 初始内容。")],
    )

    doc2 = Document(
        path=Path("test_v2.txt"),
        filename="test_v2.txt",
        content="第一条 修改后内容。第二条 新增内容。",
        sections=[
            DocumentSection(clause_number="第一条", content="第一条 修改后内容。"),
            DocumentSection(clause_number="第二条", content="第二条 新增内容。"),
        ],
    )

    timeline = builder.build([doc1, doc2])
    data = serializer.to_dict(timeline)

    # Second node should have changes
    second_node = data["nodes"][1]
    assert "changes" in second_node
    assert second_node["changes"]["summary"]["added_count"] >= 1


def test_build_with_real_dates():
    """Test building timeline with documents containing dates"""
    builder = TimelineBuilder()

    doc1 = Document(
        path=Path("制度_2017年6月1日.txt"),
        filename="制度_2017年6月1日.txt",
        content="制定日期：2017年6月1日\n第一条 内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 内容。")],
    )

    doc2 = Document(
        path=Path("制度_2020年3月15日.txt"),
        filename="制度_2020年3月15日.txt",
        content="制定日期：2020年3月15日\n第一条 更新内容。",
        sections=[DocumentSection(clause_number="第一条", content="第一条 更新内容。")],
    )

    timeline = builder.build([doc1, doc2])

    assert timeline.nodes[0].date_extracted == "2017-06-01"
    assert timeline.nodes[1].date_extracted == "2020-03-15"
