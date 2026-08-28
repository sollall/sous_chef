from __future__ import annotations

from sous_chef.audit import logger as audit_logger
from sous_chef.db.session import get_session
from sous_chef.qa.llm import QAResult


def test_record_and_for_person_roundtrip():
    with get_session() as session:
        audit_logger.record(
            session,
            asked_by="manager1",
            question="alice の先週の状況は？",
            result=QAResult(answer="PRを1件マージしました。", had_unverified_flag=False, targets=["alice"]),
        )
        audit_logger.record(
            session,
            asked_by="manager1",
            question="bob の状況は？",
            result=QAResult(answer="Issueを1件オープンしました。", had_unverified_flag=True, targets=["bob"]),
        )

    with get_session() as session:
        alice_log = audit_logger.for_person(session, "alice")
        bob_log = audit_logger.for_person(session, "bob")

    assert len(alice_log) == 1
    assert alice_log[0].question == "alice の先週の状況は？"
    assert len(bob_log) == 1
    assert bob_log[0].had_unverified_flag is True
