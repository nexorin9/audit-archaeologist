"""LLM-enhanced fossil detection module.

This module provides LLM-based secondary confirmation for fossil clause detection,
leveraging GPT-4 and Claude for higher accuracy in identifying outdated regulations.
"""

import json
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from dotenv import load_dotenv

from src.fossil_detector import FossilAnalysis, FossilDetector, FossilLevel
from src.text_preprocessor import TextPreprocessor

load_dotenv()


class LLMProvider(Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class LLMCallStatus(Enum):
    SUCCESS = "success"
    FAILED = "failed"
    DISABLED = "disabled"
    RATE_LIMITED = "rate_limited"


@dataclass
class LLMAnalysisResult:
    """Result from LLM fossil analysis"""
    fossil_level: FossilLevel
    confidence: float  # 0.0 to 1.0
    reasoning: str
    status: LLMCallStatus
    provider: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class HybridAnalysisResult:
    """Combined result from rule engine + LLM analysis"""
    section_title: str
    section_content: str
    rule_fossil_level: FossilLevel
    rule_fossil_score: float
    rule_reasons: list[str]
    llm_result: Optional[LLMAnalysisResult]
    final_level: FossilLevel
    final_score: float
    final_reasons: list[str]


class PromptTemplates:
    """Prompt templates for LLM-based fossil detection"""

    SYSTEM_PROMPT = """你是一位医院制度审计专家，擅长识别医院管理制度文档中的「化石条款」——即已过期、已被替代、但仍保留在文档中未删除的条款。

你需要根据以下信息，判断目标条款是否为「化石条款」：

【判断标准】
1. 化石条款（COMPLETE_FOSSIL）：引用了已废止的法律、标准、部门名称，或包含明显的过期内容
2. 部分化石（PARTIAL_FOSSIL）：条款部分内容已更新，但仍有残余过时内容
3. 存疑（QUESTIONABLE）：难以确定是否过期，需要进一步核实
4. 活条款（LIVING）：仍然是现行有效条款

【评估维度】
- 引用的法律法规是否仍在生效
- 引用的标准号是否有新版发布
- 提及的部门名称是否已变更
- 时间敏感性内容是否已过时
- 整体语境是否表明条款仍在执行"""

    FOSSIL_ANALYSIS_PROMPT = """【待分析条款】
条款编号：{clause_number}
条款标题：{title}
条款内容：
{content}

【规则引擎初步判断】
规则引擎评分：{rule_score}/100
规则引擎判断：{rule_level}
规则引擎理由：{rule_reasons}

请进行独立分析，判断此条款是否为化石条款。"""

    FOSSIL_ANALYSIS_USER = """请仔细阅读上述条款内容，结合【判断标准】和【评估维度】，给出你的判断。

请以JSON格式输出你的分析结果：
{{
    "level": "COMPLETE_FOSSIL|PARTIAL_FOSSIL|QUESTIONABLE|LIVING",
    "confidence": 0.0-1.0之间的置信度分数,
    "reasoning": "判断理由，用中文详细说明",
    "key_indicators": ["关键判断指标列表"],
    "suggested_update": "如果判断为化石，建议如何更新此条款"
}}"""

    CITATION_VALIDATION_PROMPT = """【待验证引用】
条款内容：{content}

在上述条款中检测到以下引用：
{citations}

请验证这些引用是否仍然有效，是否有更新的版本或已被废止。

请以JSON格式输出：
{{
    "valid_citations": ["仍然有效的引用列表"],
    "outdated_citations": [
        {{
            "citation": "过时引用名称",
            "reason": "过时原因",
            "current_replacement": "现行替代引用"
        }}
    ],
    "unknown_citations": ["无法确定的引用列表"]
}}"""

    @classmethod
    def build_fossil_prompt(cls, clause_number: str, title: str, content: str,
                            rule_score: int, rule_level: str, rule_reasons: list[str]) -> tuple[str, str]:
        """Build a complete fossil analysis prompt"""
        system = cls.SYSTEM_PROMPT
        user = cls.FOSSIL_ANALYSIS_PROMPT.format(
            clause_number=clause_number or "未编号",
            title=title or "无标题",
            content=content[:2000],  # Limit content length
            rule_score=rule_score,
            rule_level=rule_level,
            rule_reasons="；".join(rule_reasons) if rule_reasons else "无"
        ) + "\n\n" + cls.FOSSIL_ANALYSIS_USER
        return system, user

    @classmethod
    def build_citation_prompt(cls, content: str, citations: list[str]) -> tuple[str, str]:
        """Build a citation validation prompt"""
        system = cls.SYSTEM_PROMPT
        user = cls.CITATION_VALIDATION_PROMPT.format(
            content=content[:2000],
            citations="\n".join(f"- {c}" for c in citations)
        )
        return system, user


class OpenAIClient:
    """OpenAI API client for fossil analysis"""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model
        self.enabled = bool(self.api_key)

    def analyze(self, system_prompt: str, user_prompt: str) -> dict:
        """Call OpenAI API for analysis"""
        if not self.enabled:
            raise RuntimeError("OpenAI API key not configured")

        try:
            from openai import OpenAI
        except ImportError:
            raise RuntimeError("openai package not installed. Run: pip install openai")

        client = OpenAI(api_key=self.api_key)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1,
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content
        return json.loads(content)


class AnthropicClient:
    """Anthropic Claude API client for fossil analysis"""

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-sonnet-4-20250514"):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        self.model = model
        self.enabled = bool(self.api_key)

    def analyze(self, system_prompt: str, user_prompt: str) -> dict:
        """Call Anthropic Claude API for analysis"""
        if not self.enabled:
            raise RuntimeError("Anthropic API key not configured")

        try:
            from anthropic import Anthropic
        except ImportError:
            raise RuntimeError("anthropic package not installed. Run: pip install anthropic")

        client = Anthropic(api_key=self.api_key)
        response = client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt}
            ]
        )

        content = response.content[0].text
        return json.loads(content)


