"""Archaeologist notes generator - LLM-generated vivid analysis reports in archaeologist style.

This module provides:
- ArchaeologistNotes: Anthropomorphic archaeological narrative notes
- ExcavationDiary: Diary-style discovery narration
- FossilStoryTeller: Story of each fossil clause's origins
- RecommendationGenerator: Management recommendations from archaeological perspective
- NotesPromptTemplate: Prompt templates for generating content
- AsyncReportGenerator: Async content generation with progress tracking
"""

import asyncio
import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Callable, Awaitable

from dotenv import load_dotenv

from src.fossil_detector import FossilAnalysis, FossilLevel
from src.timeline_builder import DocumentTimeline, TimelineNode
from src.llm_enhancer import LLMProvider, LLMCallStatus, AnthropicClient, OpenAIClient

load_dotenv()


class NotesPromptTemplate:
    """Prompt templates for generating archaeologist-style notes"""

    SYSTEM_PROMPT = """你是一位资深考古学家，专门从事"制度考古"——对医院管理制度文档进行文本考古分析。

在你的眼中，每一份制度文档都像是一座古老的文明遗迹。条款是这座文明的"法律条文"，有些条款历经千年仍然有效（活制度），有些条款则已经成为了"化石"——虽然存在，但早已失去了生命力。

你的任务是用生动、形象的考古学家笔记风格，描述你在"挖掘"这些制度文档时的发现。
风格要求：
- 拟人化：将制度条款当作"活着的"或"已经死亡的"历史遗迹来描述
- 叙事性：像写考古日记一样，有场景、有发现、有思考
- 专业性：体现考古学的严谨和洞察力
- 洞察性：能从表面文字看到深层的管理意涵
- 建议性：最终要给出实际可行的管理建议

注意：请使用中文输出。"""

    EXCAVATION_DIARY_PROMPT = """【任务】为医院的制度文档审计工作撰写一篇考古日记。

【背景信息】
审计项目：{document_name}
审计日期：{analysis_date}
化石条款数量：{fossil_count}
活制度数量：{living_count}
制度健康度：{health_score}%

【你的观察】
这次审计共检查了 {total_clauses} 个条款。其中发现：
- 完全化石（已完全失效）：{complete_fossil} 个
- 部分化石（部分内容过时）：{partial_fossil} 个
- 存疑条款：{questionable} 个
- 现行有效：{living} 个

请以考古学家的第一人称视角，用生动有趣的语言描述这次"发掘"工作的过程和感受。

请用以下格式撰写日记：

## 📅 考古日记 - {date}

### 🔦 开始挖掘

[描述你开始这项工作的情景，对医院制度文档的第一印象]

### 🏛️ 主要发现

[描述你发现的主要化石条款，它们为什么会成为"化石"？]
[可以选取 2-3 个最有代表性的化石条款进行详细描述]

### 💡 思考与洞察

[你对这些化石条款背后原因的分析]
[为什么它们会被保留下来？反映了什么管理问题？]

### 📋 挖掘报告摘要

{fossil_summary}

请用 Markdown 格式输出。"""

    FOSSIL_STORY_PROMPT = """【任务】为以下化石条款撰写一篇"来历故事"。

【条款信息】
条款编号：{clause_number}
条款标题：{title}
条款内容：
{content}

【化石判断】
化石程度评分：{fossil_score}/100
化石级别：{fossil_level}
判断理由：
{reasons}

【被引用的标准/法规】
{references}

请以考古学家的视角，为这个条款撰写一段"来历故事"。故事应该：
1. 推断这个条款可能在什么历史背景下被写入
2. 分析它为什么会成为"化石"（被废止、被替代、还是被遗忘）
3. 描述它被发现时的状态（完好无损地被保存在文档中）
4. 思考为什么它没有被及时删除

请用生动有趣的语言，300-500字左右。

请用 Markdown 格式输出。"""

    RECOMMENDATION_PROMPT = """【任务】基于考古发现，为医院管理制度优化提供建议。

【考古发现摘要】
检查文档：{documents}
总条款数：{total_clauses}
化石条款数：{fossil_count}
健康度评分：{health_score}/100

【发现的典型问题】
{typical_problems}

【时间轴洞察（如果有）】
{timeline_insights}

请以资深管理顾问和考古学家的双重身份，给出管理建议。

建议应该：
1. 区分短期（立即可做）和长期（系统性改进）建议
2. 针对不同受众：信息科、医务处、院领导
3. 既要解决问题，也要预防问题再次发生
4. 考虑实施难度和优先级

请用 Markdown 格式输出，包含：
- 执行摘要
- 短期行动建议（1-3个月）
- 中期改进计划（3-12个月）
- 长期制度建设（1年以上）
- 预期收益"""

    @classmethod
    def build_diary_prompt(
        cls,
        document_name: str,
        analysis_date: str,
        fossil_count: int,
        living_count: int,
        health_score: int,
        total_clauses: int,
        complete_fossil: int,
        partial_fossil: int,
        questionable: int,
        living: int,
        fossil_summary: str,
    ) -> tuple[str, str]:
        """Build excavation diary prompt"""
        system = cls.SYSTEM_PROMPT
        user = cls.EXCAVATION_DIARY_PROMPT.format(
            document_name=document_name,
            analysis_date=analysis_date,
            fossil_count=fossil_count,
            living_count=living_count,
            health_score=health_score,
            total_clauses=total_clauses,
            complete_fossil=complete_fossil,
            partial_fossil=partial_fossil,
            questionable=questionable,
            living=living,
            fossil_summary=fossil_summary,
            date=datetime.now().strftime("%Y-%m-%d"),
        )
        return system, user

    @classmethod
    def build_fossil_story_prompt(
        cls,
        clause_number: str,
        title: str,
        content: str,
        fossil_score: int,
        fossil_level: str,
        reasons: list[str],
        references: str,
    ) -> tuple[str, str]:
        """Build fossil story prompt"""
        system = cls.SYSTEM_PROMPT
        user = cls.FOSSIL_STORY_PROMPT.format(
            clause_number=clause_number or "未编号",
            title=title or "无标题",
            content=content[:500],  # Limit content length
            fossil_score=fossil_score,
            fossil_level=fossil_level,
            reasons="\n".join(f"- {r}" for r in reasons) if reasons else "无明确理由",
            references=references or "无标准/法规引用",
        )
        return system, user

    @classmethod
    def build_recommendation_prompt(
        cls,
        documents: list[str],
        total_clauses: int,
        fossil_count: int,
        health_score: int,
        typical_problems: str,
        timeline_insights: str,
    ) -> tuple[str, str]:
        """Build recommendation prompt"""
        system = cls.SYSTEM_PROMPT
        user = cls.RECOMMENDATION_PROMPT.format(
            documents=", ".join(documents),
            total_clauses=total_clauses,
            fossil_count=fossil_count,
            health_score=health_score,
            typical_problems=typical_problems,
            timeline_insights=timeline_insights or "本次未提供时间轴分析",
        )
        return system, user


