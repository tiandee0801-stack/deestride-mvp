from __future__ import annotations

from typing import Optional

from backend.app.models.user import User


def build_learner_display_name(
    user: Optional[User],
    user_id: Optional[int] = None,
) -> str:
    if user is not None:
        nickname = (user.nickname or "").strip()
        if nickname:
            return nickname
        phone = (user.phone or "").strip() if user.phone else ""
        if phone:
            return phone
    if user_id is not None and user_id > 0:
        return f"学员 #{user_id}"
    return "匿名用户"
