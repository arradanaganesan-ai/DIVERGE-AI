"""Blind-mode identity masking, enforced at the API boundary.

When a run is submitted with ``blind_mode=True``, agent identities are
withheld from *reviewers* (API consumers) until the run reaches a terminal
state.  The database keeps the truthful record — masking happens only while
serializing responses for a non-terminal blind run, so the audit trail stays
accurate and the reveal at convergence is complete.

Scoring itself never uses identity (see ``scoring.score_proposals``), so
masking cannot change any number: it only stops the *display* of identity
from biasing a human reviewer mid-run.
"""
from __future__ import annotations

import json
from typing import Any

from app.services.agents import AGENT_PERSONAS

#: Run states after which identities are revealed (the run has converged,
#: so there is nothing left to blind).
TERMINAL_STATES = {"CONVERGED", "FAILED"}

_LETTERS = "ABCDE"


def _identity_map(proposals: list[dict[str, Any]]) -> dict[str, str]:
    """Stable per-run pseudonyms: first proposal -> AGENT-A, ...

    Every known persona receives a pseudonym (even one without a proposal
    in this payload) so a challenge/owner reference can never leak an
    unmapped identity.
    """
    mapping: dict[str, str] = {}
    for i, p in enumerate(proposals or []):
        agent_id = p.get("agent_id")
        if agent_id and agent_id not in mapping:
            mapping[agent_id] = f"AGENT-{_LETTERS[i % len(_LETTERS)]}"
    for agent_id in AGENT_PERSONAS:
        if agent_id not in mapping:
            mapping[agent_id] = f"AGENT-{_LETTERS[len(mapping) % len(_LETTERS)]}"
    return mapping


def mask_text(text: str, mapping: dict[str, str]) -> str:
    """Replace persona display names and agent ids inside free text."""
    if not text:
        return text
    # Display names first (they contain the ids' words anyway).
    for persona in AGENT_PERSONAS.values():
        name = persona.get("name")
        if name and name in text:
            # map display name via its agent id
            for agent_id, pseudo in mapping.items():
                if AGENT_PERSONAS.get(agent_id, {}).get("name") == name:
                    text = text.replace(name, pseudo)
                    break
    for agent_id, pseudo in mapping.items():
        text = text.replace(agent_id, pseudo)
    return text


def _mask_event(event: dict[str, Any], mapping: dict[str, Any]) -> dict[str, Any]:
    """Mask one decision-event dict (shallow copies only)."""
    if event.get("summary"):
        event = {**event, "summary": mask_text(event["summary"], mapping)}
    # Mask under the SAME key the frame uses: replay/WS frames use
    # "evidence", serialized DecisionEvent rows use "evidence_payload".
    payload_key = None
    if isinstance(event.get("evidence_payload"), dict):
        payload_key = "evidence_payload"
    elif isinstance(event.get("evidence"), dict):
        payload_key = "evidence"
    if payload_key:
        try:
            raw = json.dumps(event[payload_key])
            masked = mask_text(raw, mapping)
            event = {**event, payload_key: json.loads(masked)}
        except (TypeError, ValueError):
            pass
    return event


def should_mask(run_status: str | None, blind_mode: bool) -> bool:
    return bool(blind_mode) and run_status not in TERMINAL_STATES


def mask_run_dict(run: dict[str, Any]) -> dict[str, Any]:
    """Mask identities on a serialized run dict (in place is safe: the dict
    is built fresh per request).  No-op for non-blind or terminal runs."""
    if not should_mask(run.get("status"), run.get("blind_mode")):
        return run

    proposals = run.get("proposals") or []
    mapping = _identity_map(proposals)

    for p in proposals:
        pseudo = mapping.get(p.get("agent_id"))
        if pseudo:
            autopsy = p.get("autopsy_report")
            p["agent_id"] = pseudo
            p["agent_name"] = pseudo.replace("-", " ")
            p["agent_persona"] = "Identity sealed during blind evaluation"
            if autopsy:
                p["autopsy_report"] = mask_text(autopsy, mapping)

    for c in run.get("challenges") or []:
        challenger = c.get("challenger_agent_id")
        if challenger in mapping:
            c["challenger_agent_id"] = mapping[challenger]
        for field in ("issue_description", "supporting_argument",
                      "response_from_owner", "test_required"):
            if c.get(field):
                c[field] = mask_text(c[field], mapping)

    events = run.get("decision_events") or []
    run["decision_events"] = [_mask_event(e, mapping) for e in events]

    # A winner can only exist post-convergence, but be defensive: never
    # leak an identity-bearing winner id while still blind.
    if run.get("winner_agent_id") in mapping:
        run["winner_agent_id"] = None
    if run.get("winner_reason"):
        run["winner_reason"] = mask_text(run["winner_reason"], mapping)

    run["blind_masked"] = True
    return run


def mask_event_dict(event: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    """Mask a single live WebSocket event frame."""
    return _mask_event(event, mapping)


def identity_map_for(run: dict[str, Any]) -> dict[str, str]:
    """Pseudonym map for a run, for masking live WS frames."""
    if not should_mask(run.get("status"), run.get("blind_mode")):
        return {}
    return _identity_map(run.get("proposals") or [])