@dataclass
class ArchaeologistNote:
    """Single archaeologist note entry"""
    note_type: str  # "diary" | "fossil_story" | "recommendation"
    content: str
    metadata: dict = field(default_factory=dict)
    generated_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ExcavationDiary:
    """Excavation diary containing the narrative of the archaeological process"""
    title: str
    date: str
    content: str
    summary: str
    key_findings: list[str] = field(default_factory=list)


@dataclass
class FossilStory:
    """Story of a fossil clause's origins and discovery"""
    clause_number: str
    title: str
    story: str
    fossil_score: int
    fossil_level: str


@dataclass
class ManagementRecommendation:
    """Management recommendations from archaeological perspective"""
    summary: str
    short_term: list[str] = field(default_factory=list)
    medium_term: list[str] = field(default_factory=list)
    long_term: list[str] = field(default_factory=list)
    benefits: str = ""


@dataclass
class AsyncReportResult:
    """Result from async report generation"""
    diary: Optional[ExcavationDiary] = None
    fossil_stories: list[FossilStory] = field(default_factory=list)
    recommendations: Optional[ManagementRecommendation] = None
    notes: list[ArchaeologistNote] = field(default_factory=list)
    success: bool = True
    error: Optional[str] = None


class LLMNotesClient:
    """Async LLM client wrapper for notes generation"""

    def __init__(self, provider: str = "openai", model: str = None, api_key: str = None):
        self.provider = LLMProvider(provider.lower())
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        self.enabled = bool(self.api_key)

        if not self.enabled:
            self._client = None
            return

        if self.provider == LLMProvider.OPENAI:
            model = model or "gpt-4"
            self._client = OpenAIClient(api_key=api_key, model=model)
        else:
            model = model or "claude-sonnet-4-20250514"
            self._client = AnthropicClient(api_key=api_key, model=model)

    def is_enabled(self) -> bool:
        return self.enabled

    def _call_sync(self, system_prompt: str, user_prompt: str) -> dict:
        """Call LLM synchronously (for thread pool execution)"""
        if not self.enabled:
            raise RuntimeError("LLM not enabled")

        try:
            if self.provider == LLMProvider.OPENAI:
                return self._client.analyze(system_prompt, user_prompt)
            else:
                return self._client.analyze(system_prompt, user_prompt)
        except Exception as e:
            # Return error structure
            return {"error": str(e), "content": None}

    async def generate_async(
        self,
        system_prompt: str,
        user_prompt: str,
        executor: ThreadPoolExecutor,
    ) -> Optional[str]:
        """Generate content asynchronously using thread pool"""
        if not self.enabled:
            return None

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            executor,
            self._call_sync,
            system_prompt,
            user_prompt,
        )

        if "error" in result:
            raise RuntimeError(result["error"])

        # For text generation (non-JSON), extract content directly
        content = result.get("content") or result.get("reasoning", "")
        if not content and "choices" in result:
            content = result["choices"][0]["message"]["content"]
        return content


