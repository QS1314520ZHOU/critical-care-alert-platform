"""单位相关异常。"""

from __future__ import annotations


class UnsupportedUnitError(Exception):
    """不支持的单位。"""

    def __init__(
        self,
        message: str,
        *,
        unit: str = "",
        concept: str = "",
    ) -> None:
        self.unit = unit
        self.concept = concept
        super().__init__(message)
