"""
Challenge Pack registry.

A "challenge pack" is a verified, executable problem definition: it knows how to
produce five genuinely distinct agent proposals AND a real test suite for one
class of problem. Packs are selected by a keyword classifier.

If no pack matches the submitted problem, the platform falls back to
`generic_design` (SPEC-ONLY) mode, where no code is fabricated and every test is
honestly reported as NOT TESTED. When a live LLM provider is configured the
orchestrator attempts dynamic generation first and falls back to packs on error.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional


@dataclass
class PackProposal:
    agent_id: str
    title: str
    approach: str
    code: Optional[str]
    assumptions: List[str]
    risks: List[str]
    expected_outcome: str
    confidence: float


@dataclass
class PackTest:
    name: str
    category: str            # Functional | Edge Case | Adversarial Stress | Security | Performance
    input_data: str
    expected_output: str     # plain string, or JSON array of acceptable strings
    runner_code: str
    is_stress: bool = False
    hostile: bool = False
    #: Extra interpreter flags for this test only (e.g. ``("-O",)`` so a
    #: challenge demanding "contract still holds under optimised bytecode"
    #: can actually be executed rather than left unverified.
    python_flags: tuple = ()


class ChallengePack:
    key: str = "base"
    name: str = "Base"
    keywords: tuple = ()
    min_score: int = 2
    #: True when the pack's contract demands thread-safe behaviour (enables
    #: race-condition analysis in the static analyser).
    requires_thread_safety: bool = False

    def proposals(self, problem_title: str, problem_description: str, constraints: List[str]) -> List[PackProposal]:
        raise NotImplementedError

    def tests(self, problem_title: str, problem_description: str, constraints: List[str]) -> List[PackTest]:
        raise NotImplementedError

    # -- demanded tests (evidence required to resolve a challenge) --------
    def demanded_tests(self) -> Dict[str, PackTest]:
        """Category -> executable probe that can confirm/refute a finding.

        Only the challenge's target proposal runs the probe.  Packs that
        leave a category out fall back to the import probe below, which
        still honestly reports ERROR when the module cannot even load.
        """
        return {}

    def red_team_tests(self) -> Dict[str, PackTest]:
        """Harsher variants demanded by Red Team mode (bigger N, hostile
        inputs).  Falls back to :meth:`demanded_tests` per category."""
        return {}

    def demanded_test_for(self, category: str, *, red_team: bool = False) -> PackTest:
        if red_team:
            # Hostile variant when the pack defines one, else the standard probe.
            test = self.red_team_tests().get(category) or self.demanded_tests().get(category)
        else:
            test = self.demanded_tests().get(category)
        if test is not None:
            return test
        # Base fallback: prove the module at least imports and loads under
        # the sandbox policy.  A module that cannot load can never refute
        # a challenge, so the challenge simply stays UNRESOLVED.
        return PackTest(
            name=f"Demanded · {category} · module load probe",
            category="Probe",
            input_data=f"Import-time load probe for finding category {category}",
            expected_output="MODULE_LOAD_OK",
            runner_code='print("MODULE_LOAD_OK")',
        )

    def match_score(self, text: str) -> int:
        lowered = text.lower()
        score = 0
        for kw in self.keywords:
            if isinstance(kw, tuple):
                # whole phrase
                if kw[0] in lowered:
                    score += kw[1]
            else:
                if re.search(rf"\b{re.escape(kw)}\b", lowered):
                    score += 1
        return score


PACKS: List[ChallengePack] = []


def register(pack):
    # Allow use as ``@register`` on a class: the *instance* is registered
    # but the decorator returns the original class so ``GenericDesignPack()``
    # in classify() keeps working.
    target = pack() if isinstance(pack, type) else pack
    PACKS.append(target)
    return pack


def classify(title: str, description: str, constraints: List[str]) -> ChallengePack:
    """Pick the best-matching pack, or the honest SPEC-ONLY fallback."""
    text = " ".join([title or "", description or "", " ".join(constraints or [])])
    best: Optional[ChallengePack] = None
    best_score = 0
    for pack in PACKS:
        s = pack.match_score(text)
        if s > best_score:
            best, best_score = pack, s
    if best is not None and best_score >= best.min_score:
        return best
    from app.services.packs.generic import GenericDesignPack
    return GenericDesignPack()