class ExcavationDiaryGenerator:
    """Generates excavation diary in archaeologist style"""

    def __init__(self, llm_client: LLMNotesClient):
        self.llm_client = llm_client

    def generate_sync(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline = None,
    ) -> ExcavationDiary:
        """Generate excavation diary synchronously"""
        if not self.llm_client.is_enabled():
            return self._generate_mock_diary(document_names, analyses)

        # Collect statistics
        all_analyses = []
        for analyses_list in analyses.values():
            all_analyses.extend(analyses_list)

        fossil_analyses = [a for a in all_analyses if a.fossil_level != FossilLevel.LIVING]
        living_analyses = [a for a in all_analyses if a.fossil_level == FossilLevel.LIVING]
        complete_fossils = [a for a in fossil_analyses if a.fossil_level == FossilLevel.COMPLETE_FOSSIL]
        partial_fossils = [a for a in fossil_analyses if a.fossil_level == FossilLevel.PARTIAL_FOSSIL]
        questionable = [a for a in fossil_analyses if a.fossil_level == FossilLevel.QUESTIONABLE]

        health_score = int((len(living_analyses) / max(len(all_analyses), 1)) * 100)
        doc_name = ", ".join(document_names[:3]) + ("..." if len(document_names) > 3 else "")

        # Generate fossil summary text
        fossil_summary = self._generate_fossil_summary(fossil_analyses, complete_fossils, partial_fossils)

        # Build prompt
        system, user = NotesPromptTemplate.build_diary_prompt(
            document_name=doc_name,
            analysis_date=datetime.now().strftime("%Y-%m-%d"),
            fossil_count=len(fossil_analyses),
            living_count=len(living_analyses),
            health_score=health_score,
            total_clauses=len(all_analyses),
            complete_fossil=len(complete_fossils),
            partial_fossil=len(partial_fossils),
            questionable=len(questionable),
            living=len(living_analyses),
            fossil_summary=fossil_summary,
        )

        # Call LLM
        content = self._call_llm_sync(system, user)
        if content is None:
            return self._generate_mock_diary(document_names, analyses)

        # Parse content
        return self._parse_diary_content(content, doc_name, fossil_analyses)

    def _generate_mock_diary(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
    ) -> ExcavationDiary:
        """Generate a mock diary when LLM is not available"""
        all_analyses = []
        for analyses_list in analyses.values():
            all_analyses.extend(analyses_list)

        fossil_analyses = [a for a in all_analyses if a.fossil_level != FossilLevel.LIVING]
        health_score = int((len(all_analyses) - len(fossil_analyses)) / max(len(all_analyses), 1) * 100)

        content = f"""## 📅 考古日记 - {datetime.now().strftime("%Y-%m-%d")}

### 🔦 开始挖掘

我开始了对 **{", ".join(document_names[:2])}** 等制度文档的考古挖掘工作。
当我轻轻拂去岁月的尘埃，一幅医院管理制度演进的历史画卷逐渐展现在眼前。

### 🏛️ 主要发现

经过仔细的发掘，我发现了 **{len(fossil_analyses)}** 个化石条款。
它们如同沉睡千年的文物，在现代医院管理中依然存在，却早已失去了生命力。

### 💡 思考与洞察

这些化石条款的存在并非偶然。它们反映了医院管理制度演进过程中的一些典型问题：
- 新旧制度衔接不畅
- 制度废止后缺乏清理机制
- 多部门协作时的管理盲区

### 📋 挖掘报告摘要

制度健康度评分：**{health_score}**/100
"""

        return ExcavationDiary(
            title=f"考古日记 - {datetime.now().strftime('%Y-%m-%d')}",
            date=datetime.now().strftime("%Y-%m-%d"),
            content=content,
            summary=f"发现{len(fossil_analyses)}个化石条款，制度健康度{health_score}%",
            key_findings=[f"发现{len(fossil_analyses)}个化石条款"],
        )

    def _generate_fossil_summary(
        self,
        fossil_analyses: list[FossilAnalysis],
        complete_fossils: list[FossilAnalysis],
        partial_fossils: list[FossilAnalysis],
    ) -> str:
        """Generate a text summary of fossil findings"""
        if not fossil_analyses:
            return "本次审计未发现化石条款。"

        lines = []
        for i, a in enumerate(fossil_analyses[:5], 1):
            level_emoji = {
                FossilLevel.COMPLETE_FOSSIL: "💀",
                FossilLevel.PARTIAL_FOSSIL: "🏛️",
                FossilLevel.QUESTIONABLE: "❓",
            }.get(a.fossil_level, "")
            lines.append(f"{i}. {level_emoji} {a.section.clause_number or '条款'}: {a.reasons[0] if a.reasons else '原因不明'}")

        if len(fossil_analyses) > 5:
            lines.append(f"...及其他{len(fossil_analyses) - 5}个化石条款")

        return "\n".join(lines)

    def _call_llm_sync(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Call LLM synchronously"""
        if not self.llm_client.is_enabled():
            return None

        try:
            import openai
        except ImportError:
            return None

        client = openai.OpenAI(api_key=self.llm_client.api_key)
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
        )
        return response.choices[0].message.content

    def _parse_diary_content(self, content: str, doc_name: str, fossil_analyses: list[FossilAnalysis]) -> ExcavationDiary:
        """Parse LLM output into ExcavationDiary structure"""
        # Extract key findings from content
        key_findings = []
        for a in fossil_analyses[:3]:
            if a.reasons:
                key_findings.append(f"{a.section.clause_number or '条款'}: {a.reasons[0]}")

        return ExcavationDiary(
            title=f"考古日记 - {datetime.now().strftime('%Y-%m-%d')}",
            date=datetime.now().strftime("%Y-%m-%d"),
            content=content,
            summary=f"对 {doc_name} 的考古挖掘完成",
            key_findings=key_findings,
        )


class FossilStoryTeller:
    """Generates story for each fossil clause"""

    def __init__(self, llm_client: LLMNotesClient):
        self.llm_client = llm_client

    def generate_story_sync(self, analysis: FossilAnalysis) -> FossilStory:
        """Generate fossil story synchronously"""
        section = analysis.section

        # Build references string
        references = []
        if analysis.cited_refs:
            references.extend(analysis.cited_refs)
        if analysis.cited_codes:
            references.extend(analysis.cited_codes)
        references_str = ", ".join(references) if references else "无"

        if not self.llm_client.is_enabled():
            return self._generate_mock_story(analysis, references_str)

        system, user = NotesPromptTemplate.build_fossil_story_prompt(
            clause_number=section.clause_number or "未编号",
            title=section.title or "无标题",
            content=section.content,
            fossil_score=analysis.fossil_score_100,
            fossil_level=analysis.fossil_level.value,
            reasons=analysis.reasons,
            references=references_str,
        )

        content = self._call_llm_sync(system, user)
        if content is None:
            return self._generate_mock_story(analysis, references_str)

        return FossilStory(
            clause_number=section.clause_number or "未编号",
            title=section.title or "无标题",
            story=content,
            fossil_score=analysis.fossil_score_100,
            fossil_level=analysis.fossil_level.value,
        )

    def _generate_mock_story(self, analysis: FossilAnalysis, references: str) -> FossilStory:
        """Generate mock story when LLM is not available"""
        section = analysis.section
        story = f"""## 🏛️ 条款 {section.clause_number or '未知'} 的来历故事

当我第一次读到这条款时，它静静地躺在文档中，仿佛一位被遗忘的老人。

**条款内容预览：**
> {section.content[:200]}...

**为什么成为化石？**

{analysis.reasons[0] if analysis.reasons else '这条款可能是在某个特定历史时期被写入的，随着时间的推移，相关法规或标准已经更新，但这条款却被遗忘在文档中。'}

**被引用的标准：**
{references}

**考古学家的思考：**
这条款的命运，折射出医院管理制度演进中的一个普遍问题——"增量管理"而非"存量管理"。我们习惯于不断添加新的条款，却很少定期清理那些已经过时的内容。

---
*发现于 {datetime.now().strftime('%Y-%m-%d')}*
"""
        return FossilStory(
            clause_number=section.clause_number or "未编号",
            title=section.title or "无标题",
            story=story,
            fossil_score=analysis.fossil_score_100,
            fossil_level=analysis.fossil_level.value,
        )

    def _call_llm_sync(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Call LLM synchronously"""
        if not self.llm_client.is_enabled():
            return None

        try:
            import openai
        except ImportError:
            return None

        client = openai.OpenAI(api_key=self.llm_client.api_key)
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
        )
        return response.choices[0].message.content


