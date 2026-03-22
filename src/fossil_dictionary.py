"""Fossil detection dictionary and matching utilities.

This module provides the core dictionary-based detection components for
identifying fossil (outdated but not removed) clauses in hospital documents.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class KeywordMatch:
    """Result of a keyword match operation"""
    keyword: str
    position: int
    context: str  # Surrounding text for context


class KeywordMatcher:
    """Detects fossil keywords in text based on a predefined dictionary.

    The keyword dictionary includes:
    - Obsolescence markers (废止, 失效, etc.)
    - Old year references (2005年, 2008年, etc.)
    - Outdated regulation terminology (老版本, 旧版, etc.)
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.keywords: list[str] = []
        self._load_keywords(data_dir)

    def _load_keywords(self, data_dir: Optional[Path]) -> None:
        """Load fossil keywords from JSON dictionary"""
        if data_dir is None:
            data_dir = Path(__file__).parent.parent / "data"

        keywords_file = data_dir / "fossil_keywords.json"
        if keywords_file.exists():
            try:
                with open(keywords_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.keywords = data.get("fossil_keywords", [])
            except Exception:
                self.keywords = []

    def match(self, text: str) -> list[KeywordMatch]:
        """Find all fossil keyword matches in text.

        Args:
            text: The text to search

        Returns:
            List of KeywordMatch objects with keyword, position, and context
        """
        matches = []
        for keyword in self.keywords:
            # Find all occurrences
            start = 0
            while True:
                pos = text.find(keyword, start)
                if pos == -1:
                    break

                # Extract context (±50 characters)
                context_start = max(0, pos - 50)
                context_end = min(len(text), pos + len(keyword) + 50)
                context = text[context_start:context_end]

                matches.append(KeywordMatch(
                    keyword=keyword,
                    position=pos,
                    context=context,
                ))
                start = pos + 1

        # Sort by position
        matches.sort(key=lambda m: m.position)
        return matches

    def has_fossil_keyword(self, text: str) -> bool:
        """Check if text contains any fossil keyword.

        Args:
            text: The text to check

        Returns:
            True if any fossil keyword is found
        """
        return any(keyword in text for keyword in self.keywords)

    def count_keyword_hits(self, text: str) -> int:
        """Count total number of fossil keyword hits in text.

        Args:
            text: The text to analyze

        Returns:
            Number of times any fossil keyword appears
        """
        count = 0
        for keyword in self.keywords:
            count += text.count(keyword)
        return count

    def get_matched_keywords(self, text: str) -> list[str]:
        """Get list of matched fossil keywords from text.

        Args:
            text: The text to analyze

        Returns:
            List of unique keywords found in the text
        """
        return [keyword for keyword in self.keywords if keyword in text]


@dataclass
class DateMatch:
    """Result of a date extraction operation"""
    date_text: str
    year: Optional[int]
    month: Optional[int]
    day: Optional[int]
    position: int
    is_old: bool  # True if year < 2018


class DateExtractor:
    """Extracts dates from Chinese text and identifies outdated dates.

    Recognizes formats:
    - YYYY年MM月DD日 (2020年3月15日)
    - YYYY-MM-DD (2020-03-15)
    - YYYY/MM/DD (2020/03/15)
    - Chinese numerals: 二零二零年
    """

    # Chinese numeral to Arabic
    CHINESE_DIGITS = {
        "零": "0", "一": "1", "二": "2", "三": "3", "四": "4",
        "五": "5", "六": "6", "七": "7", "八": "8", "九": "9",
    }

    # Year cutoff for considering a date as "old"
    OLD_YEAR_THRESHOLD = 2018

    DATE_PATTERNS = [
        # 2020年3月15日
        (r"(\d{4})年(\d{1,2})月(\d{1,2})日", "full"),
        # 2020-03-15
        (r"(\d{4})-(\d{2})-(\d{2})", "full"),
        # 2020/03/15
        (r"(\d{4})/(\d{2})/(\d{2})", "full"),
        # 2020年
        (r"(\d{4})年", "year_only"),
        # 二零二零年 (Chinese numerals)
        (r"([零一二三四五六七八九]{4})年", "chinese_year"),
    ]

    def extract(self, text: str) -> list[DateMatch]:
        """Extract all dates from text.

        Args:
            text: The text to extract dates from

        Returns:
            List of DateMatch objects with date info and old flag
        """
        matches = []

        for pattern, date_type in self.DATE_PATTERNS:
            for match in re.finditer(pattern, text):
                year, month, day = None, None, None
                date_text = match.group(0)

                if date_type == "chinese_year":
                    year = self._chinese_to_year(match.group(1))
                else:
                    year_str = match.group(1)
                    year = int(year_str)
                    if date_type == "full":
                        month = int(match.group(2))
                        day = int(match.group(3))

                is_old = year is not None and year < self.OLD_YEAR_THRESHOLD

                matches.append(DateMatch(
                    date_text=date_text,
                    year=year,
                    month=month,
                    day=day,
                    position=match.start(),
                    is_old=is_old,
                ))

        matches.sort(key=lambda m: m.position)
        return matches

    def _chinese_to_year(self, chinese_year: str) -> int:
        """Convert Chinese numeral year to integer."""
        result = ""
        for char in chinese_year:
            result += self.CHINESE_DIGITS.get(char, char)
        return int(result)

    def has_old_date(self, text: str) -> bool:
        """Check if text contains any date older than threshold.

        Args:
            text: The text to check

        Returns:
            True if any date with year < OLD_YEAR_THRESHOLD is found
        """
        dates = self.extract(text)
        return any(d.is_old for d in dates)

    def get_oldest_year(self, text: str) -> Optional[int]:
        """Get the oldest year mentioned in text.

        Args:
            text: The text to analyze

        Returns:
            The oldest year found, or None if no dates
        """
        dates = self.extract(text)
        years = [d.year for d in dates if d.year is not None]
        return min(years) if years else None


@dataclass
class StandardCodeMatch:
    """Result of a standard code detection"""
    code: str
    normalized_code: str
    position: int
    is_outdated: bool
    superseded_by: Optional[str] = None


class StandardCodeDetector:
    """Detects standard code references in text and checks if they're outdated.

    Recognized standard types:
    - GB/T: 国家推荐标准
    - GB: 国家标准
    - WS: 卫生行业标准
    - YY/T: 医药行业推荐标准
    - YY: 医药行业标准
    - HJ: 环境保护行业标准
    - AQ: 安全生产行业标准
    - JG: 建筑行业标准
    """

    # Pattern for standard codes
    STANDARD_PATTERN = re.compile(
        r"(GB\/T?\s*\d+[-–]?\d*|"
        r"WS\s*\d+[-–]?\d*|"
        r"YY\/T?\s*\d+[-–]?\d*|"
        r"HJ\s*\d+[-–]?\d*|"
        r"AQ\s*\d+[-–]?\d*|"
        r"JG\s*\d+[-–]?\d*)",
        re.IGNORECASE,
    )

    def __init__(self, data_dir: Optional[Path] = None):
        self.outdated_codes: dict[str, dict] = {}
        self._load_outdated_codes(data_dir)

    def _load_outdated_codes(self, data_dir: Optional[Path]) -> None:
        """Load outdated standard codes from dictionary"""
        if data_dir is None:
            data_dir = Path(__file__).parent.parent / "data"

        refs_file = data_dir / "outdated_references.json"
        if refs_file.exists():
            try:
                with open(refs_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.outdated_codes = data.get("outdated_standards", {})
            except Exception:
                self.outdated_codes = {}

    def detect(self, text: str) -> list[StandardCodeMatch]:
        """Detect all standard code references in text.

        Args:
            text: The text to scan

        Returns:
            List of StandardCodeMatch objects
        """
        matches = []

        for match in self.STANDARD_PATTERN.finditer(text):
            code = match.group(0)
            normalized = self._normalize_code(code)

            # Check if outdated
            outdated_info = self.outdated_codes.get(code) or \
                self.outdated_codes.get(normalized)

            is_outdated = outdated_info is not None
            superseded_by = None
            if outdated_info:
                superseded_by = outdated_info.get("superseded_by")

            matches.append(StandardCodeMatch(
                code=code,
                normalized_code=normalized,
                position=match.start(),
                is_outdated=is_outdated,
                superseded_by=superseded_by,
            ))

        matches.sort(key=lambda m: m.position)
        return matches

    def _normalize_code(self, code: str) -> str:
        """Normalize standard code by removing spaces and dashes."""
        return re.sub(r"[\s\-–]", "", code.upper())

    def has_outdated_code(self, text: str) -> bool:
        """Check if text contains any outdated standard code.

        Args:
            text: The text to check

        Returns:
            True if any outdated standard code is found
        """
        detected = self.detect(text)
        return any(d.is_outdated for d in detected)

    def get_outdated_codes(self, text: str) -> list[str]:
        """Get list of outdated standard codes from text.

        Args:
            text: The text to analyze

        Returns:
            List of outdated codes found
        """
        detected = self.detect(text)
        return [d.code for d in detected if d.is_outdated]


@dataclass
class CitationValidation:
    """Result of validating a citation"""
    ref_name: str
    ref_type: str
    is_outdated: bool
    current_name: Optional[str] = None
    superseded_by: Optional[str] = None
    note: Optional[str] = None


class CitationValidator:
    """Validates citations against the outdated references dictionary.

    Checks if a cited law, regulation, or standard is known to be outdated
    and provides information about what it was superseded by.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.outdated_laws: dict[str, dict] = {}
        self.outdated_departments: dict[str, dict] = {}
        self._load_outdated_refs(data_dir)

    def _load_outdated_refs(self, data_dir: Optional[Path]) -> None:
        """Load outdated references from dictionary"""
        if data_dir is None:
            data_dir = Path(__file__).parent.parent / "data"

        refs_file = data_dir / "outdated_references.json"
        if refs_file.exists():
            try:
                with open(refs_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.outdated_laws = data.get("outdated_laws", {})
                    self.outdated_departments = data.get("outdated_departments", {})
            except Exception:
                self.outdated_laws = {}
                self.outdated_departments = {}

    def validate_law(self, law_name: str) -> CitationValidation:
        """Validate a law/regulation citation.

        Args:
            law_name: Name of the law to validate

        Returns:
            CitationValidation with status and replacement info
        """
        info = self.outdated_laws.get(law_name)

        if info:
            return CitationValidation(
                ref_name=law_name,
                ref_type="law",
                is_outdated=True,
                superseded_by=info.get("superseded_by"),
                note=info.get("note"),
            )

        return CitationValidation(
            ref_name=law_name,
            ref_type="law",
            is_outdated=False,
        )

    def validate_department(self, dept_name: str) -> CitationValidation:
        """Validate a government department citation.

        Args:
            dept_name: Name of the department to validate

        Returns:
            CitationValidation with status and current name
        """
        info = self.outdated_departments.get(dept_name)

        if info:
            return CitationValidation(
                ref_name=dept_name,
                ref_type="department",
                is_outdated=True,
                current_name=info.get("current_name"),
                note=info.get("note"),
            )

        return CitationValidation(
            ref_name=dept_name,
            ref_type="department",
            is_outdated=False,
        )

    def validate(self, ref_name: str, ref_type: str = "law") -> CitationValidation:
        """Validate a citation by type.

        Args:
            ref_name: Name of the reference
            ref_type: Type of reference ("law", "department", etc.)

        Returns:
            CitationValidation with status
        """
        if ref_type == "department":
            return self.validate_department(ref_name)
        return self.validate_law(ref_name)

    def is_outdated_law(self, law_name: str) -> bool:
        """Check if a law name is in the outdated dictionary.

        Args:
            law_name: Name of the law

        Returns:
            True if the law is known to be outdated
        """
        return law_name in self.outdated_laws

    def is_outdated_department(self, dept_name: str) -> bool:
        """Check if a department name is outdated.

        Args:
            dept_name: Name of the department

        Returns:
            True if the department is known to be outdated
        """
        return dept_name in self.outdated_departments
