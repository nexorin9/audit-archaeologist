"""Document parser for various file formats (docx, pdf, txt)"""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class DocumentSection:
    """Represents a section/paragraph in a document"""

    title: str = ""
    content: str = ""
    clause_number: Optional[str] = None
    line_start: int = 0
    line_end: int = 0


@dataclass
class Document:
    """Represents a parsed document"""

    path: Path
    filename: str
    content: str
    sections: list[DocumentSection] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.filename


class BaseParser(ABC):
    """Abstract base class for document parsers"""

    @abstractmethod
    def parse(self, path: Path) -> Document:
        """Parse document and return Document object"""
        pass


class DocxParser(BaseParser):
    """Parser for .docx files"""

    def parse(self, path: Path) -> Document:
        try:
            from docx import Document as DocxDocument
        except ImportError:
            raise ImportError("python-docx is required to parse .docx files. Run: pip install python-docx")

        doc = DocxDocument(str(path))
        paragraphs = []
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                paragraphs.append(text)

        content = "\n".join(paragraphs)
        sections = self._extract_sections(paragraphs)

        return Document(
            path=path,
            filename=path.name,
            content=content,
            sections=sections,
            metadata={"format": "docx", "paragraphs": len(paragraphs)},
        )

    def _extract_sections(self, paragraphs: list[str]) -> list[DocumentSection]:
        sections = []
        for i, para in enumerate(paragraphs):
            title, clause_num = self._extract_clause_info(para)
            sections.append(
                DocumentSection(
                    title=title,
                    content=para,
                    clause_number=clause_num,
                    line_start=i,
                    line_end=i,
                )
            )
        return sections

    def _extract_clause_info(self, text: str) -> tuple[str, Optional[str]]:
        # Match various clause number patterns: 第一章, 第1条, 1.2.3, etc.
        patterns = [
            r"^(第[一二三四五六七八九十百]+章)\s*(.+)$",
            r"^(第[一二三四五六七八九十百]+条)\s*(.+)$",
            r"^(\d+\.\d+\.\d+)\s+(.+)$",
            r"^(\d+\.\d+)\s+(.+)$",
            r"^(\d+)\s+(.+)$",
        ]

        for pattern in patterns:
            match = re.match(pattern, text)
            if match:
                return match.group(2)[:50], match.group(1)
        return text[:50], None


class PdfParser(BaseParser):
    """Parser for .pdf files"""

    def parse(self, path: Path) -> Document:
        try:
            import pdfplumber
        except ImportError:
            raise ImportError("pdfplumber is required to parse .pdf files. Run: pip install pdfplumber")

        paragraphs = []
        with pdfplumber.open(str(path)) as pdf:
            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    lines = [line.strip() for line in text.split("\n") if line.strip()]
                    paragraphs.extend(lines)

        content = "\n".join(paragraphs)
        sections = self._extract_sections(paragraphs)

        return Document(
            path=path,
            filename=path.name,
            content=content,
            sections=sections,
            metadata={"format": "pdf", "pages": len(pdf.pages), "paragraphs": len(paragraphs)},
        )

    def _extract_sections(self, paragraphs: list[str]) -> list[DocumentSection]:
        sections = []
        for i, para in enumerate(paragraphs):
            title, clause_num = self._extract_clause_info(para)
            sections.append(
                DocumentSection(
                    title=title,
                    content=para,
                    clause_number=clause_num,
                    line_start=i,
                    line_end=i,
                )
            )
        return sections

    def _extract_clause_info(self, text: str) -> tuple[str, Optional[str]]:
        patterns = [
            r"^(第[一二三四五六七八九十百]+章)\s*(.+)$",
            r"^(第[一二三四五六七八九十百]+条)\s*(.+)$",
            r"^(\d+\.\d+\.\d+)\s+(.+)$",
            r"^(\d+\.\d+)\s+(.+)$",
            r"^(\d+)\s+(.+)$",
        ]

        for pattern in patterns:
            match = re.match(pattern, text)
            if match:
                return match.group(2)[:50], match.group(1)
        return text[:50], None