class RecommendationGenerator:
    """Generates management recommendations from archaeological perspective"""

    def __init__(self, llm_client: LLMNotesClient):
        self.llm_client = llm_client

    def generate_sync(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline = None,
    ) -> ManagementRecommendation:
        """Generate recommendations synchronously"""
        # Collect statistics
        all_analyses = []
        for analyses_list in analyses.values():
            all_analyses.extend(analyses_list)

        fossil_analyses = [a for a in all_analyses if a.fossil_level != FossilLevel.LIVING]
        health_score = int((len(all_analyses) - len(fossil_analyses)) / max(len(all_analyses), 1) * 100)

        # Generate typical problems text
        typical_problems = self._generate_problems_text(fossil_analyses)

        # Generate timeline insights
        timeline_insights = self._generate_timeline_insights(timeline) if timeline else ""

        if not self.llm_client.is_enabled():
            return self._generate_mock_recommendations(
                document_names, len(all_analyses), len(fossil_analyses), health_score
            )

        system, user = NotesPromptTemplate.build_recommendation_prompt(
            documents=document_names,
            total_clauses=len(all_analyses),
            fossil_count=len(fossil_analyses),
            health_score=health_score,
            typical_problems=typical_problems,
            timeline_insights=timeline_insights,
        )

        content = self._call_llm_sync(system, user)
        if content is None:
            return self._generate_mock_recommendations(
                document_names, len(all_analyses), len(fossil_analyses), health_score
            )

        return self._parse_recommendation_content(content, health_score)

    def _generate_problems_text(self, fossil_analyses: list[FossilAnalysis]) -> str:
        """Generate typical problems text from fossil analyses"""
        if not fossil_analyses:
            return "未发现明显问题。"

        problem_categories = {
            "outdated_standards": 0,
            "outdated_laws": 0,
            "outdated_departments": 0,
            "old_year": 0,
        }

        for a in fossil_analyses:
            for reason in a.reasons:
                if "标准" in reason:
                    problem_categories["outdated_standards"] += 1
                elif "法规" in reason or "办法" in reason:
                    problem_categories["outdated_laws"] += 1
                elif "部门" in reason:
                    problem_categories["outdated_departments"] += 1
                elif "年份" in reason or "20" in reason:
                    problem_categories["old_year"] += 1

        lines = []
        if problem_categories["outdated_standards"] > 0:
            lines.append(f"- 引用已过时的标准：{problem_categories['outdated_standards']}处")
        if problem_categories["outdated_laws"] > 0:
            lines.append(f"- 引用已废止的法规：{problem_categories['outdated_laws']}处")
        if problem_categories["outdated_departments"] > 0:
            lines.append(f"- 引用已撤销的部门名称：{problem_categories['outdated_departments']}处")
        if problem_categories["old_year"] > 0:
            lines.append(f"- 引用较早年份：{problem_categories['old_year']}处")

        return "\n".join(lines) if lines else "问题类型不明确"

    def _generate_timeline_insights(self, timeline: DocumentTimeline) -> str:
        """Generate insights from timeline if available"""
        if not timeline or len(timeline.nodes) < 2:
            return "未提供多版本对比"

        lines = [f"制度文档共有 {len(timeline.nodes)} 个版本："]
        for node in timeline.nodes:
            lines.append(f"- {node.version_label}: {node.date_extracted or '日期未知'}")

        if timeline.edges:
            latest_edge = timeline.edges[-1]
            if latest_edge.changes.summary:
                s = latest_edge.changes.summary
                lines.append(f"最新版本相比前一版本：新增{s.added_count}条、删除{s.deleted_count}条、修改{s.modified_count}条")

        return "\n".join(lines)

    def _generate_mock_recommendations(
        self,
        document_names: list[str],
        total_clauses: int,
        fossil_count: int,
        health_score: int,
    ) -> ManagementRecommendation:
        """Generate mock recommendations when LLM is not available"""
        summary = f"对 {len(document_names)} 份制度文档的审计发现 {fossil_count} 个化石条款，制度健康度为 {health_score}%"

        return ManagementRecommendation(
            summary=summary,
            short_term=[
                "立即清理已识别为 COMPLETE_FOSSIL 的条款",
                "更新引用了过时标准的条款内容",
                "建立制度文档定期审查机制（建议每季度一次）",
            ],
            medium_term=[
                "建立制度版本管理规范，确保每次制度更新都明确废止旧版本",
                "建立制度条款有效期管理机制，对超过5年的条款进行强制审查",
                "将制度健康度纳入科室绩效考核指标",
            ],
            long_term=[
                "建立医院制度知识管理系统，实现制度的全生命周期管理",
                "建立制度间的引用关系图谱，自动检测引用失效问题",
                "引入AI辅助的制度审计工具，实现化石条款的自动识别",
            ],
            benefits="预计可将制度健康度从当前的{}%提升至85%以上，减少评审时的合规风险。".format(health_score),
        )

    def _call_llm_sync(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Call LLM synchronously"""
        if not self.llm_client.is_enabled():
            return None

        try:
            import openai
        except ImportError:
            return None

        client = openai.OpenAI(api_key=self.llm_client.api_key)
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
        )
        return response.choices[0].message.content

    def _parse_recommendation_content(self, content: str, health_score: int) -> ManagementRecommendation:
        """Parse LLM output into ManagementRecommendation structure"""
        # Simple parsing - in production, could use more sophisticated parsing
        short_term = []
        medium_term = []
        long_term = []

        current_section = None
        for line in content.split("\n"):
            if "短期" in line or "1-3个月" in line:
                current_section = "short"
            elif "中期" in line or "3-12个月" in line:
                current_section = "medium"
            elif "长期" in line or "1年以上" in line:
                current_section = "long"
            elif line.strip().startswith("- ") or line.strip().startswith(("1.", "2.", "3.")):
                item = line.strip().lstrip("-. 0123456789")
                if item and current_section == "short":
                    short_term.append(item)
                elif item and current_section == "medium":
                    medium_term.append(item)
                elif item and current_section == "long":
                    long_term.append(item)

        # If parsing didn't work, use the whole content as summary
        if not short_term and not medium_term and not long_term:
            summary = content[:500]
        else:
            summary = f"制度健康度{health_score}%，建议按短期、中期、长期计划逐步改进"

        return ManagementRecommendation(
            summary=summary,
            short_term=short_term if short_term else ["建议进行制度清理工作"],
            medium_term=medium_term if medium_term else ["建立制度定期审查机制"],
            long_term=long_term if long_term else ["建立制度知识管理系统"],
            benefits=f"预计可将制度健康度从{health_score}%提升至85%以上",
        )


class AsyncReportGenerator:
    """Async generator for archaeologist notes with progress tracking"""

    def __init__(
        self,
        llm_provider: str = "openai",
        model: str = None,
        api_key: str = None,
        max_concurrent: int = 3,
    ):
        self.llm_client = LLMNotesClient(provider=llm_provider, model=model, api_key=api_key)
        self.diary_generator = ExcavationDiaryGenerator(self.llm_client)
        self.story_teller = FossilStoryTeller(self.llm_client)
        self.recommendation_generator = RecommendationGenerator(self.llm_client)
        self.max_concurrent = max_concurrent
        self.executor = ThreadPoolExecutor(max_workers=max_concurrent)

    async def generate_all_async(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> AsyncReportResult:
        """
        Generate all archaeologist notes asynchronously.

        Args:
            document_names: List of document names being analyzed
            analyses: Dict mapping filename to list of fossil analyses
            timeline: Optional document timeline
            progress_callback: Optional callback(current, total, status_message)

        Returns:
            AsyncReportResult containing diary, fossil stories, and recommendations
        """
        result = AsyncReportResult()

        # Collect all fossil analyses
        all_fossils = []
        for analyses_list in analyses.values():
            for a in analyses_list:
                if a.fossil_level != FossilLevel.LIVING:
                    all_fossils.append(a)

        total_tasks = 2 + len(all_fossils)  # diary + recommendations + fossil stories
        current_task = 0

        async def update_progress(message: str):
            nonlocal current_task
            current_task += 1
            if progress_callback:
                progress_callback(current_task, total_tasks, message)

        # Generate diary asynchronously
        try:
            diary = await self._generate_diary_async(document_names, analyses, timeline)
            result.diary = diary
        except Exception as e:
            result.error = str(e)
        await update_progress("考古日记生成完成")

        # Generate fossil stories concurrently (batched)
        try:
            stories = await self._generate_fossil_stories_async(all_fossils)
            result.fossil_stories = stories
        except Exception as e:
            if not result.error:
                result.error = str(e)
        await update_progress(f"生成{len(all_fossils)}个化石故事")

        # Generate recommendations asynchronously
        try:
            recommendations = await self._generate_recommendations_async(
                document_names, analyses, timeline
            )
            result.recommendations = recommendations
        except Exception as e:
            if not result.error:
                result.error = str(e)
        await update_progress("管理建议生成完成")

        result.success = result.error is None
        return result

    async def _generate_diary_async(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline,
    ) -> ExcavationDiary:
        """Generate diary asynchronously"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.diary_generator.generate_sync,
            document_names,
            analyses,
            timeline,
        )

    async def _generate_fossil_stories_async(
        self,
        fossil_analyses: list[FossilAnalysis],
    ) -> list[FossilStory]:
        """Generate fossil stories with limited concurrency"""
        semaphore = asyncio.Semaphore(self.max_concurrent)
        stories = []

        async def generate_one(analysis: FossilAnalysis) -> FossilStory:
            async with semaphore:
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(
                    self.executor,
                    self.story_teller.generate_story_sync,
                    analysis,
                )

        tasks = [generate_one(a) for a in fossil_analyses]
        stories = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out exceptions
        valid_stories = []
        for s in stories:
            if isinstance(s, FossilStory):
                valid_stories.append(s)
            elif isinstance(s, Exception):
                # Log error but continue
                pass

        return valid_stories

    async def _generate_recommendations_async(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline,
    ) -> ManagementRecommendation:
        """Generate recommendations asynchronously"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.recommendation_generator.generate_sync,
            document_names,
            analyses,
            timeline,
        )

    def generate_all_sync(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline = None,
    ) -> AsyncReportResult:
        """Synchronous wrapper for generate_all_async"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(
                self.generate_all_async(document_names, analyses, timeline)
            )
        finally:
            loop.close()

    def close(self):
        """Close the executor"""
        self.executor.shutdown(wait=False)


