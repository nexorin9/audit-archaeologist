"""Text preprocessing: Chinese word segmentation, clause extraction, citation parsing"""

import re
from dataclasses import dataclass
from typing import Optional

import jieba


# Medical and legal domain words for better segmentation
MEDICAL_LEGAL_WORDS = [
    "医疗质量", "医疗安全", "医疗纠纷", "医疗器械", "医疗事故",
    "医院感染", "病历书写", "医嘱管理", "处方管理", "护理质量",
    "等级评审", "绩效考核", "科室管理", "医务人员", "岗位职责",
    "知情同意", "手术审批", "麻醉管理", "输血管理", "药品管理",
    "抗菌药物", "基本药物", "耗材管理", "设备管理", "信息管理",
    "应急预案", "消防管理", "后勤保障", "财务制度", "人事制度",
    "医疗机构", "医疗事故", "保健服务", "预防保健", "疾病控制",
    "卫生监督", "医师资格", "护士执业", "处方开具", "麻醉药品",
]


@dataclass
class Citation:
    """Represents a citation/reference found in text"""
    ref_type: str  # "law", "standard", "regulation", "guideline"
    ref_name: str
    ref_code: Optional[str] = None
    article: Optional[str] = None


@dataclass
class Clause:
    """Represents an extracted clause with its number"""
    clause_number: str
    clause_type: str  # "chapter", "article", "section", "subsection"
    content: str
    line_start: int = 0
    line_end: int = 0


@dataclass
class SectionBoundary:
    """Represents a detected section boundary"""
    line_index: int
    boundary_type: str  # "chapter", "section", "subsection"
    title: str


