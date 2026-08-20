"""科研支持应用服务。

职责：
- 研究课题 CRUD 和状态流转
- 科研推荐管理
- 权限和租户范围验证
"""

from __future__ import annotations

from typing import Any

from ..domain.commands import uuid_hex
from ..domain.research import (
    RecommendationType,
    ResearchRecommendation,
    ResearchStatus,
    ResearchTopic,
)


class ResearchService:
    """科研支持服务。"""

    def __init__(
        self,
        topic_repo: Any,
        recommendation_repo: Any,
    ) -> None:
        self._topic_repo = topic_repo
        self._recommendation_repo = recommendation_repo

    async def create_topic(
        self,
        organization_id: str,
        title: str,
        description: str = "",
        tags: tuple[str, ...] = (),
        keywords: tuple[str, ...] = (),
    ) -> ResearchTopic:
        """创建研究课题。"""
        topic = ResearchTopic(
            topic_id=f"rt-{uuid_hex()[:12]}",
            organization_id=organization_id,
            title=title,
            description=description,
            tags=tags,
            keywords=keywords,
        )
        await self._topic_repo.save(topic)
        return topic

    async def get_topic(
        self,
        organization_id: str,
        topic_id: str,
    ) -> ResearchTopic | None:
        """获取课题详情。"""
        return await self._topic_repo.find_by_id(organization_id, topic_id)

    async def list_topics(
        self,
        organization_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ResearchTopic], int]:
        """列出课题。"""
        topic_status = ResearchStatus(status) if status else None
        items, total = await self._topic_repo.list_by_organization(
            organization_id,
            status=topic_status,
            limit=limit,
            offset=offset,
        )
        return list(items), total

    async def activate_topic(
        self,
        organization_id: str,
        topic_id: str,
    ) -> ResearchTopic:
        """激活课题。"""
        topic = await self._get_existing_topic(organization_id, topic_id)
        updated = topic.activate()
        await self._topic_repo.save(updated)
        return updated

    async def complete_topic(
        self,
        organization_id: str,
        topic_id: str,
    ) -> ResearchTopic:
        """完成课题。"""
        topic = await self._get_existing_topic(organization_id, topic_id)
        updated = topic.complete()
        await self._topic_repo.save(updated)
        return updated

    async def archive_topic(
        self,
        organization_id: str,
        topic_id: str,
    ) -> ResearchTopic:
        """归档课题。"""
        topic = await self._get_existing_topic(organization_id, topic_id)
        updated = topic.archive()
        await self._topic_repo.save(updated)
        return updated

    async def delete_topic(
        self,
        organization_id: str,
        topic_id: str,
    ) -> bool:
        """删除课题。"""
        topic = await self._topic_repo.find_by_id(organization_id, topic_id)
        if topic is None:
            return False
        return await self._topic_repo.delete(organization_id, topic_id)

    async def create_recommendation(
        self,
        organization_id: str,
        topic_id: str,
        recommendation_type: str,
        title: str,
        description: str = "",
        confidence: float = 0.0,
    ) -> ResearchRecommendation:
        """创建科研推荐。"""
        rec = ResearchRecommendation(
            recommendation_id=f"rec-{uuid_hex()[:12]}",
            organization_id=organization_id,
            topic_id=topic_id,
            recommendation_type=RecommendationType(recommendation_type),
            title=title,
            description=description,
            confidence=confidence,
        )
        await self._recommendation_repo.save(rec)
        return rec

    async def get_recommendation(
        self,
        recommendation_id: str,
    ) -> ResearchRecommendation | None:
        """获取推荐详情。"""
        return await self._recommendation_repo.find_by_id(recommendation_id)

    async def list_recommendations(
        self,
        organization_id: str,
        topic_id: str,
        recommendation_type: str | None = None,
        limit: int = 50,
    ) -> list[ResearchRecommendation]:
        """列出推荐。"""
        rec_type = RecommendationType(recommendation_type) if recommendation_type else None
        items = await self._recommendation_repo.list_by_topic(
            organization_id,
            topic_id,
            recommendation_type=rec_type,
            limit=limit,
        )
        return list(items)

    async def _get_existing_topic(
        self,
        organization_id: str,
        topic_id: str,
    ) -> ResearchTopic:
        topic = await self._topic_repo.find_by_id(organization_id, topic_id)
        if topic is None:
            raise ValueError(f"研究课题 {topic_id} 不存在")
        return topic
