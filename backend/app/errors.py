"""Uniform error model: {"error": {"code", "message", "requestId", "details"}} with stable codes."""
from __future__ import annotations

from typing import Any, Optional

ERROR_CODES = {
    "VALIDATION_ERROR": (422, "请求参数不合法 / invalid request"),
    "UNAUTHORIZED": (401, "缺少或无效的凭据 / missing or invalid credentials"),
    "FORBIDDEN": (403, "无权访问该资源 / not allowed for this resource"),
    "NOT_FOUND": (404, "资源不存在 / resource not found"),
    "CONFLICT": (409, "状态冲突 / conflicting state"),
    "PAYLOAD_TOO_LARGE": (413, "上传过大 / upload too large"),
    "UNSUPPORTED_MEDIA_TYPE": (415, "文件类型不支持 / unsupported file type"),
    "RATE_LIMITED": (429, "请求过于频繁 / too many requests"),
    "INTERNAL": (500, "服务内部错误 / internal error"),
    "UPSTREAM_FAILED": (502, "外部能力调用失败 / upstream service failed"),
    "SERVICE_UNAVAILABLE": (503, "服务未就绪或未配置 / service unavailable or not configured"),
    "UPSTREAM_TIMEOUT": (504, "外部能力超时 / upstream timeout"),
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: Optional[str] = None, details: Any = None, headers: Optional[dict] = None):
        super().__init__(message or code)
        self.status = status
        self.code = code
        self.message = message or ERROR_CODES.get(code, (status, code))[1]
        self.details = details
        self.headers = headers or {}
