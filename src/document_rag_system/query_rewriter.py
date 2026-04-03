from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


REQUEST_PREFIXES = (
    "帮我找一下",
    "帮我找",
    "帮我搜索",
    "请帮我找",
    "请搜索",
    "搜索一下",
    "搜索",
    "查找",
    "查询",
    "找一下",
    "找",
    "写一篇关于",
    "写一篇有关",
    "写一篇",
    "写一个",
    "关于",
    "有关",
)

REQUEST_SUFFIXES = (
    "相关论文",
    "相关文章",
    "相关研究",
    "的文章",
    "的论文",
    "的研究",
    "综述文章",
    "综述论文",
)

CONTROL_PHRASES = (
    "根据之前查找到的资料",
    "根据之前的检索结果",
    "只用rag",
    "只用本地",
    "只查知识库",
    "不要检索",
    "不用查资料",
)

CHINESE_RE = re.compile(r"[\u4e00-\u9fff]")
TIME_RANGE_RE = re.compile(r"(近|最近)\s*[一二两三四五六七八九十\d]+\s*年|(20\d{2})\s*[-到至]\s*(20\d{2})")

TERM_TRANSLATIONS = {
    "多智能体强化学习": "multi-agent reinforcement learning",
    "多智能体": "multi-agent",
    "强化学习": "reinforcement learning",
    "大模型": "large language model",
    "大型语言模型": "large language model",
    "语言模型": "language model",
    "幻觉": "hallucination",
    "检索增强生成": "retrieval augmented generation",
    "图神经网络": "graph neural network",
    "扩散模型": "diffusion model",
    "时间序列": "time series",
    "推荐系统": "recommender system",
    "知识图谱": "knowledge graph",
    "因果推断": "causal inference",
    "综述": "survey",
    "研究现状": "research progress",
    "方法对比": "method comparison",
}


def _normalize_spaces(text: str) -> str:
    return " ".join(
        text.replace("（", "(")
        .replace("）", ")")
        .replace("，", ",")
        .replace("：", ":")
        .split()
    )


@dataclass(slots=True)
class QueryRewritePlan:
    core_topic: str
    english_query: str
    external_queries: List[str]
    local_queries: List[str]


class QueryRewriter:
    def extract_core_topic(self, topic: str) -> str:
        cleaned = _normalize_spaces(topic.strip(" ，。；;,."))
        for phrase in CONTROL_PHRASES:
            cleaned = re.sub(re.escape(phrase), "", cleaned, flags=re.IGNORECASE).strip()
        for prefix in REQUEST_PREFIXES:
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):].strip()
        for suffix in REQUEST_SUFFIXES:
            if cleaned.endswith(suffix):
                cleaned = cleaned[: -len(suffix)].strip()
        cleaned = TIME_RANGE_RE.sub("", cleaned).strip()
        cleaned = re.sub(r"^(关于|有关)\s*", "", cleaned).strip()
        cleaned = re.sub(r"\s*(方面|领域|方向)$", "", cleaned)
        cleaned = re.sub(r"\s*的$", "", cleaned)
        cleaned = re.sub(
            r"\s*的(综述|研究现状|现状|最新进展|进展|方法对比|比较|对比|文章|论文|研究)$",
            "",
            cleaned,
        )
        cleaned = re.sub(r"\s*(综述|研究现状|现状|最新进展|进展|方法对比|比较|对比)$", "", cleaned)
        cleaned = cleaned.strip(" ，。；;,.")
        return cleaned or _normalize_spaces(topic)

    def plan(self, query: str, intent: str = "search_papers") -> QueryRewritePlan:
        normalized_query = _normalize_spaces(query.strip())
        if self._is_plain_english_query(normalized_query):
            return self._identity_plan(normalized_query)
        return self._heuristic_plan(normalized_query, intent=intent)

    def rewrite(self, query: str, intent: str = "search_papers", target: str = "external") -> List[str]:
        plan = self.plan(query, intent=intent)
        return plan.local_queries if target == "local" else plan.external_queries

    def _identity_plan(self, query: str) -> QueryRewritePlan:
        core_topic = self.extract_core_topic(query)
        english_query = self._heuristic_translate(core_topic) or core_topic
        external_queries = self._clean_queries([english_query, core_topic, query], limit=6)
        local_queries = self._clean_queries([core_topic, query], limit=8)
        return QueryRewritePlan(
            core_topic=core_topic,
            english_query=english_query,
            external_queries=external_queries or [query],
            local_queries=local_queries or [query],
        )

    def _heuristic_plan(self, query: str, intent: str = "search_papers") -> QueryRewritePlan:
        core_topic = self.extract_core_topic(query)
        english_query = self._heuristic_translate(core_topic) or core_topic
        external_queries = self._clean_queries(
            [
                english_query,
                self._survey_variant(english_query, query, intent=intent),
                self._comparison_variant(english_query, query),
            ],
            limit=6,
        )
        local_queries = self._clean_queries(
            [
                core_topic,
                english_query,
                query,
                self._survey_variant(core_topic, query, intent=intent),
                self._comparison_variant(core_topic, query),
            ],
            limit=8,
        )
        return QueryRewritePlan(
            core_topic=core_topic or query,
            english_query=english_query or core_topic or query,
            external_queries=external_queries or [english_query or query],
            local_queries=local_queries or [core_topic or query],
        )

    def _heuristic_translate(self, topic: str) -> str:
        translated = topic
        for source, target in sorted(TERM_TRANSLATIONS.items(), key=lambda item: len(item[0]), reverse=True):
            translated = translated.replace(source, target)
        translated = re.sub(r"[，。；：、（）【】《》]", " ", translated)
        translated = re.sub(r"\b关于\b|\b有关\b|\b论文\b|\b文献\b", " ", translated)
        translated = _normalize_spaces(translated)
        if CHINESE_RE.search(translated):
            return topic
        return translated

    def _survey_variant(self, base: str, original_query: str, intent: str = "search_papers") -> str:
        lowered = original_query.lower()
        if "综述" in original_query or "survey" in lowered or intent in {"survey", "generate_survey"}:
            return f"{base} survey"
        if "进展" in original_query or "现状" in original_query:
            return f"recent advances in {base}"
        return ""

    def _comparison_variant(self, base: str, original_query: str) -> str:
        lowered = original_query.lower()
        if any(token in original_query for token in ("对比", "比较")) or "compare" in lowered:
            return f"{base} comparison"
        return ""

    def _clean_queries(self, candidates: List[str], limit: int) -> List[str]:
        cleaned: List[str] = []
        seen = set()
        for item in candidates:
            value = _normalize_spaces(str(item or "").strip(" ，。；;,."))
            if not value:
                continue
            key = value.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(value)
            if len(cleaned) >= limit:
                break
        return cleaned

    def _is_plain_english_query(self, query: str) -> bool:
        if CHINESE_RE.search(query):
            return False
        lowered = query.lower()
        return not any(lowered.startswith(prefix) for prefix in REQUEST_PREFIXES)
