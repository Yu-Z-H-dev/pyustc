"""tc 子包异常定义."""


class TCAuthenticationError(RuntimeError):
    """TC 平台 CAS OAuth 换票或 JWT 交换失败."""
