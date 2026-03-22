"""Version comparison engine for document diff analysis"""

import difflib
import re
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

from src.document_parser import Document


class ChangeType(Enum):
    """Types of changes between document versions"""
    UNCHANGED = "unchanged"
    ADDED = "added"
    DELETED = "deleted"
    MODIFIED = "modified"


@dataclass
class ClauseChange:
    """Represents a change to a single clause"""
    clause_number: Optional[str]
    change_type: ChangeType
    old_content: str = ""
    new_content: str = ""
    similarity: float = 1.0


class DiffEngine:
    """Uses difflib to compute text similarity between documents"""

    def diff_text(self, text1: str, text2: str) -> list:
        """
        Compute detailed diff between two texts using difflib.
        Returns a list of diff tuples (tag, i1, i2, j1, j2).
        """
        return list(difflib.Differ().compare(text1.splitlines(keepends=True), text2.splitlines(keepends=True)))

    def unified_diff(self, text1: str, text2: str, from_file: str = "", to_file: str = "") -> str:
        """Generate unified diff format string"""
        return difflib.unified_diff(
            text1.splitlines(keepends=True),
            text2.splitlines(keepends=True),
            fromfile=from_file,
            tofile=to_file,
        )


class SimilarityScorer:
    """Calculates overall document similarity score (0-100%)"""

    def __init__(self):
        self.diff_engine = DiffEngine()

    def score_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity between two texts.
        Returns a value between 0.0 and 1.0 (100% = identical).
        """
        return difflib.SequenceMatcher(None, text1, text2).ratio()

    def score_sections(self, sections1: list, sections2: list) -> float:
        """
        Calculate similarity between two lists of document sections.
        Uses weighted average based on content length.
        """
        if not sections1 and not sections2:
            return 1.0
        if not sections1 or not sections2:
            return 0.0

        total_weight = 0.0
        weighted_similarity = 0.0

        # Match sections by clause number
        sections1_by_num = {s.clause_number: s for s in sections1 if s.clause_number}
        sections2_by_num = {s.clause_number: s for s in sections2 if s.clause_number}

        all_clause_nums = set(sections1_by_num.keys()) | set(sections2_by_num.keys())

        for clause_num in all_clause_nums:
            s1 = sections1_by_num.get(clause_num)
            s2 = sections2_by_num.get(clause_num)

            if s1 and s2:
                sim = self.score_similarity(s1.content, s2.content)
                weight = len(s1.content) + len(s2.content)
                weighted_similarity += sim * weight
                total_weight += weight
            elif s1:
                total_weight += len(s1.content)
            elif s2:
                total_weight += len(s2.content)

        if total_weight == 0:
            return 1.0
        return weighted_similarity / total_weight


class ChangeDetector:
    """Detects added, deleted, and modified clauses between document versions"""

    def __init__(self, similarity_threshold: float = 0.8):
        self.similarity_threshold = similarity_threshold
        self.similarity_scorer = SimilarityScorer()

    def detect_changes(
        self, old_sections: list, new_sections: list
    ) -> tuple[list[ClauseChange], "ChangeSummary"]:
        """
        Detect changes between two lists of document sections.
        Returns tuple of (changes list, change summary).
        """
        old_by_clause = {s.clause_number: s for s in old_sections if s.clause_number}
        new_by_clause = {s.clause_number: s for s in new_sections if s.clause_number}

        all_clause_numbers = set(old_by_clause.keys()) | set(new_by_clause.keys())
        changes = []
        summary = ChangeSummary()

        for clause_num in sorted(all_clause_numbers, key=self._clause_sort_key):
            old_section = old_by_clause.get(clause_num)
            new_section = new_by_clause.get(clause_num)

            if old_section and new_section:
                # Both exist - check if modified
                similarity = self.similarity_scorer.score_similarity(
                    old_section.content, new_section.content
                )
                if similarity < self.similarity_threshold:
                    changes.append(
                        ClauseChange(
                            clause_number=clause_num,
                            change_type=ChangeType.MODIFIED,
                            old_content=old_section.content,
                            new_content=new_section.content,
                            similarity=similarity,
                        )
                    )
                    summary.modified_count += 1
                else:
                    summary.unchanged_count += 1
            elif old_section and not new_section:
                # Deleted
                changes.append(
                    ClauseChange(
                        clause_number=clause_num,
                        change_type=ChangeType.DELETED,
                        old_content=old_section.content,
                        new_content="",
                        similarity=0.0,
                    )
                )
                summary.deleted_count += 1
            elif not old_section and new_section:
                # Added
                changes.append(
                    ClauseChange(
                        clause_number=clause_num,
                        change_type=ChangeType.ADDED,
                        old_content="",
                        new_content=new_section.content,
                        similarity=0.0,
                    )
                )
                summary.added_count += 1

        return changes, summary

    def _clause_sort_key(self, clause_num: str) -> tuple:
        """Generate sort key for clause numbers"""
        if not clause_num:
            return (0, 0, 0)
        parts = re.findall(r"\d+", clause_num)
        if parts:
            return tuple(int(p) for p in parts)
        return (0, 0, 0)


class ChangeSummary:
    """Summary of changes between two document versions"""

    def __init__(self):
        self.added_count: int = 0
        self.deleted_count: int = 0
        self.modified_count: int = 0
        self.unchanged_count: int = 0

    @property
    def total_changes(self) -> int:
        return self.added_count + self.deleted_count + self.modified_count

    def generate_summary_text(self) -> str:
        """Generate human-readable summary text"""
        parts = []
        if self.added_count > 0:
            parts.append(f"新增 {self.added_count} 条")
        if self.deleted_count > 0:
            parts.append(f"删除 {self.deleted_count} 条")
        if self.modified_count > 0:
            parts.append(f"修改 {self.modified_count} 条")
        if self.unchanged_count > 0:
            parts.append(f"未变 {self.unchanged_count} 条")
        return "，".join(parts) if parts else "无变更"

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "added_count": self.added_count,
            "deleted_count": self.deleted_count,
            "modified_count": self.modified_count,
            "unchanged_count": self.unchanged_count,
            "total_changes": self.total_changes,
            "summary_text": self.generate_summary_text(),
        }


class VersionComparison:
    """Result of comparing two document versions"""

    def __init__(self, old_doc: Document, new_doc: Document):
        self.old_doc = old_doc
        self.new_doc = new_doc
        self.changes: list[ClauseChange] = []
        self.summary = ChangeSummary()
        self.overall_similarity: float = 1.0


class VersionComparator:
    """Compares two versions of a document to find changes"""

    def __init__(self):
        self.change_detector = ChangeDetector()
        self.similarity_scorer = SimilarityScorer()
        self.diff_engine = DiffEngine()

    def compare(self, old_doc: Document, new_doc: Document) -> VersionComparison:
        """Compare two document versions"""
        old_sections = old_doc.sections
        new_sections = new_doc.sections

        changes, summary = self.change_detector.detect_changes(old_sections, new_sections)

        overall_similarity = self.similarity_scorer.score_sections(old_sections, new_sections)

        comparison = VersionComparison(old_doc, new_doc)
        comparison.changes = changes
        comparison.summary = summary
        comparison.overall_similarity = overall_similarity

        return comparison

    def compare_with_diff(
        self, old_doc: Document, new_doc: Document
    ) -> tuple[VersionComparison, str]:
        """
        Compare two documents and return version comparison along with unified diff.
        """
        comparison = self.compare(old_doc, new_doc)
        unified = "".join(
            self.diff_engine.unified_diff(old_doc.content, new_doc.content)
        )
        return comparison, unified
