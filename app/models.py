from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    group_id: int
    username: str
    is_admin: bool
