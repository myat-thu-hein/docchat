from enum import StrEnum

from sqlalchemy import Enum as SAEnum


class DocumentStatus(StrEnum):
    QUEUED = "queued"
    PARSING = "parsing"
    EMBEDDING = "embedding"
    READY = "ready"
    FAILED = "failed"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class UsageAction(StrEnum):
    QUESTION = "question"
    UPLOAD = "upload"


def str_enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    """Store enums as VARCHAR + CHECK constraint (not a native PG enum).

    Native Postgres enums need ALTER TYPE migrations to add values; a VARCHAR with
    a CHECK constraint is simpler to evolve and behaves the same for our queries.
    """
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda members: [m.value for m in members],
    )
