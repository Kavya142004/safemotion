"""Small helpers that every route uses."""

from functools import wraps

from flask import g, request
from pydantic import BaseModel
from pydantic import Field as Limits
from sqlalchemy import Select, func, select

from app.core.errors import Forbidden, Unauthorized
from app.core.security import read_access_token
from app.db.models import User
from app.db.session import get_db


def login_required(function=None, *, role: str | None = None):
    """``@login_required`` or ``@login_required(role="admin")``. The user is then in ``g.user``."""

    def decorate(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            kind, _, token = request.headers.get("Authorization", "").partition(" ")
            if kind != "Bearer" or not token:
                raise Unauthorized("Sign in to continue.")
            user = get_db().get(User, read_access_token(token))
            if user is None or not user.is_active:
                raise Unauthorized("This account is not active.")
            if role and user.role != role:
                raise Forbidden("Your role does not allow this action.")
            g.user = user
            return view(*args, **kwargs)

        return wrapper

    return decorate(function) if function else decorate


def read_body[T: BaseModel](model: type[T]) -> T:
    """Checks the JSON of the request. Pydantic raises ValidationError, which becomes a 422."""
    return model.model_validate(request.get_json(silent=True) or {})


def read_query[T: BaseModel](model: type[T]) -> T:
    return model.model_validate(request.args.to_dict())


class Paging(BaseModel):
    page: int = Limits(1, ge=1, le=10_000)
    page_size: int = Limits(20, ge=1, le=100)


def paginate(query: Select, model: type[BaseModel]) -> dict:
    """One page of a query as JSON, with ?page= and ?page_size= from the address."""
    db, paging = get_db(), read_query(Paging)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    offset = (paging.page - 1) * paging.page_size
    items = db.scalars(query.offset(offset).limit(paging.page_size))
    return {
        "items": [model.model_validate(item) for item in items],
        "total": total,
        "page": paging.page,
        "page_size": paging.page_size,
    }


def search_pattern(text: str) -> str:
    """Escape % and _ so they are searched as normal characters."""
    text = text.strip()[:100].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{text}%"
