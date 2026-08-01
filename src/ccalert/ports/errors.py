"""Adapter 端口统一异常。"""

from __future__ import annotations


class SourceError(Exception):
    """数据源异常基类。"""

    def __init__(
        self,
        message: str,
        *,
        source_system: str = "",
        collection: str = "",
        context_id: str = "",
    ) -> None:
        self.source_system = source_system
        self.collection = collection
        self.context_id = context_id
        super().__init__(message)


class SourceUnavailableError(SourceError):
    """数据源不可用。"""


class SourceTimeoutError(SourceError):
    """数据源查询超时。"""


class SourceAuthenticationError(SourceError):
    """数据源认证失败。"""


class InvalidSourceDataError(SourceError):
    """源数据格式或内容无效。"""


class UnsupportedUnitError(SourceError):
    """不支持的单位。"""

    def __init__(
        self,
        message: str,
        *,
        unit: str = "",
        concept: str = "",
        source_system: str = "",
    ) -> None:
        self.unit = unit
        self.concept = concept
        super().__init__(message, source_system=source_system)


class IdentityResolutionError(SourceError):
    """身份解析失败。"""

    def __init__(
        self,
        message: str,
        *,
        source_identity: str = "",
        identity_type: str = "",
    ) -> None:
        self.source_identity = source_identity
        self.identity_type = identity_type
        super().__init__(message)


class SourceContractViolationError(SourceError):
    """数据源违反接口契约。"""
