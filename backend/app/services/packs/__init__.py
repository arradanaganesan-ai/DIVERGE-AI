"""Challenge pack registry — importing this package registers every pack."""
from app.services.packs.base import (  # noqa: F401
    ChallengePack, PackProposal, PackTest, classify, register, PACKS,
)
# Registration order decides keyword-tie breaks (most specific first).
from app.services.packs import idempotency  # noqa: F401
from app.services.packs import lru_cache  # noqa: F401
from app.services.packs import two_sum  # noqa: F401
from app.services.packs import generic  # noqa: F401
