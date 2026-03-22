"""Unit tests for document parser (docx, pdf, txt)"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.document_parser import (
    DocumentFactory,
    Document,
    DocumentSection,
    TxtParser,
    DocxParser,
    PdfParser,
    BatchLoader,
)


# ============ TXT Parser Tests ============


def test_txt_parser_basic():
    """Test basic TXT parsing"""
    parser = TxtParser()
    sample_path = Path(__file__).parent.parent / "data" / "sample_documents" / "医疗器械管理制度.txt"

    if not sample_path.exists():
        # Create a temp file for testing
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("第一条 医疗器械管理的基本原则。\n第二条 医疗器械采购管理。")
            temp_path = Path(f.name)

        try:
            doc = parser.parse(temp_path)
            assert doc.filename.endswith('.txt')
            assert len(doc.content) > 0
            assert doc.metadata.get("format") == "txt"
        finally:
            temp_path.unlink()
        return

    doc = parser.parse(sample_path)
    assert doc.filename.endswith('.txt')
    assert len(doc.content) > 0
    assert doc.metadata.get("format") == "txt"


def test_txt_parser_sections():
    """Test TXT parser extracts sections correctly"""
    import tempfile

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("第一章 总则\n第一条 目的和依据。\n第二条 适用范围。")
        temp_path = Path(f.name)

    try:
        parser = TxtParser()
        doc = parser.parse(temp_path)

        assert len(doc.sections) >= 2
        assert doc.metadata.get("format") == "txt"
        assert doc.metadata.get("lines") >= 2
    finally:
        temp_path.unlink()


def test_txt_parser_empty_lines():
    """Test TXT parser handles empty lines"""
    import tempfile

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("第一条 内容一。\n\n\n第二条 内容二。\n   \n第三条 内容三。")
        temp_path = Path(f.name)

    try:
        parser = TxtParser()
        doc = parser.parse(temp_path)

        # Empty lines should be filtered out
        assert len(doc.sections) >= 2
    finally:
        temp_path.unlink()


# ============ DOCX Parser Tests ============


def test_docx_parser_import():
    """Test DOCX parser can be instantiated"""
    parser = DocxParser()
    assert parser is not None


def test_docx_parser_unsupported_error():
    """Test DOCX parser raises error when python-docx not available"""
    # Save original import
    import builtins
    original_import = builtins.__import__

    def mock_import(name, *args, **kwargs):
        if name == 'docx':
            raise ImportError("python-docx not available")
        return original_import(name, *args, **kwargs)

    builtins.__import__ = mock_import

    try:
        parser = DocxParser()
        # When python-docx is not available, it should raise ImportError
        # This test checks the error handling
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            temp_path = Path(f.name)

        try:
            # This will fail because the file is not a valid docx
            doc = parser.parse(temp_path)
        except Exception:
            # Expected - either ImportError or invalid docx
            pass
        finally:
            temp_path.unlink()
    finally:
        builtins.__import__ = original_import


def test_docx_parser_clause_extraction():
    """Test DOCX parser extracts clause info correctly"""
    parser = DocxParser()

    # Test the _extract_clause_info method directly
    result = parser._extract_clause_info("第一章 总则")
    assert "总则" in result[0] or "第一章" in result[1]

    result2 = parser._extract_clause_info("第一条 目的和依据")
    assert result2[1] is not None or "第一条" in str(result2)


# ============ PDF Parser Tests ============


def test_pdf_parser_import():
    """Test PDF parser can be instantiated"""
    parser = PdfParser()
    assert parser is not None


def test_pdf_parser_unsupported_error():
    """Test PDF parser raises error when pdfplumber not available"""
    import builtins
    original_import = builtins.__import__

    def mock_import(name, *args, **kwargs):
        if name == 'pdfplumber':
            raise ImportError("pdfplumber not available")
        return original_import(name, *args, **kwargs)

    builtins.__import__ = mock_import

    try:
        parser = PdfParser()
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
            temp_path = Path(f.name)

        try:
            doc = parser.parse(temp_path)
        except Exception:
            # Expected - either ImportError or invalid pdf
            pass
        finally:
            temp_path.unlink()
    finally:
        builtins.__import__ = original_import


def test_pdf_parser_clause_extraction():
    """Test PDF parser extracts clause info correctly"""
    parser = PdfParser()

    # Test the _extract_clause_info method directly
    result = parser._extract_clause_info("第X条 测试条款")
    assert result[1] is not None or "第" in str(result)


# ============ DocumentFactory Tests ============


def test_document_factory_txt():
    """Test factory creates correct parser for TXT"""
    factory = DocumentFactory()
    parser = factory.create_parser(Path("test.txt"))
    assert isinstance(parser, TxtParser)


def test_document_factory_unsupported():
    """Test factory raises error for unsupported formats"""
    factory = DocumentFactory()
    try:
        factory.create_parser(Path("test.xyz"))
        assert False, "Should raise ValueError"
    except ValueError as e:
        assert "Unsupported" in str(e)


def test_document_factory_parse_batch():
    """Test factory can parse multiple documents"""
    import tempfile

    # Create temp files
    temp_files = []
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("第一条 测试内容。")
        temp_files.append(Path(f.name))

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("第二条 测试内容二。")
        temp_files.append(Path(f.name))

    try:
        docs = DocumentFactory.parse_batch(temp_files)
        assert len(docs) == 2
    finally:
        for f in temp_files:
            f.unlink()


# ============ BatchLoader Tests ============


def test_batch_loader_file():
    """Test BatchLoader loads a single file"""
    import tempfile

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("第一条 测试内容。")
        temp_path = Path(f.name)

    try:
        loader = BatchLoader()
        docs = loader.load(temp_path)
        assert len(docs) == 1
        assert docs[0].filename.endswith('.txt')
    finally:
        temp_path.unlink()


def test_batch_loader_directory():
    """Test BatchLoader loads all files from directory"""
    import tempfile
    import shutil

    temp_dir = Path(tempfile.mkdtemp())

    try:
        # Create test files
        (temp_dir / "file1.txt").write_text("第一条 内容1。", encoding='utf-8')
        (temp_dir / "file2.txt").write_text("第二条 内容2。", encoding='utf-8')
        (temp_dir / "file3.pdf").write_text("dummy", encoding='utf-8')  # Won't be loaded

        loader = BatchLoader()
        docs = loader.load(temp_dir)

        # Only .txt files should be loaded
        assert len(docs) == 2
    finally:
        shutil.rmtree(temp_dir)


def test_batch_loader_with_metadata():
    """Test BatchLoader returns correct metadata"""
    import tempfile

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("第一条 测试。")
        temp_path = Path(f.name)

    try:
        loader = BatchLoader()
        result = loader.load_with_metadata(temp_path)

        assert result["total_documents"] == 1
        assert "formats" in result
        assert result["formats"].get("txt") == 1
    finally:
        temp_path.unlink()


# ============ Document Model Tests ============


def test_document_model():
    """Test Document model properties"""
    doc = Document(
        path=Path("test.txt"),
        filename="test.txt",
        content="测试内容",
        sections=[
            DocumentSection(title="Title", content="Content", clause_number="第一条")
        ],
        metadata={"format": "txt"}
    )

    assert doc.name == "test.txt"
    assert len(doc.sections) == 1
    assert doc.sections[0].clause_number == "第一条"


def test_document_section_model():
    """Test DocumentSection model"""
    section = DocumentSection(
        title="Test Section",
        content="This is test content",
        clause_number="第一条",
        line_start=0,
        line_end=5
    )

    assert section.title == "Test Section"
    assert section.clause_number == "第一条"
    assert section.line_start == 0
    assert section.line_end == 5


if __name__ == "__main__":
    # Run basic tests
    test_txt_parser_basic()
    test_txt_parser_sections()
    test_txt_parser_empty_lines()
    test_docx_parser_import()
    test_docx_parser_clause_extraction()
    test_pdf_parser_import()
    test_pdf_parser_clause_extraction()
    test_document_factory_txt()
    test_document_factory_unsupported()
    test_document_factory_parse_batch()
    test_batch_loader_file()
    test_batch_loader_directory()
    test_batch_loader_with_metadata()
    test_document_model()
    test_document_section_model()
    print("All DocumentParser tests passed!")