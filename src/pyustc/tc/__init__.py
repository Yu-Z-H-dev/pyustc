"""USTC 体育教学平台(tc.ustc.edu.cn) API 子包."""

from .core.client import Subsystem, TCClient
from .core.errors import TCAuthenticationError

__all__ = ["Subsystem", "TCAuthenticationError", "TCClient"]