class ConfidenceCalculator:
    """Calculates confidence score based on various factors"""

    # Factors that increase confidence
    FACTOR_OUTDATED_CITATION = 0.25
    FACTOR_CONSISTENT_RULE_LLM = 0.20
    FACTOR_HIGH_KEYWORD_DENSITY = 0.15
    FACTOR_OLD_YEAR_REFERENCE = 0.15
    FACTOR_CLEAR_CONTEXT = 0.10
    FACTOR_MULTIPLE_INDICATORS = 0.15

    # Factors that decrease confidence
    FACTOR_AMBIGUOUS_LANGUAGE = -0.15
    FACTOR_CONTRADICTING_RULES = -0.20
    FACTOR_RECENT_UPDATE = -0.10
    FACTOR_MISSING_CONTEXT = -0.10

    @classmethod
    def calculate(cls, llm_result: dict, rule_score: int, rule_reasons: list[str],
                  citation_count: int, has_outdated_citation: bool) -> float:
        """Calculate overall confidence score (0.0 to 1.0)"""
        base_confidence = llm_result.get("confidence", 0.5)

        # Adjust based on rule-LLM agreement
        rule_level = cls._score_to_level(rule_score)
        llm_level = cls._string_to_level(llm_result.get("level", ""))

        adjustments = 0.0

        # High rule score + fossil LLM judgment = higher confidence
        if has_outdated_citation:
            adjustments += cls.FACTOR_OUTDATED_CITATION

        # Rule and LLM agree on fossil status
        if cls._levels_agree(rule_level, llm_level):
            adjustments += cls.FACTOR_CONSISTENT_RULE_LLM
        elif rule_level == FossilLevel.LIVING and llm_level != FossilLevel.LIVING:
            adjustments += cls.FACTOR_CONTRADICTING_RULES

        # Multiple indicators from rule engine
        if len(rule_reasons) >= 3:
            adjustments += cls.FACTOR_MULTIPLE_INDICATORS
        elif len(rule_reasons) >= 2:
            adjustments += cls.FACTOR_HIGH_KEYWORD_DENSITY

        # Ambiguous language in LLM response
        reasoning = llm_result.get("reasoning", "")
        if any(word in reasoning for word in ["可能", "也许", "不确定", "存疑"]):
            adjustments += cls.FACTOR_AMBIGUOUS_LANGUAGE

        # Recent year references decrease confidence in fossil judgment
        if any(year in reasoning for year in ["2020", "2021", "2022", "2023", "2024"]):
            adjustments += cls.FACTOR_RECENT_UPDATE

        final = base_confidence + adjustments
        return max(0.0, min(1.0, final))

    @staticmethod
    def _score_to_level(score: int) -> FossilLevel:
        """Convert numeric score to FossilLevel"""
        if score >= 70:
            return FossilLevel.COMPLETE_FOSSIL
        elif score >= 40:
            return FossilLevel.PARTIAL_FOSSIL
        elif score >= 20:
            return FossilLevel.QUESTIONABLE
        return FossilLevel.LIVING

    @staticmethod
    def _string_to_level(level_str: str) -> FossilLevel:
        """Convert string to FossilLevel"""
        mapping = {
            "COMPLETE_FOSSIL": FossilLevel.COMPLETE_FOSSIL,
            "PARTIAL_FOSSIL": FossilLevel.PARTIAL_FOSSIL,
            "QUESTIONABLE": FossilLevel.QUESTIONABLE,
            "LIVING": FossilLevel.LIVING,
        }
        return mapping.get(level_str, FossilLevel.QUESTIONABLE)

    @staticmethod
    def _levels_agree(level1: FossilLevel, level2: FossilLevel) -> bool:
        """Check if two levels agree on fossil status"""
        if level1 == level2:
            return True
        # Both indicate some level of fossil
        fossil_levels = {FossilLevel.COMPLETE_FOSSIL, FossilLevel.PARTIAL_FOSSIL}
        return level1 in fossil_levels and level2 in fossil_levels


