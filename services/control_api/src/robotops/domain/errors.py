"""Domain error taxonomy with deterministic HTTP status codes."""

from __future__ import annotations


class RobotOpsError(Exception):
    """Base error with explicit HTTP status and stable machine error code."""

    http_status: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, *, error_code: str | None = None) -> None:
        super().__init__(message)
        if error_code is not None:
            self.error_code = error_code


class AuthenticationError(RobotOpsError):
    http_status = 401
    error_code = "AUTHENTICATION_REQUIRED"


class CrossTenantAccessError(RobotOpsError):
    http_status = 403
    error_code = "TENANT_ISOLATION_VIOLATION"


class PermissionDeniedError(RobotOpsError):
    http_status = 403
    error_code = "PERMISSION_DENIED"


class ApprovalRequiredError(RobotOpsError):
    http_status = 403
    error_code = "APPROVAL_REQUIRED"


class NotFoundError(RobotOpsError):
    http_status = 404
    error_code = "NOT_FOUND"


class LastOwnerProtectionError(RobotOpsError):
    """Raised on any attempt to remove or demote an organization's final owner."""

    http_status = 409
    error_code = "LAST_OWNER_PROTECTED"


class IllegalStateTransitionError(RobotOpsError):
    http_status = 409
    error_code = "ILLEGAL_MISSION_STATE"


class ConflictError(RobotOpsError):
    http_status = 409
    error_code = "RESOURCE_CONFLICT"


class QuotaExceededError(RobotOpsError):
    http_status = 402
    error_code = "QUOTA_EXCEEDED"


class BillingGraceError(RobotOpsError):
    """Raised ONLY for non-safety administrative writes when subscription is suspended."""

    http_status = 402
    error_code = "BILLING_SUSPENDED"


class EditionRequiredError(RobotOpsError):
    """Raised when an Enterprise-only endpoint is invoked on Community Edition."""

    http_status = 403
    error_code = "EDITION_REQUIRED"
