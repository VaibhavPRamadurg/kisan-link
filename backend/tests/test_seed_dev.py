from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.domains.auth.models import User
from app.domains.products.models import Product
from app.domains.users.models import Address, Profile
from app.scripts.seed_dev import (
    DEMO_ACCOUNTS,
    DEMO_PRODUCTS,
    seed_demo_products,
    seed_demo_users,
)


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with TestingSession() as db:
        yield db
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_seed_demo_users_refuses_production(db_session: Session) -> None:
    with pytest.raises(RuntimeError, match="production"):
        seed_demo_users(db_session, app_env="production")

    count = db_session.scalar(select(func.count()).select_from(User))
    assert count == 0


def test_seed_demo_users_is_idempotent_in_local_env(db_session: Session) -> None:
    first_created = seed_demo_users(db_session, app_env="local")
    assert len(first_created) == len(DEMO_ACCOUNTS)

    user_count = db_session.scalar(select(func.count()).select_from(User))
    profile_count = db_session.scalar(select(func.count()).select_from(Profile))
    address_count = db_session.scalar(select(func.count()).select_from(Address))

    assert user_count == 3
    assert profile_count == 3
    assert address_count == 2

    second_created = seed_demo_users(db_session, app_env="local")
    assert second_created == []
    assert db_session.scalar(select(func.count()).select_from(User)) == 3


def test_seed_demo_products_refuses_production(db_session: Session) -> None:
    with pytest.raises(RuntimeError, match="production"):
        seed_demo_products(db_session, app_env="production")

    count = db_session.scalar(select(func.count()).select_from(Product))
    assert count == 0


def test_seed_demo_products_is_idempotent_in_local_env(db_session: Session) -> None:
    first_created = seed_demo_products(db_session, app_env="local")
    assert len(first_created) == len(DEMO_PRODUCTS)
    assert db_session.scalar(select(func.count()).select_from(Product)) == len(DEMO_PRODUCTS)

    second_created = seed_demo_products(db_session, app_env="local")
    assert second_created == []
    assert db_session.scalar(select(func.count()).select_from(Product)) == len(DEMO_PRODUCTS)
