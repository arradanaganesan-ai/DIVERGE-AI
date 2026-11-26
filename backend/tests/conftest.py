"""Shared test fixtures.

Forces deterministic demo mode for every test: the optional LLM provider
must never kick in during verification (it would make pack-based
assertions non-deterministic). The API-key masking test switches
configuration itself and restores demo mode in a finally block.
"""
import pytest
from sqlalchemy import select

from app.database import SessionLocal, engine, Base
from app.models import APIConfiguration


@pytest.fixture(autouse=True)
def _demo_mode():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        cfg = db.execute(
            select(APIConfiguration).where(APIConfiguration.id == "default")
        ).scalar_one_or_none()
        if cfg is None:
            db.add(APIConfiguration(
                id="default",
                provider_name="Demo Mode (Deterministic)",
                model_name="diverge-deterministic-v1",
                api_key_masked="",
                endpoint_url="",
                is_demo_mode=True,
            ))
        else:
            cfg.is_demo_mode = True
        db.commit()
    finally:
        db.close()
    yield
