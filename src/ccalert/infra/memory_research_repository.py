"""Memory 科研 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.research import (
    RecommendationType,
    ResearchRecommendation,
    ResearchStatus,
    ResearchTopic,
)


class MemoryResearchTopicRepository:
    """内存研究课题 Repository。"""

    def __init__(self) -> None:
        self._topics: dict[str, ResearchTopic] = {}

    async def save(self, topic: ResearchTopic) -> None:
        key = f"{topic.organization_id}:{topic.topic_id}"
        self._topics[key] = topic

    async def find_by_id(self, organization_id: str, topic_id: str) -> ResearchTopic | None:
        return self._topics.get(f"{organization_id}:{topic_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: ResearchStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[ResearchTopic], int]:
        items = [
            t
            for t in self._topics.values()
            if t.organization_id == organization_id and (status is None or t.status == status)
        ]
        items.sort(key=lambda t: t.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, topic_id: str) -> bool:
        key = f"{organization_id}:{topic_id}"
        if key in self._topics:
            del self._topics[key]
            return True
        return False


class MemoryResearchRecommendationRepository:
    """内存科研推荐 Repository。"""

    def __init__(self) -> None:
        self._recommendations: dict[str, ResearchRecommendation] = {}

    async def save(self, recommendation: ResearchRecommendation) -> None:
        self._recommendations[recommendation.recommendation_id] = recommendation

    async def find_by_id(self, recommendation_id: str) -> ResearchRecommendation | None:
        return self._recommendations.get(recommendation_id)

    async def list_by_topic(
        self,
        organization_id: str,
        topic_id: str,
        recommendation_type: RecommendationType | None = None,
        limit: int = 50,
    ) -> Sequence[ResearchRecommendation]:
        items = [
            r
            for r in self._recommendations.values()
            if r.organization_id == organization_id
            and r.topic_id == topic_id
            and (recommendation_type is None or r.recommendation_type == recommendation_type)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        return items[:limit]
