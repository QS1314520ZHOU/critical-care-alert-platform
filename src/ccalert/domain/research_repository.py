"""科研 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .research import (
    RecommendationType,
    ResearchRecommendation,
    ResearchStatus,
    ResearchTopic,
)


class ResearchTopicRepository(Protocol):
    """研究课题 Repository 接口。"""

    async def save(self, topic: ResearchTopic) -> None:
        """保存研究课题。"""
        ...

    async def find_by_id(self, organization_id: str, topic_id: str) -> ResearchTopic | None:
        """按 ID 查找课题。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: ResearchStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[ResearchTopic], int]:
        """列出组织下的课题。返回 (列表, 总数)。"""
        ...

    async def delete(self, organization_id: str, topic_id: str) -> bool:
        """删除课题。"""
        ...


class ResearchRecommendationRepository(Protocol):
    """科研推荐 Repository 接口。"""

    async def save(self, recommendation: ResearchRecommendation) -> None:
        """保存推荐。"""
        ...

    async def find_by_id(self, recommendation_id: str) -> ResearchRecommendation | None:
        """按 ID 查找推荐。"""
        ...

    async def list_by_topic(
        self,
        organization_id: str,
        topic_id: str,
        recommendation_type: RecommendationType | None = None,
        limit: int = 50,
    ) -> Sequence[ResearchRecommendation]:
        """列出课题的推荐。"""
        ...