class TxtParser(BaseParser):
    """Parser for .txt files"""

    LARGE_FILE_THRESHOLD = 10000  # lines threshold for streaming

    def parse(self, path: Path, use_streaming: bool = False) -> Document:
        """Parse .txt file with optional streaming for large files.

        Args:
            path: Path to the .txt file
            use_streaming: If True, use streaming for large files to reduce memory usage
        """
        if use_streaming:
            return self._parse_streaming(path)
        else:
            return self._parse_standard(path)

    def _parse_standard(self, path: Path) -> Document:
        """Standard parsing for small to medium files."""
        with open(path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]

        content = "\n".join(lines)
        sections = self._extract_sections(lines)

        return Document(
            path=path,
            filename=path.name,
            content=content,
            sections=sections,
            metadata={"format": "txt", "lines": len(lines)},
        )

    def _parse_streaming(self, path: Path) -> Document:
        """Streaming parse for large files to reduce memory usage."""
        sections = []
        lines_count = 0

        with open(path, "r", encoding="utf-8") as f:
            for i, line in enumerate(f):
                stripped = line.strip()
                if stripped:
                    lines_count += 1
                    title, clause_num = self._extract_clause_info(stripped)
                    sections.append(
                        DocumentSection(
                            title=title,
                            content=stripped,
                            clause_number=clause_num,
                            line_start=i,
                            line_end=i,
                        )
                    )

        content = "\n".join(s.section.content for s in sections)

        return Document(
            path=path,
            filename=path.name,
            content=content,
            sections=sections,
            metadata={"format": "txt", "lines": lines_count, "streaming": True},
        )

    def _extract_sections(self, lines: list[str]) -> list[DocumentSection]:
        sections = []
        for i, line in enumerate(lines):
            title, clause_num = self._extract_clause_info(line)
            sections.append(
                DocumentSection(
                    title=title,
                    content=line,
                    clause_number=clause_num,
                    line_start=i,
                    line_end=i,
                )
            )
        return sections

    def _extract_clause_info(self, text: str) -> tuple[str, Optional[str]]:
        patterns = [
            r"^(第[一二三四五六七八九十百]+章)\s*(.+)$",
            r"^(第[一二三四五六七八九十百]+条)\s*(.+)$",
            r"^(\d+\.\d+\.\d+)\s+(.+)$",
            r"^(\d+\.\d+)\s+(.+)$",
            r"^(\d+)\s+(.+)$",
        ]

        for pattern in patterns:
            match = re.match(pattern, text)
            if match:
                return match.group(2)[:50], match.group(1)
        return text[:50], None


class DocumentFactory:
    """Factory for creating appropriate parser based on file extension"""

    _parsers = {
        ".docx": DocxParser,
        ".pdf": PdfParser,
        ".txt": TxtParser,
    }

    @classmethod
    def create_parser(cls, path: Path) -> BaseParser:
        ext = path.suffix.lower()
        parser_class = cls._parsers.get(ext)
        if parser_class is None:
            raise ValueError(f"Unsupported file format: {ext}")
        return parser_class()

    @classmethod
    def parse(cls, path: Path) -> Document:
        parser = cls.create_parser(path)
        return parser.parse(path)

    @classmethod
    def parse_batch(cls, paths: list[Path]) -> list[Document]:
        documents = []
        for path in paths:
            try:
                doc = cls.parse(path)
                documents.append(doc)
            except Exception as e:
                print(f"Warning: Failed to parse {path}: {e}")
        return documents


class BatchLoader:
    """Recursively load all supported documents from a directory"""

    SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".txt"}

    def __init__(self, recursive: bool = True):
        self.recursive = recursive

    def load(self, path: Path) -> list[Document]:
        """Load all documents from a file or directory path"""
        path = Path(path)
        if path.is_file():
            return self._load_file(path)
        elif path.is_dir():
            return self._load_directory(path)
        else:
            raise ValueError(f"Path does not exist: {path}")

    def _load_file(self, file_path: Path) -> list[Document]:
        """Load a single file"""
        if file_path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            return []
        try:
            doc = DocumentFactory.parse(file_path)
            return [doc]
        except Exception as e:
            print(f"Warning: Failed to parse {file_path}: {e}")
            return []

    def _load_directory(self, dir_path: Path) -> list[Document]:
        """Load all supported documents from a directory"""
        documents = []
        if self.recursive:
            pattern = "**/*"
        else:
            pattern = "*"

        for ext in self.SUPPORTED_EXTENSIONS:
            for file_path in dir_path.glob(f"{pattern}{ext}"):
                if file_path.is_file():
                    docs = self._load_file(file_path)
                    documents.extend(docs)

        return documents

    def load_with_metadata(self, path: Path) -> dict:
        """Load documents and return metadata about the loading process"""
        documents = self.load(path)
        return {
            "total_documents": len(documents),
            "documents": documents,
            "formats": self._count_by_format(documents),
        }

    def _count_by_format(self, documents: list[Document]) -> dict:
        """Count documents by format"""
        counts = {}
        for doc in documents:
            fmt = doc.metadata.get("format", "unknown")
            counts[fmt] = counts.get(fmt, 0) + 1
        return counts