class ArchaeologistNotes:
    """
    Main class for generating archaeologist-style notes.
    Provides a high-level interface for all note generation features.
    """

    def __init__(
        self,
        llm_provider: str = "openai",
        model: str = None,
        api_key: str = None,
        llm_enabled: bool = True,
    ):
        """
        Initialize ArchaeologistNotes generator.

        Args:
            llm_provider: LLM provider ("openai" or "anthropic")
            model: Model name (optional)
            api_key: API key (optional, reads from env if not provided)
            llm_enabled: Whether to use LLM for generation
        """
        self.llm_enabled = llm_enabled
        if llm_enabled:
            self.async_generator = AsyncReportGenerator(
                llm_provider=llm_provider,
                model=model,
                api_key=api_key,
            )
            self.diary_generator = ExcavationDiaryGenerator(
                LLMNotesClient(provider=llm_provider, model=model, api_key=api_key)
            )
            self.story_teller = FossilStoryTeller(
                LLMNotesClient(provider=llm_provider, model=model, api_key=api_key)
            )
            self.recommendation_generator = RecommendationGenerator(
                LLMNotesClient(provider=llm_provider, model=model, api_key=api_key)
            )
        else:
            self.async_generator = None
            self.diary_generator = ExcavationDiaryGenerator(LLMNotesClient())
            self.story_teller = FossilStoryTeller(LLMNotesClient())
            self.recommendation_generator = RecommendationGenerator(LLMNotesClient())

    def generate_notes_sync(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline = None,
    ) -> dict:
        """
        Generate all archaeologist notes synchronously.

        Args:
            document_names: List of document names
            analyses: Dict of filename -> fossil analyses
            timeline: Optional document timeline

        Returns:
            Dict containing diary, fossil_stories, recommendations, and raw_notes
        """
        result = {
            "diary": None,
            "fossil_stories": [],
            "recommendations": None,
            "raw_notes": [],
        }

        # Generate diary
        result["diary"] = self.diary_generator.generate_sync(document_names, analyses, timeline)

        # Generate fossil stories for each fossil
        fossil_analyses = []
        for analyses_list in analyses.values():
            fossil_analyses.extend([a for a in analyses_list if a.fossil_level != FossilLevel.LIVING])

        for analysis in fossil_analyses:
            story = self.story_teller.generate_story_sync(analysis)
            result["fossil_stories"].append(story)

        # Generate recommendations
        result["recommendations"] = self.recommendation_generator.generate_sync(
            document_names, analyses, timeline
        )

        # Build raw notes list
        if result["diary"]:
            result["raw_notes"].append(ArchaeologistNote(
                note_type="diary",
                content=result["diary"].content,
                metadata={"date": result["diary"].date, "title": result["diary"].title},
            ))

        for story in result["fossil_stories"]:
            result["raw_notes"].append(ArchaeologistNote(
                note_type="fossil_story",
                content=story.story,
                metadata={
                    "clause_number": story.clause_number,
                    "fossil_score": story.fossil_score,
                    "fossil_level": story.fossil_level,
                },
            ))

        if result["recommendations"]:
            rec = result["recommendations"]
            rec_content = f"# 管理建议\n\n## 执行摘要\n{rec.summary}\n\n"
            if rec.short_term:
                rec_content += "## 短期行动建议\n" + "\n".join(f"- {s}" for s in rec.short_term) + "\n\n"
            if rec.medium_term:
                rec_content += "## 中期改进计划\n" + "\n".join(f"- {s}" for s in rec.medium_term) + "\n\n"
            if rec.long_term:
                rec_content += "## 长期制度建设\n" + "\n".join(f"- {s}" for s in rec.long_term) + "\n\n"
            if rec.benefits:
                rec_content += f"## 预期收益\n{rec.benefits}\n"

            result["raw_notes"].append(ArchaeologistNote(
                note_type="recommendation",
                content=rec_content,
            ))

        return result

    def generate_markdown_report(
        self,
        document_names: list[str],
        analyses: dict[str, list[FossilAnalysis]],
        timeline: DocumentTimeline = None,
    ) -> str:
        """
        Generate a complete markdown report combining all notes.

        Args:
            document_names: List of document names
            analyses: Dict of filename -> fossil analyses
            timeline: Optional document timeline

        Returns:
            Complete markdown report string
        """
        notes = self.generate_notes_sync(document_names, analyses, timeline)

        lines = ["# 🔍 评审考古学家笔记\n"]
        lines.append(f"\n*生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n")

        # Add diary
        if notes["diary"]:
            lines.append("\n---\n\n")
            lines.append(notes["diary"].content)

        # Add fossil stories
        if notes["fossil_stories"]:
            lines.append("\n---\n\n## 🏛️ 化石条款来历故事\n")
            for story in notes["fossil_stories"]:
                lines.append(f"\n### {story.clause_number}: {story.title}\n")
                lines.append(story.story)
                lines.append("")

        # Add recommendations
        if notes["recommendations"]:
            rec = notes["recommendations"]
            lines.append("\n---\n\n## 💡 管理建议\n")
            lines.append(f"\n### 执行摘要\n{rec.summary}\n")

            if rec.short_term:
                lines.append("\n### 短期行动建议（1-3个月）\n")
                for item in rec.short_term:
                    lines.append(f"- {item}")
                lines.append("")

            if rec.medium_term:
                lines.append("\n### 中期改进计划（3-12个月）\n")
                for item in rec.medium_term:
                    lines.append(f"- {item}")
                lines.append("")

            if rec.long_term:
                lines.append("\n### 长期制度建设（1年以上）\n")
                for item in rec.long_term:
                    lines.append(f"- {item}")
                lines.append("")

            if rec.benefits:
                lines.append(f"\n### 预期收益\n{rec.benefits}\n")

        lines.append("\n---\n\n*—— 评审考古学家*\n")

        return "\n".join(lines)

    def close(self):
        """Close async resources"""
        if self.async_generator:
            self.async_generator.close()
