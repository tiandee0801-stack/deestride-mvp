"""Shared learner role constants."""

from __future__ import annotations

# Historical learner role in this codebase was "user".
# New test/learner accounts use "student". Both are treated as learners.
LEARNER_ROLES = frozenset({"user", "student"})
COACH_ROLE = "coach"
DEFAULT_LEARNER_ROLE = "student"
FORBIDDEN_LEARNER_ROLES = frozenset(
    {"super_admin", "admin", "teacher", "coach", "administrator"}
)


def is_learner_role(role: str | None) -> bool:
    return (role or "").strip().lower() in LEARNER_ROLES


def normalize_register_role(role: str | None) -> str:
    value = (role or "").strip().lower() or DEFAULT_LEARNER_ROLE
    if value in FORBIDDEN_LEARNER_ROLES:
        return DEFAULT_LEARNER_ROLE
    if value in LEARNER_ROLES:
        # Prefer canonical student for new learner accounts when client sends user/student.
        if value == "user":
            return DEFAULT_LEARNER_ROLE
        return value
    # Unknown roles → force student (never elevate).
    return DEFAULT_LEARNER_ROLE
