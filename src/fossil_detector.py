"""Fossil clause detector - identifies outdated/invalid clauses"""

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

from src.document_parser import Document, DocumentSection
from src.text_preprocessor import TextPreprocessor


class FossilLevel(Enum):
    """Level of fossil status"""
    LIVING = "living"           # Still valid
    QUESTIONABLE = "questionable"  # May be outdated
    PARTIAL_FOSSIL = "partial_fossil"  # Partially outdated
    COMPLETE_FOSSIL = "complete_fossil"  # Completely outdated


@dataclass
class FossilScore:
    """Represents the fossil score of a clause on 0-100 scale"""
    score: int  # 0 (living) to 100 (complete fossil)
    breakdown: dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        self.score = min(max(self.score, 0), 100)


@dataclass
class FossilAnalysis:
    """Result of analyzing a clause for fossil status"""
    section: DocumentSection
    fossil_level: FossilLevel
    fossil_score: float  # 0.0 (living) to 1.0 (complete fossil)
    fossil_score_100: int = 0  # 0-100 scale
    reasons: list[str] = field(default_factory=list)
    cited_refs: list[str] = field(default_factory=list)
    cited_codes: list[str] = field(default_factory=list)


class ReasoningGenerator:
    """Generates human-readable reasoning for fossil detection results"""

    def __init__(self):
        self.refs_info: dict = {}
        self._load_refs_info()

    def _load_refs_info(self):
        """Load reference information for generating accurate reasons"""
        data_dir = Path(__file__).parent.parent / "data"
        refs_file = data_dir / "outdated_references.json"
        if refs_file.exists():
            try:
                with open(refs_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.refs_info = data
            except Exception:
                self.refs_info = {}

    def generate_reason(self, reason_type: str, detail: str, extra: Optional[str] = None) -> str:
        """Generate a formatted reason string"""
        reason = f"{detail}"
        if extra:
            reason += f"：{extra}"
        return reason

    def reason_outdated_law(self, law_name: str) -> str:
        """Generate reason for outdated law reference"""
        law_info = self.refs_info.get("outdated_laws", {}).get(law_name, {})
        note = law_info.get("note", "")
        superseded = law_info.get("superseded_by", "")
        if superseded:
            return f"引用已废止法规「{law_name}」，已被 {superseded} 替代"
        elif note:
            return f"引用已废止法规「{law_name}」，{note}"
        return f"引用已废止法规「{law_name}」"

    def reason_outdated_standard(self, code: str, superseded_by: Optional[str] = None) -> str:
        """Generate reason for outdated standard code"""
        if superseded_by:
            return f"引用已废止标准「{code}」，已被 {superseded_by} 替代"
        return f"引用已废止标准「{code}」"

    def reason_outdated_department(self, dept_name: str) -> str:
        """Generate reason for outdated department name"""
        dept_info = self.refs_info.get("outdated_departments", {}).get(dept_name, {})
        current = dept_info.get("current_name", "")
        if current:
            return f"引用已撤销部门「{dept_name}」，现为 {current}"
        return f"引用已撤销部门「{dept_name}」"

    def reason_fossil_keyword(self, keyword: str) -> str:
        """Generate reason for fossil keyword match"""
        return f"包含化石关键词「{keyword}」"

    def reason_old_year(self, year: int) -> str:
        """Generate reason for old year reference"""
        return f"引用较早年份 {year}，可能已失效"

    def reason_questionable_citation(self, citation: str) -> str:
        """Generate reason for questionable citation"""
        return f"引用可能已变更的文献「{citation}」"


# Known outdated standard codes (partial list for demonstration)
OUTDATED_STANDARDS = {
    "GB/T 19568-2017": {"status": "outdated", "superseded_by": "GB/T 19568-2023"},
    "WS 310-2016": {"status": "outdated", "superseded_by": "WS 310-2022"},
    "YY 0505-2012": {"status": "outdated", "superseded_by": "YY 0505-2022"},
    "GB 9685-2016": {"status": "outdated", "superseded_by": "GB 9685-2023"},
    "JG 81-2019": {"status": "outdated", "superseded_by": "JG 81-2024"},
}

# Known outdated regulations
OUTDATED_LAWS = {
    "医疗机构管理条例": {"year": "2008", "status": "outdated", "note": "新版于2022年修订"},
    "医疗事故处理条例": {"year": "2002", "status": "outdated", "note": "已被《医疗纠纷预防与处理条例》替代"},
    "医院分级管理办法": {"year": "1989", "status": "outdated", "note": "已废止"},
}


class FossilDetector:
    """Detects fossil (outdated but not removed) clauses in documents"""

    # Score weights for different fossil indicators
    SCORE_LAW_REF = 30  # Points for outdated law reference
    SCORE_STANDARD_REF = 40  # Points for outdated standard code
    SCORE_KEYWORD = 20  # Points for fossil keyword
    SCORE_OLD_YEAR = 20  # Points for old year reference
    SCORE_DEPT_REF = 25  # Points for outdated department name

    # Fossil level thresholds (on 0-100 scale)
    LEVEL_COMPLETE = 70
    LEVEL_PARTIAL = 40
    LEVEL_QUESTIONABLE = 20

    def __init__(self, data_dir: Optional[Path] = None):
        self.preprocessor = TextPreprocessor()
        self.reasoning_generator = ReasoningGenerator()
        self.fossil_keywords = []
        self.outdated_refs = {}
        self.outdated_codes = OUTDATED_STANDARDS.copy()
        self._load_data(data_dir)

    def _load_data(self, data_dir: Optional[Path]):
        """Load fossil keywords and outdated references from data files"""
        if data_dir is None:
            data_dir = Path(__file__).parent.parent / "data"

        # Load fossil keywords
        keywords_file = data_dir / "fossil_keywords.json"
        if keywords_file.exists():
            try:
                with open(keywords_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.fossil_keywords = data.get("fossil_keywords", [])
            except Exception:
                pass

        # Load outdated references
        refs_file = data_dir / "outdated_references.json"
        if refs_file.exists():
            try:
                with open(refs_file, "r", encoding="utf-8") as f:
                    self.outdated_refs = json.load(f)
            except Exception:
                pass

    def calculate_fossil_score(self, section: DocumentSection) -> FossilScore:
        """Calculate the fossil score for a section on 0-100 scale"""
        text = section.content
        score_breakdown = {}
        total_score = 0

        # Check for outdated law references
        citations = self.preprocessor.extract_citations(text)
        law_score = 0
        for cite in citations:
            if cite.ref_name:
                outdated_laws = self.outdated_refs.get("outdated_laws", {})
                if cite.ref_name in outdated_laws:
                    law_score = self.SCORE_LAW_REF
                    break
        if law_score > 0:
            score_breakdown["outdated_law"] = law_score
            total_score += law_score

        # Check for outdated standard codes
        standard_codes = self.preprocessor.extract_standard_codes(text)
        standard_score = 0
        for code in standard_codes:
            normalized_code = re.sub(r'[\s\-–]', '', code.upper())
            outdated_standards = self.outdated_refs.get("outdated_standards", {})
            if normalized_code in {re.sub(r'[\s\-–]', '', k.upper()): k for k in self.outdated_codes}.values() or \
               code in self.outdated_codes or \
               normalized_code in outdated_standards:
                standard_score = self.SCORE_STANDARD_REF
                break
        if standard_score > 0:
            score_breakdown["outdated_standard"] = standard_score
            total_score += standard_score

        # Check for outdated department names
        dept_score = 0
        outdated_depts = self.outdated_refs.get("outdated_departments", {})
        for dept in outdated_depts:
            if dept in text:
                dept_score = self.SCORE_DEPT_REF
                break
        if dept_score > 0:
            score_breakdown["outdated_department"] = dept_score
            total_score += dept_score

        # Check for fossil keywords
        keyword_score = 0
        for keyword in self.fossil_keywords:
            if keyword in text:
                keyword_score = self.SCORE_KEYWORD
                break
        if keyword_score > 0:
            score_breakdown["fossil_keyword"] = keyword_score
            total_score += keyword_score

        # Check for old year references
        dates = self.preprocessor.extract_dates(text)
        year_score = 0
        for date in dates:
            year_match = re.search(r'(\d{4})', date)
            if year_match:
                year = int(year_match.group(1))
                if year < 2018:
                    year_score = self.SCORE_OLD_YEAR
                    break
        if year_score > 0:
            score_breakdown["old_year"] = year_score
            total_score += year_score

        return FossilScore(score=min(total_score, 100), breakdown=score_breakdown)

    def analyze_document(self, doc: Document) -> list[FossilAnalysis]:
        """Analyze all sections in a document for fossil status"""
        results = []
        for section in doc.sections:
            analysis = self.analyze_section(section)
            results.append(analysis)
        return results

    def analyze_section(self, section: DocumentSection) -> FossilAnalysis:
        """Analyze a single section for fossil status"""
        text = section.content
        reasons = []
        cited_refs = []
        cited_codes = []

        # Extract citations
        citations = self.preprocessor.extract_citations(text)
        for cite in citations:
            if cite.ref_name:
                cited_refs.append(cite.ref_name)
                outdated_laws = self.outdated_refs.get("outdated_laws", {})
                if cite.ref_name in outdated_laws:
                    reason = self.reasoning_generator.reason_outdated_law(cite.ref_name)
                    reasons.append(reason)

        # Extract standard codes
        standard_codes = self.preprocessor.extract_standard_codes(text)
        outdated_standards = self.outdated_refs.get("outdated_standards", {})
        matched_outdated = {}
        for code in standard_codes:
            cited_codes.append(code)
            normalized_code = re.sub(r'[\s\-–]', '', code.upper())
            matched_key = None
            # Check in OUTDATED_STANDARDS first
            for k in self.outdated_codes:
                if re.sub(r'[\s\-–]', '', k.upper()) == normalized_code:
                    matched_key = k
                    break
            # Check in outdated_standards from JSON
            if not matched_key:
                for k, v in outdated_standards.items():
                    if re.sub(r'[\s\-–]', '', k.upper()) == normalized_code:
                        matched_key = k
                        matched_outdated[code] = v
                        break
            if matched_key:
                superseded = matched_outdated.get(code, {}).get("superseded_by") or \
                            self.outdated_codes.get(matched_key, {}).get("superseded_by", "新版")
                reason = self.reasoning_generator.reason_outdated_standard(code, superseded)
                reasons.append(reason)

        # Check for outdated department names
        outdated_depts = self.outdated_refs.get("outdated_departments", {})
        for dept_name in outdated_depts:
            if dept_name in text:
                reason = self.reasoning_generator.reason_outdated_department(dept_name)
                reasons.append(reason)
                break

        # Check for fossil keywords
        for keyword in self.fossil_keywords:
            if keyword in text:
                reason = self.reasoning_generator.reason_fossil_keyword(keyword)
                reasons.append(reason)
                break

        # Check for date-based obsolescence
        dates = self.preprocessor.extract_dates(text)
        for date in dates:
            year_match = re.search(r'(\d{4})', date)
            if year_match:
                year = int(year_match.group(1))
                if year < 2018:
                    reason = self.reasoning_generator.reason_old_year(year)
                    reasons.append(reason)
                    break

        # Calculate score on 0-100 scale
        fossil_score_obj = self.calculate_fossil_score(section)
        fossil_score_100 = fossil_score_obj.score
        # Convert to 0-1 scale for compatibility
        fossil_score = fossil_score_100 / 100.0

        # Determine fossil level
        if fossil_score_100 >= self.LEVEL_COMPLETE:
            level = FossilLevel.COMPLETE_FOSSIL
        elif fossil_score_100 >= self.LEVEL_PARTIAL:
            level = FossilLevel.PARTIAL_FOSSIL
        elif fossil_score_100 >= self.LEVEL_QUESTIONABLE:
            level = FossilLevel.QUESTIONABLE
        else:
            level = FossilLevel.LIVING

        return FossilAnalysis(
            section=section,
            fossil_level=level,
            fossil_score=fossil_score,
            fossil_score_100=fossil_score_100,
            reasons=reasons,
            cited_refs=cited_refs,
            cited_codes=cited_codes,
        )

    def get_fossil_summary(self, analyses: list[FossilAnalysis]) -> dict:
        """Get summary statistics of fossil analysis"""
        living = sum(1 for a in analyses if a.fossil_level == FossilLevel.LIVING)
        questionable = sum(1 for a in analyses if a.fossil_level == FossilLevel.QUESTIONABLE)
        partial = sum(1 for a in analyses if a.fossil_level == FossilLevel.PARTIAL_FOSSIL)
        complete = sum(1 for a in analyses if a.fossil_level == FossilLevel.COMPLETE_FOSSIL)

        total = len(analyses)
        health_score = int((living / max(total, 1)) * 100)

        return {
            "total_clauses": total,
            "living_count": living,
            "questionable_count": questionable,
            "partial_fossil_count": partial,
            "complete_fossil_count": complete,
            "health_score": health_score,
        }
