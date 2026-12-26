import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Double,
    ForeignKey,
    Index,
    MetaData,
    String,
    TypeDecorator,
    text,
)
from sqlalchemy.dialects.mysql import DATETIME, MEDIUMBLOB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ("supervisor", "officer", "admin")
KINDS = ("no_helmet", "no_vest", "near_forklift", "no_entry", "too_fast")
SOURCES = ("live", "video", "photo", "stream")


class UtcDateTime(TypeDecorator):
    """MySQL does not store a time zone. We save UTC and add the zone again when reading."""

    impl = DATETIME(fsp=6)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(UTC).replace(tzinfo=None) if value else None

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value else None


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    # FLOAT has only 7 digits in MySQL, so numbers are saved as DOUBLE.
    type_annotation_map = {datetime: UtcDateTime, float: Double}


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def created() -> Mapped[datetime]:
    return mapped_column(default=lambda: datetime.now(UTC))


def fk(target: str, *, ondelete: str = "CASCADE", **kwargs) -> Mapped:
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kwargs)


def one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    allowed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=column)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        one_of("role", ROLES),
        one_of("theme", ("system", "light", "dark")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=ROLES[0])
    is_active: Mapped[bool] = mapped_column(default=True)
    theme: Mapped[str] = mapped_column(String(10), default="system")
    notifications_enabled: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = created()
    last_login_at: Mapped[datetime | None]


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = created()

    user: Mapped[User] = relationship()


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_created", "user_id", text("created_at DESC")),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = fk("users.id")
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(300))
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = created()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created", text("created_at DESC")),)

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    action: Mapped[str] = mapped_column(String(50))
    target: Mapped[str] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = created()

    actor: Mapped[User | None] = relationship()


class Camera(Base):
    """A place that is watched, with its rules. The picture is the background for the zones."""

    __tablename__ = "cameras"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(80), unique=True)
    helmet: Mapped[bool]  # needed here?
    vest: Mapped[bool]
    distance: Mapped[float]  # metres to a forklift, 0 turns the rule off
    speed: Mapped[float] = mapped_column(default=0)  # km/h for forklifts, 0 turns the rule off
    zones: Mapped[list] = mapped_column(JSON)  # [{"name": "Press", "points": [[0.1, 0.2], ...]}]
    floor: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # see app/services/floor.py
    address: Mapped[str | None] = mapped_column(String(300))  # rtsp://... of a network camera
    picture: Mapped[bytes | None] = mapped_column(MEDIUMBLOB, deferred=True)
    created_at: Mapped[datetime] = created()


class Check(Base):
    """One time of watching: a live camera, a video or a single photo."""

    __tablename__ = "checks"
    __table_args__ = (one_of("source", SOURCES),)

    id: Mapped[uuid.UUID] = uuid_pk()
    camera_id: Mapped[uuid.UUID] = fk("cameras.id", index=True)
    user_id: Mapped[uuid.UUID | None] = fk("users.id")  # empty: the server watches by itself
    source: Mapped[str] = mapped_column(String(10))
    frames: Mapped[int] = mapped_column(default=0)
    seconds: Mapped[float] = mapped_column(default=0)
    most_people: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = created()
    ended_at: Mapped[datetime | None]


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        one_of("kind", KINDS),
        Index("ix_incidents_open_created", "closed_at", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    camera_id: Mapped[uuid.UUID] = fk("cameras.id", index=True)
    check_id: Mapped[uuid.UUID | None] = fk("checks.id", ondelete="SET NULL")
    kind: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str] = mapped_column(String(120))
    x: Mapped[float]  # where the feet were in the picture, 0 to 1
    y: Mapped[float]
    picture: Mapped[bytes] = mapped_column(MEDIUMBLOB, deferred=True)  # without faces
    action: Mapped[str | None] = mapped_column(String(500))  # what was done
    closed_by_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    closed_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = created()

    camera: Mapped[Camera] = relationship(lazy="joined")