class ClauseExtractor:
    """Extracts clause numbers and structured clauses from text"""

    # Patterns for various clause numbering formats
    CLAUSE_PATTERNS = [
        # Chinese chapter: 第一章, 第一百章
        (r"^(第[一二三四五六七八九十百千零\d]+章)\s+(.+)$", "chapter"),
        # Chinese article: 第一条, 第一百条
        (r"^(第[一二三四五六七八九十百千零\d]+条)\s*(.+)$", "article"),
        # Numeric dotted: 1.2.3, 1.2
        (r"^(\d+\.\d+(?:\.\d+)?)\s+(.+)$", "section"),
        # Simple numeric: 1, 2, 3
        (r"^(\d+)\s+(.+)$", "subsection"),
    ]

    def extract_clauses(self, text: str) -> list[Clause]:
        """Extract all clauses from text with their numbers"""
        clauses = []
        lines = text.split("\n")
        current_chapter = None

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            clause_num, clause_type, content = self._extract_clause_number(line)
            if clause_num:
                clause = Clause(
                    clause_number=clause_num,
                    clause_type=clause_type,
                    content=content if content else line,
                    line_start=i,
                    line_end=i,
                )
                clauses.append(clause)
                if clause_type == "chapter":
                    current_chapter = clause_num
            elif current_chapter and clauses:
                # Continuation of previous clause
                clauses[-1].content += " " + line
                clauses[-1].line_end = i

        return clauses

    def _extract_clause_number(self, line: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
        """Extract clause number, type, and content from a line"""
        for pattern, clause_type in self.CLAUSE_PATTERNS:
            match = re.match(pattern, line)
            if match:
                return match.group(1), clause_type, match.group(2)
        return None, None, None

    def extract_clause_numbers(self, text: str) -> list[str]:
        """Extract only clause numbers from text"""
        clauses = self.extract_clauses(text)
        return [c.clause_number for c in clauses]

    def normalize_clause_number(self, clause_num: str) -> str:
        """Normalize clause number to standard format"""
        # Convert Chinese numerals to Arabic numerals
        chinese_to_arabic = {
            "零": "0", "一": "1", "二": "2", "三": "3", "四": "4",
            "五": "5", "六": "6", "七": "7", "八": "8", "九": "9",
            "十": "10", "百": "100", "千": "1000",
        }

        # Handle patterns like 第一章, 第一条
        chapter_match = re.match(r"第([一二三四五六七八九十百千零\d]+)(章|条)", clause_num)
        if chapter_match:
            num_str = chapter_match.group(1)
            suffix = chapter_match.group(2)

            # Handle special cases for "十"
            if num_str == "十":
                normalized = "10"
            elif num_str.endswith("十"):
                # 二十, 三十 etc
                tens = num_str[:-1]
                ones = num_str[-1] if num_str[-1] != "十" else ""
                normalized = f"{chinese_to_arabic.get(tens, tens)}{chinese_to_arabic.get(ones, '0')}"
            else:
                normalized = "".join(chinese_to_arabic.get(c, c) for c in num_str)

            return f"第{normalized}{suffix}"

        return clause_num


class CitationParser:
    """Parses citations and references from text"""

    def __init__(self):
        self.law_pattern = re.compile(r"《([^》]+)》")
        self.standard_pattern = re.compile(
            r"(GB\/T?\s*\d+[-–]?\d*|WS\s*\d+[-–]?\d*|YY\/T?\s*\d+[-–]?\d*|"
            r"HJ\s*\d+[-–]?\d*|AQ\s*\d+[-–]?\d*)",
            re.IGNORECASE
        )
        self.article_pattern = re.compile(r"第[一二三四五六七八九十百\d]+[条章节款项]")

    def parse(self, text: str) -> list[Citation]:
        """Extract all citations from text"""
        citations = []

        # Pattern for laws/regulations: 《XXX法》, 《XXX条例》, etc.
        for match in self.law_pattern.finditer(text):
            ref_name = match.group(1)
            citations.append(Citation(
                ref_type=self._classify_ref_type(ref_name),
                ref_name=ref_name,
            ))

        # Pattern for standards: GB/T XXXX, WS XXXX, etc.
        for match in self.standard_pattern.finditer(text):
            ref_code = match.group(0)
            citations.append(Citation(
                ref_type="standard",
                ref_name="",
                ref_code=ref_code,
            ))

        # Pattern for article references: 第X条, 第X章
        for match in self.article_pattern.finditer(text):
            citations.append(Citation(
                ref_type="article",
                ref_name=match.group(0),
            ))

        return citations

    def _classify_ref_type(self, name: str) -> str:
        """Classify the type of reference"""
        if any(kw in name for kw in ["法", "条例", "规定", "办法", "规程"]):
            return "law"
        elif any(kw in name for kw in ["标准", "规范", "准则"]):
            return "standard"
        elif any(kw in name for kw in ["指南", "指引", "路径"]):
            return "guideline"
        elif any(kw in name for kw in ["通知", "决定", "意见"]):
            return "regulation"
        return "other"

    def extract_law_names(self, text: str) -> list[str]:
        """Extract only law/regulation names"""
        return [m.group(1) for m in self.law_pattern.finditer(text)]

    def extract_standard_codes(self, text: str) -> list[str]:
        """Extract standard codes like GB/T 19568-2017"""
        return list(set(m.group(0) for m in self.standard_pattern.finditer(text)))


class SectionBoundaryDetector:
    """Detects section boundaries in document lines"""

    CHAPTER_PATTERN = re.compile(r"^(第[一二三四五六七八九十百千零\d]+章)\s*")
    SECTION_PATTERN = re.compile(r"^(第[一二三四五六七八九十百千零\d]+[条节])\s*")
    SUBSECTION_PATTERN = re.compile(r"^(\d+\.\d+)\s+")

    def detect(self, lines: list[str]) -> list[SectionBoundary]:
        """Detect section boundaries in document lines"""
        boundaries = []
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            match = self.CHAPTER_PATTERN.match(line)
            if match:
                boundaries.append(SectionBoundary(
                    line_index=i,
                    boundary_type="chapter",
                    title=match.group(1),
                ))
                continue

            match = self.SECTION_PATTERN.match(line)
            if match:
                boundaries.append(SectionBoundary(
                    line_index=i,
                    boundary_type="section",
                    title=match.group(1),
                ))
                continue

            match = self.SUBSECTION_PATTERN.match(line)
            if match:
                boundaries.append(SectionBoundary(
                    line_index=i,
                    boundary_type="subsection",
                    title=match.group(1),
                ))

        return boundaries

    def get_sections(self, text: str) -> list[tuple[str, str]]:
        """Return list of (section_type, content) tuples"""
        lines = text.split("\n")
        boundaries = self.detect(lines)
        sections = []

        for i, boundary in enumerate(boundaries):
            start = boundary.line_index
            end = boundaries[i + 1].line_index if i + 1 < len(boundaries) else len(lines)
            content = "\n".join(lines[start:end])
            sections.append((boundary.boundary_type, content))

        return sections


class TextNormalizer:
    """Normalizes text for comparison and analysis"""

    def normalize(self, text: str) -> str:
        """Normalize text for comparison"""
        # Remove extra whitespace
        text = re.sub(r"\s+", " ", text)
        # Normalize quotes
        text = text.replace(""", '"').replace(""", '"')
        text = text.replace("'", "'").replace("'", "'")
        # Normalize dashes
        text = text.replace("–", "-").replace("—", "-")
        return text.strip()

    def normalize_numbering(self, text: str) -> str:
        """Normalize numbering formats in text"""
        # Convert Chinese chapter numbers to standard format
        def chinese_to_num(match):
            num_str = match.group(1)
            suffix = match.group(2)
            chinese_to_arabic = {
                "零": "0", "一": "1", "二": "2", "三": "3", "四": "4",
                "五": "5", "六": "6", "七": "7", "八": "8", "九": "9",
                "十": "10",
            }
            if num_str == "十":
                return f"10{suffix}"
            result = ""
            for c in num_str:
                result += chinese_to_arabic.get(c, c)
            return f"{result}{suffix}"

        return re.sub(r"第([一二三四五六七八九十百零]+)(章|条)", chinese_to_num, text)

    def remove_formatting_noise(self, text: str) -> str:
        """Remove formatting noise from text"""
        # Remove multiple spaces
        text = re.sub(r" +", " ", text)
        # Remove leading/trailing whitespace per line
        lines = [line.strip() for line in text.split("\n")]
        # Remove empty lines
        lines = [line for line in lines if line]
        return "\n".join(lines)


class TextPreprocessor:
    """Main text preprocessing class that coordinates all preprocessing tasks"""

    def __init__(self):
        # Add domain words to jieba
        for word in MEDICAL_LEGAL_WORDS:
            jieba.add_word(word)

        self.clause_extractor = ClauseExtractor()
        self.citation_parser = CitationParser()
        self.section_detector = SectionBoundaryDetector()
        self.normalizer = TextNormalizer()

    def segment(self, text: str) -> list[str]:
        """Segment Chinese text into words using jieba"""
        return list(jieba.cut(text))

    def extract_clauses(self, text: str) -> list[Clause]:
        """Extract clauses from text"""
        return self.clause_extractor.extract_clauses(text)

    def extract_citations(self, text: str) -> list[Citation]:
        """Extract citations from text"""
        return self.citation_parser.parse(text)

    def detect_section_boundary(self, lines: list[str]) -> list[SectionBoundary]:
        """Detect section boundaries in document lines"""
        return self.section_detector.detect(lines)

    def normalize_text(self, text: str) -> str:
        """Normalize text for comparison"""
        return self.normalizer.normalize(text)

    def extract_dates(self, text: str) -> list[str]:
        """Extract dates from text"""
        date_patterns = [
            r"\d{4}年\d{1,2}月\d{1,2}日",
            r"\d{4}-\d{2}-\d{2}",
            r"\d{4}/\d{2}/\d{2}",
            r"二零\d{1,2}年",
        ]

        dates = []
        for pattern in date_patterns:
            matches = re.findall(pattern, text)
            dates.extend(matches)
        return dates

    def extract_standard_codes(self, text: str) -> list[str]:
        """Extract standard codes like GB/T 19568-2017"""
        return self.citation_parser.extract_standard_codes(text)
