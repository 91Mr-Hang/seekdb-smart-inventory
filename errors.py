"""Domain errors that are safe to show to the user."""
from __future__ import annotations


class BusinessError(Exception):
    """A predictable business/validation error.

    ``status`` is an HTTP status code used by the web layer.  The message is
    written for end users and never contains SQL or stack information.
    """

    def __init__(self, message: str, status: int = 400, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


class PermissionDenied(BusinessError):
    def __init__(self, message: str = "当前账号没有执行该操作的权限"):
        super().__init__(message, status=403, code="permission_denied")


class NotFound(BusinessError):
    def __init__(self, message: str = "请求的数据不存在"):
        super().__init__(message, status=404, code="not_found")


class Conflict(BusinessError):
    def __init__(self, message: str, code: str = "conflict"):
        super().__init__(message, status=409, code=code)


class ValidationError(BusinessError):
    """Form validation failed; ``errors`` maps field name to a message."""

    def __init__(self, errors: dict[str, str], message: str = "请检查表单中的输入"):
        super().__init__(message, status=400, code="validation_error")
        self.errors = errors