class LLMDisabledMode:
    """Fallback mode when LLM is disabled or unavailable"""

    @staticmethod
    def get_disabled_result(analysis: FossilAnalysis) -> LLMAnalysisResult:
        """Return a disabled result based on rule engine output"""
        return LLMAnalysisResult(
            fossil_level=analysis.fossil_level,
            confidence=0.0,
            reasoning="LLM已禁用，仅使用规则引擎判断",
            status=LLMCallStatus.DISABLED,
            provider=None,
            error_message=None
        )

    @staticmethod
    def get_error_result(error: Exception, analysis: FossilAnalysis) -> LLMAnalysisResult:
        """Return an error result when LLM call fails"""
        return LLMAnalysisResult(
            fossil_level=analysis.fossil_level,
            confidence=0.0,
            reasoning=f"LLM调用失败，回退到规则引擎判断：{str(error)}",
            status=LLMCallStatus.FAILED,
            provider=None,
            error_message=str(error)
        )


class LLMFossilEnhancer:
    """Enhances fossil detection using LLM (GPT-4 / Claude) for secondary confirmation"""

    def __init__(self, provider: str = "openai", model: str = None,
                 api_key: str = None, enabled: bool = True):
        """
        Initialize LLM enhancer

        Args:
            provider: "openai" or "anthropic"
            model: Model name (defaults to gpt-4 for OpenAI, claude-sonnet for Anthropic)
            api_key: API key (reads from env if not provided)
            enabled: Whether LLM is enabled
        """
        self.provider = LLMProvider(provider.lower())
        self.enabled = enabled and bool(api_key or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY"))

        self.openai_client: Optional[OpenAIClient] = None
        self.anthropic_client: Optional[AnthropicClient] = None

        if self.enabled:
            if self.provider == LLMProvider.OPENAI:
                model = model or "gpt-4"
                self.openai_client = OpenAIClient(api_key=api_key, model=model)
            else:
                model = model or "claude-sonnet-4-20250514"
                self.anthropic_client = AnthropicClient(api_key=api_key, model=model)

        self.confidence_calc = ConfidenceCalculator()
        self.preprocessor = TextPreprocessor()

    def enhance_analysis(self, analysis: FossilAnalysis) -> LLMAnalysisResult:
        """
        Enhance a rule-engine fossil analysis with LLM secondary confirmation

        Args:
            analysis: The initial fossil analysis from rule engine

        Returns:
            LLMAnalysisResult with LLM confirmation
        """
        if not self.enabled:
            return LLMDisabledMode.get_disabled_result(analysis)

        section = analysis.section
        clause_number = section.clause_number or "未编号"
        title = section.title or "无标题"
        content = section.content

        # Build prompt
        system_prompt, user_prompt = PromptTemplates.build_fossil_prompt(
            clause_number=clause_number,
            title=title,
            content=content,
            rule_score=analysis.fossil_score_100,
            rule_level=analysis.fossil_level.value,
            rule_reasons=analysis.reasons
        )

        # Call LLM
        try:
            if self.provider == LLMProvider.OPENAI:
                llm_result = self.openai_client.analyze(system_prompt, user_prompt)
                provider_name = "openai"
            else:
                llm_result = self.anthropic_client.analyze(system_prompt, user_prompt)
                provider_name = "anthropic"

            # Calculate confidence
            has_outdated = any(
                keyword in content for keyword in
                ["废止", "失效", "已废止", "已失效", "过时", "旧版"]
            )
            confidence = self.confidence_calc.calculate(
                llm_result=llm_result,
                rule_score=analysis.fossil_score_100,
                rule_reasons=analysis.reasons,
                citation_count=len(analysis.cited_refs) + len(analysis.cited_codes),
                has_outdated_citation=has_outdated
            )

            # Convert LLM level string to FossilLevel
            llm_level = self.confidence_calc._string_to_level(
                llm_result.get("level", "QUESTIONABLE")
            )

            return LLMAnalysisResult(
                fossil_level=llm_level,
                confidence=confidence,
                reasoning=llm_result.get("reasoning", ""),
                status=LLMCallStatus.SUCCESS,
                provider=provider_name,
                error_message=None
            )

        except Exception as e:
            return LLMDisabledMode.get_error_result(e, analysis)

    def enhance_batch(self, analyses: list[FossilAnalysis],
                      progress_callback=None) -> list[LLMAnalysisResult]:
        """
        Enhance multiple analyses with LLM

        Args:
            analyses: List of fossil analyses from rule engine
            progress_callback: Optional callback(current, total) for progress updates

        Returns:
            List of LLM analysis results
        """
        results = []
        total = len(analyses)

        for i, analysis in enumerate(analyses):
            result = self.enhance_analysis(analysis)
            results.append(result)

            if progress_callback:
                progress_callback(i + 1, total)

        return results


class HybridDetector:
    """
    Combines rule-based detection with LLM enhancement for accurate fossil identification.
    """

    def __init__(self, llm_enabled: bool = True, provider: str = "openai",
                 model: str = None, api_key: str = None):
        """
        Initialize hybrid detector

        Args:
            llm_enabled: Whether to enable LLM enhancement
            provider: LLM provider ("openai" or "anthropic")
            model: LLM model name
            api_key: LLM API key
        """
        self.rule_detector = FossilDetector()
        self.llm_enhancer = LLMFossilEnhancer(
            provider=provider,
            model=model,
            api_key=api_key,
            enabled=llm_enabled
        )
        self.llm_enabled = llm_enabled and self.llm_enhancer.enabled

    def analyze_section(self, section) -> HybridAnalysisResult:
        """
        Analyze a single section with both rule engine and LLM

        Args:
            section: DocumentSection to analyze

        Returns:
            HybridAnalysisResult with combined analysis
        """
        # Step 1: Rule engine analysis
        rule_result = self.rule_detector.analyze_section(section)

        # Step 2: LLM enhancement
        llm_result = None
        if self.llm_enabled:
            llm_result = self.llm_enhancer.enhance_analysis(rule_result)

        # Step 3: Combine results
        final_level, final_score, final_reasons = self._combine_results(
            rule_result, llm_result
        )

        return HybridAnalysisResult(
            section_title=section.title,
            section_content=section.content,
            rule_fossil_level=rule_result.fossil_level,
            rule_fossil_score=rule_result.fossil_score,
            rule_reasons=rule_result.reasons,
            llm_result=llm_result,
            final_level=final_level,
            final_score=final_score,
            final_reasons=final_reasons
        )

    def analyze_document(self, doc) -> list[HybridAnalysisResult]:
        """Analyze all sections in a document"""
        results = []
        for section in doc.sections:
            result = self.analyze_section(section)
            results.append(result)
        return results

    def _combine_results(self, rule_result: FossilAnalysis,
                         llm_result: Optional[LLMAnalysisResult]) -> tuple[FossilLevel, float, list[str]]:
        """
        Combine rule engine and LLM results to determine final fossil status

        Strategy:
        - If LLM is disabled, use rule engine result
        - If LLM confidence is high (>= 0.7), trust LLM
        - If LLM confidence is medium (0.4-0.7), use weighted average
        - If LLM confidence is low (< 0.4), trust rule engine
        """
        if llm_result is None or llm_result.status != LLMCallStatus.SUCCESS:
            # No LLM result, use rule engine
            return rule_result.fossil_level, rule_result.fossil_score, rule_result.reasons

        confidence = llm_result.confidence

        if confidence >= 0.7:
            # High confidence in LLM, use its judgment
            final_level = llm_result.fossil_level
            final_score = confidence
            final_reasons = rule_result.reasons + [f"[LLM确认] {llm_result.reasoning}"]
        elif confidence >= 0.4:
            # Medium confidence, weighted average
            # Calculate weighted score
            rule_score = rule_result.fossil_score
            llm_score = 1.0 if llm_result.fossil_level != FossilLevel.LIVING else 0.0
            weighted_score = (rule_score * 0.4 + llm_score * confidence * 0.6)

            final_level = self._score_to_level(weighted_score)
            final_score = weighted_score
            final_reasons = rule_result.reasons + [f"[LLM辅助] {llm_result.reasoning}"]
        else:
            # Low confidence in LLM, trust rule engine
            final_level = rule_result.fossil_level
            final_score = rule_result.fossil_score
            final_reasons = rule_result.reasons + [f"[规则优先] LLM置信度低({confidence:.2f})，以规则引擎为准"]

        return final_level, final_score, final_reasons

    @staticmethod
    def _score_to_level(score: float) -> FossilLevel:
        """Convert 0-1 score to FossilLevel"""
        if score >= 0.7:
            return FossilLevel.COMPLETE_FOSSIL
        elif score >= 0.4:
            return FossilLevel.PARTIAL_FOSSIL
        elif score >= 0.2:
            return FossilLevel.QUESTIONABLE
        return FossilLevel.LIVING

    def get_summary(self, results: list[HybridAnalysisResult]) -> dict:
        """Get summary statistics from hybrid analysis results"""
        living = sum(1 for r in results if r.final_level == FossilLevel.LIVING)
        questionable = sum(1 for r in results if r.final_level == FossilLevel.QUESTIONABLE)
        partial = sum(1 for r in results if r.final_level == FossilLevel.PARTIAL_FOSSIL)
        complete = sum(1 for r in results if r.final_level == FossilLevel.COMPLETE_FOSSIL)

        total = len(results)
        health_score = int((living / max(total, 1)) * 100)

        llm_used = sum(1 for r in results if r.llm_result is not None and r.llm_result.status == LLMCallStatus.SUCCESS)
        llm_failed = sum(1 for r in results if r.llm_result is not None and r.llm_result.status == LLMCallStatus.FAILED)

        return {
            "total_clauses": total,
            "living_count": living,
            "questionable_count": questionable,
            "partial_fossil_count": partial,
            "complete_fossil_count": complete,
            "health_score": health_score,
            "llm_analyses_success": llm_used,
            "llm_analyses_failed": llm_failed,
            "llm_enabled": self.llm_enabled
        }
