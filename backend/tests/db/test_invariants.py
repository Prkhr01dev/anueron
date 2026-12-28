from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from sqlalchemy import Engine, delete, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.actions.models import Decision, Proposal, ProposalStatus
from app.assistant.models import AssistantMessage
from app.calls.models import (
    OPEN_STATES,
    Call,
    CallSource,
    CallState,
    Direction,
    NotCalled,
    Run,
    RunPerson,
    Utterance,
)
from app.commerce.models import Product, StockReason
from app.core.db import Base
from app.core.ids import new_id
from app.evidence.models import FieldValue, ReviewReason, ValueEvidence, ValueStatus
from app.identity.models import Invitation
from app.identity.models import Session as LoginSession
from app.jobs.models import Job, JobStatus
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.models import Playbook, PlaybookVersion
from tests.db.world import (
    LINE_HASH,
    NOW,
    OPENING_STOCK,
    TICKET_HASH,
    World,
    build_world,
    contact,
    invitation,
    new_run,
    password_reset,
    product,
    save,
    suppression,
    user,
)

MANAGER_HASH = b"m" * 32
MANAGER: dict[str, object] = {
    "manager_phone_encrypted": b"sealed",
    "manager_phone_hash": MANAGER_HASH,
    "manager_phone_last4": "0001",
}

EARLIER = NOW.replace(year=2025)
PLAINTEXT_PHONE = b"+910000000000"


@pytest.fixture
def db(sync_engine: Engine) -> Iterator[Session]:
    with Session(sync_engine) as session:
        yield session


@pytest.fixture
def world(db: Session) -> World:
    return build_world(db)


def available(db: Session, product_id: UUID) -> int | None:
    return db.scalar(select(Product.available).where(Product.id == product_id))


# Each case names the rule that must reject the row.
REJECTED_ROWS: list[tuple[str, Callable[[World], Base]]] = [
    ("ck_users_email_lower_case", lambda w: user(email="Owner@example.test")),
    ("ck_users_role", lambda w: user(role="admin")),
    (
        "ck_assistant_messages_phones_are_sealed",
        lambda w: AssistantMessage(
            user_id=w.owner,
            chat_id=w.owner,
            text="Call [P1]",
            reply="",
            outline="",
            cards=[],
            suggestions=[],
            phones_encrypted=[b"sealed"],
            phones_hash=[],
            prompt_version="v1",
        ),
    ),
    (
        "fk_sessions_user_id",
        lambda w: LoginSession(token_hash=b"x", user_id=new_id(), expires_at=NOW),
    ),
    ("uq_invitations_one_open", lambda w: invitation()),
    ("ck_invitations_email_lower_case", lambda w: invitation(email="New@example.test")),
    ("ck_invitations_role_is_staff", lambda w: invitation(email="new@example.test", role="demo")),
    ("ck_invitations_token_hash_length", lambda w: invitation(token_hash=b"token")),
    ("ck_invitations_one_outcome", lambda w: invitation(accepted_at=NOW, revoked_at=NOW)),
    ("uq_password_resets_user_id", lambda w: password_reset(w.owner)),
    (
        "ck_password_resets_token_hash_length",
        lambda w: password_reset(w.owner, token_hash=b"token"),
    ),
    ("uq_playbooks_business_id_key", lambda w: Playbook(key="test", name="Again")),
    ("uq_playbook_versions_one_draft", lambda w: w.version()),
    (
        "uq_playbook_versions_playbook_id_version",
        lambda w: w.version(version=1, published_at=NOW, published_by=w.owner),
    ),
    ("ck_playbook_versions_published_at_and_by_together", lambda w: w.version(published_at=NOW)),
    ("ck_playbook_versions_version_positive", lambda w: w.version(version=0)),
    ("ck_playbook_versions_revision_positive", lambda w: w.version(revision=0)),
    ("ck_contacts_phone_hash_length", lambda w: contact(phone_hash=PLAINTEXT_PHONE)),
    ("ck_contacts_phone_encrypted_length", lambda w: contact(phone_encrypted=PLAINTEXT_PHONE)),
    ("ck_contacts_phone_last4_digits", lambda w: contact(phone_last4="0000000000")),
    ("ck_suppressions_phone_hash_length", lambda w: suppression(phone_hash=PLAINTEXT_PHONE)),
    ("ck_consents_consent_purpose", lambda w: w.consent(purpose="everything")),
    ("uq_consents_one_active", lambda w: w.consent()),
    ("ck_consents_withdrawn_after_granted", lambda w: w.consent(withdrawn_at=EARLIER)),
    ('"playbook_spec" of relation "calls"', lambda w: w.new_call(playbook_spec=None)),
    ("ck_calls_run_is_outbound", lambda w: w.run_call(direction=Direction.INBOUND)),
    (
        "ck_calls_outbound_phone_has_run_and_contact",
        lambda w: w.new_call(
            direction=Direction.OUTBOUND, source=CallSource.PHONE, contact_id=w.contact
        ),
    ),
    (
        "fk_calls_run_id_playbook_version_id",
        lambda w: w.run_call(playbook_version_id=w.draft),
    ),
    ("ck_calls_run_call_has_person_and_attempt", lambda w: w.run_call(attempt=None)),
    ("ck_calls_run_call_has_person_and_attempt", lambda w: w.new_call(attempt=1)),
    ("ck_calls_attempt_limit", lambda w: w.run_call(attempt=3)),
    ("ck_calls_only_cancelled_is_refused", lambda w: w.run_call(refusal=NotCalled.STOPPED)),
    ("uq_run_people_run_id_contact_id", lambda w: RunPerson(run_id=w.run, contact_id=w.contact)),
    ("ck_runs_message_length", lambda w: new_run(w.published, w.owner, message="x" * 301)),
    ("ck_runs_stopped_at_and_by_together", lambda w: new_run(w.published, w.owner, stopped_at=NOW)),
    ("ck_calls_cost_not_negative", lambda w: w.new_call(cost_paise=-1)),
    ("ck_calls_ended_after_started", lambda w: w.new_call(ended_at=EARLIER)),
    ("ck_calls_nonce_hash_length", lambda w: w.new_call(nonce_hash=b"plain")),
    ("ck_calls_call_state", lambda w: w.new_call(state="lost")),
    ("ck_calls_recording_not_empty", lambda w: w.new_call(recording_ms=0)),
    ("ck_calls_only_browser_has_tester", lambda w: w.browser_call(tester_id=None)),
    ("ck_calls_only_browser_has_tester", lambda w: w.new_call(tester_id=w.owner)),
    ("uq_calls_one_live_per_tester", lambda w: w.browser_call()),
    ("uq_calls_one_live_per_tester", lambda w: w.browser_call(state=CallState.IN_PROGRESS)),
    ("uq_calls_nonce_hash", lambda w: w.new_call(nonce_hash=TICKET_HASH)),
    ("uq_jobs_subject_id_kind", lambda w: w.job()),
    ("ck_jobs_job_status", lambda w: w.job(kind="other", status="paused")),
    ("ck_jobs_attempts_not_negative", lambda w: w.job(kind="other", attempts=-1)),
    (
        "ck_jobs_only_running_has_lease",
        lambda w: w.job(kind="other", status=JobStatus.RUNNING),
    ),
    ("ck_jobs_only_running_has_lease", lambda w: w.job(kind="other", leased_until=NOW)),
    ("ck_jobs_failed_has_error", lambda w: w.job(kind="other", status=JobStatus.FAILED)),
    ("ck_jobs_error_is_code", lambda w: w.job(kind="other", error="Caller said +91 00000")),
    ("uq_phone_lines_phone_hash", lambda w: w.phone_line(phone_hash=LINE_HASH)),
    ("ck_phone_lines_phone_hash_length", lambda w: w.phone_line(phone_hash=PLAINTEXT_PHONE)),
    ("ck_phone_lines_phone_last4_digits", lambda w: w.phone_line(phone_last4="0000000000")),
    ("ck_phone_lines_manager_phone_whole", lambda w: w.phone_line(manager_phone_last4="0001")),
    (
        "ck_phone_lines_manager_phone_hash_length",
        lambda w: w.phone_line(**MANAGER | {"manager_phone_hash": PLAINTEXT_PHONE}),
    ),
    (
        "ck_phone_lines_manager_phone_last4_digits",
        lambda w: w.phone_line(**MANAGER | {"manager_phone_last4": "0000000000"}),
    ),
    (
        "ck_phone_lines_manager_is_not_the_line",
        lambda w: w.phone_line(**MANAGER | {"phone_hash": MANAGER_HASH}),
    ),
    ("fk_phone_lines_playbook_id", lambda w: w.phone_line(playbook_id=new_id())),
    ("uq_webhook_events_event_key", lambda w: w.webhook_event()),
    ("fk_webhook_events_call_id", lambda w: w.webhook_event(event_key="2", call_id=new_id())),
    ("uq_utterances_call_id_seq", lambda w: w.new_utterance(seq=0)),
    ("ck_utterances_seq_not_negative", lambda w: w.new_utterance(seq=-1)),
    ("ck_utterances_valid_time_range", lambda w: w.new_utterance(start_ms=901)),
    ("uq_field_values_call_id_field_key_item_index", lambda w: w.new_value(field_key="items")),
    ("ck_field_values_verified_has_evidence", lambda w: w.new_value(status=ValueStatus.VERIFIED)),
    (
        "ck_field_values_verified_was_checked",
        lambda w: w.new_value(
            status=ValueStatus.VERIFIED,
            confirmed_by_utterance_id=w.utterance,
            prism_score=None,
        ),
    ),
    (
        "ck_field_values_only_review_has_reason",
        lambda w: w.new_value(
            status=ValueStatus.REFUSED, value=None, review_reason=ReviewReason.UNCLEAR
        ),
    ),
    ("ck_usage_events_cost_not_negative", lambda w: w.usage(cost_paise=-1)),
    ("ck_usage_events_tokens_not_negative", lambda w: w.usage(input_tokens=-1)),
    ("ck_usage_events_latency_not_negative", lambda w: w.usage(latency_ms=-1)),
    ("uq_proposals_call_id_action", lambda w: w.proposal(action="create_order")),
    (
        "fk_field_values_id_confirmed_by_utterance_id",
        lambda w: w.new_value(
            status=ValueStatus.VERIFIED, confirmed_by_utterance_id=w.other_utterance
        ),
    ),
    ("ck_field_values_blank_has_no_value", lambda w: w.new_value(status=ValueStatus.NOT_STATED)),
    ("ck_field_values_prism_score_is_probability", lambda w: w.new_value(prism_score=1.5)),
    ("ck_field_values_item_index_not_negative", lambda w: w.new_value(item_index=-1)),
    ("fk_value_evidence_utterance_id", lambda w: w.evidence(utterance_id=w.other_utterance)),
    ("fk_value_evidence_field_value_id", lambda w: w.evidence(call_id=new_id())),
    ("ck_proposals_version_positive", lambda w: w.proposal(version=0)),
    ("ck_proposals_starts_as_original", lambda w: w.proposal(payload={"quantity": 2})),
    (
        '"original_payload" of relation "proposals"',
        lambda w: w.proposal(version=2, original_payload=None),
    ),
    ("uq_proposal_edits_proposal_id_from_version", lambda w: w.edit()),
    ("ck_proposal_edits_from_version_positive", lambda w: w.edit(from_version=0)),
    # The proposal is still ready, so it cannot have an approved decision.
    ("fk_approvals_proposal_id", lambda w: w.approval()),
    ("ck_approvals_approved_has_payload", lambda w: w.approval(final_payload=None)),
    (
        "ck_approvals_declined_has_reason",
        lambda w: w.approval(decision=Decision.DECLINED, final_payload=None, reason="  "),
    ),
    ("uq_products_business_id_name", lambda w: product(name="Taken")),
    ("available_starts_at_zero", lambda w: product(available=5)),
    ('"approval_id" of relation "orders"', lambda w: w.new_order(approval_id=None)),
    ("uq_orders_approval_id", lambda w: w.new_order(approval_id=w.approved)),
    ("fk_orders_approval_id", lambda w: w.new_order(approval_id=w.declined)),
    ("uq_order_lines_order_id_product_id", lambda w: w.line()),
    ("ck_order_lines_quantity_positive", lambda w: w.line(quantity=0)),
    ("uq_order_steps_order_id_number", lambda w: w.step()),
    ("ck_order_steps_number_positive", lambda w: w.step(number=0)),
    ("ck_order_steps_order_stage", lambda w: w.step(number=2, stage="cancelled")),
    ("ck_order_steps_first_moves_on", lambda w: w.step(stage="to_prepare")),
    ("uq_dispatches_order_id_number", lambda w: w.dispatch(number=1)),
    ("ck_dispatches_dispatch_way", lambda w: w.dispatch(way="by_post")),
    ("ck_dispatches_vehicle_has_details", lambda w: w.dispatch(driver=None)),
    ("ck_dispatches_vehicle_has_details", lambda w: w.dispatch(way="collected")),
    ("uq_bills_business_id_year_number", lambda w: w.new_bill(number=1)),
    ("ck_bills_number_positive", lambda w: w.new_bill(number=0)),
    ("ck_bills_delivery_not_negative", lambda w: w.new_bill(delivery_paise=-1)),
    ("ck_bills_discount_not_negative", lambda w: w.new_bill(discount_paise=-1)),
    ("ck_bill_lines_price_positive", lambda w: w.bill_line(price_paise=0)),
    ("uq_bill_lines_bill_id_order_line_id", lambda w: w.bill_line()),
    ("fk_stock_movements_approval_id", lambda w: w.movement(approval_id=w.declined)),
    ("ck_stock_movements_one_authority", lambda w: w.movement(approval_id=None)),
    (
        "ck_stock_movements_one_authority",
        lambda w: w.movement(imported_by=w.owner, reason=StockReason.OPENING_STOCK, change=1),
    ),
    (
        "ck_stock_movements_import_is_opening_stock",
        lambda w: w.movement(approval_id=None, imported_by=w.owner),
    ),
    (
        "ck_stock_movements_change_not_zero",
        lambda w: w.movement(change=0, reason=StockReason.ADJUSTMENT),
    ),
    ("ck_stock_movements_change_sign_fits_reason", lambda w: w.movement(change=1)),
    (
        "uq_stock_movements_one_opening",
        lambda w: w.movement(
            approval_id=None, imported_by=w.owner, reason=StockReason.OPENING_STOCK, change=1
        ),
    ),
    ("ck_products_price_positive", lambda w: product(price_paise=0)),
    ("ck_products_available_not_negative", lambda w: w.movement(change=-OPENING_STOCK - 1)),
    ("fk_notifications_approval_id", lambda w: w.notification(approval_id=w.declined)),
    ("uq_notifications_approval_id_recipient_id_template", lambda w: w.notification()),
    ("ck_notifications_notification_status", lambda w: w.message(status="read")),
    ("ck_notifications_problem_has_reason", lambda w: w.message(status="failed")),
    ("ck_notifications_problem_has_reason", lambda w: w.message(reason="no_consent")),
    (
        "ck_notifications_reason_is_code",
        lambda w: w.message(status="failed", reason="Call +91 00000"),
    ),
    ("ck_notifications_sent_has_provider_id", lambda w: w.message(status="sent")),
    (
        "ck_notifications_unsent_has_no_provider_id",
        lambda w: w.message(provider_message_id="wamid.1"),
    ),
]


@pytest.mark.parametrize(("rule", "build"), REJECTED_ROWS)
def test_rejects_row(db: Session, world: World, rule: str, build: Callable[[World], Base]) -> None:
    save(db, product(name="Taken"))
    with pytest.raises(IntegrityError, match=rule):
        save(db, build(world))


@pytest.mark.parametrize(
    "table",
    [
        "audit_events",
        "approvals",
        "orders",
        "order_lines",
        "order_steps",
        "dispatches",
        "bills",
        "bill_lines",
        "proposal_edits",
        "stock_movements",
    ],
)
@pytest.mark.parametrize(
    "statement", ["UPDATE {} SET created_at = now()", "DELETE FROM {}", "TRUNCATE {} CASCADE"]
)
def test_append_only(db: Session, world: World, table: str, statement: str) -> None:
    with pytest.raises(IntegrityError, match="append_only"):
        db.execute(text(statement.format(table)))


def test_draft_can_change_until_published(db: Session, world: World) -> None:
    draft = update(PlaybookVersion).where(PlaybookVersion.id == world.draft)
    db.execute(draft.values(spec={"goal": "edited"}, revision=2))
    db.execute(draft.values(published_at=NOW, published_by=world.owner))

    with pytest.raises(IntegrityError, match="published_is_immutable"):
        db.execute(draft.values(spec={"goal": "edited again"}))


def test_published_version_cannot_be_deleted(db: Session, world: World) -> None:
    with pytest.raises(IntegrityError, match="published_is_immutable"):
        db.execute(delete(PlaybookVersion).where(PlaybookVersion.id == world.published))


def test_verified_value_keeps_its_evidence(db: Session, world: World) -> None:
    value = update(FieldValue).where(FieldValue.id == world.value)
    save(db, world.evidence())
    db.execute(value.values(status=ValueStatus.VERIFIED, confirmed_by_utterance_id=world.utterance))

    with pytest.raises(IntegrityError, match="fk_field_values_id_confirmed_by_utterance_id"):
        db.execute(delete(ValueEvidence))


def test_reextraction_can_replace_values_but_not_cited_words(db: Session, world: World) -> None:
    value = save(db, world.new_value(field_key="another")).id
    save(db, world.evidence(field_value_id=value))
    with pytest.raises(IntegrityError, match="fk_value_evidence_utterance_id"), db.begin_nested():
        db.execute(delete(Utterance).where(Utterance.id == world.utterance))

    db.execute(delete(FieldValue).where(FieldValue.id == value))

    assert db.scalar(select(ValueEvidence)) is None


@pytest.mark.parametrize("outcome", ["accepted_at", "revoked_at"])
def test_closed_invitation_can_be_replaced(db: Session, world: World, outcome: str) -> None:
    db.execute(update(Invitation).values({outcome: NOW}))

    save(db, invitation())


def test_call_keeps_the_spec_it_used(db: Session, world: World) -> None:
    db.execute(update(Call).values(cost_paise=100))

    with pytest.raises(IntegrityError, match="playbook_spec_is_immutable"):
        db.execute(update(Call).values(playbook_spec={"goal": "edited"}))


def test_tester_can_call_again_once_the_last_call_ends(db: Session, world: World) -> None:
    db.execute(update(Call).values(state=CallState.PROCESSING))

    save(db, world.browser_call())


def test_simultaneous_browser_calls_start_only_one(sync_engine: Engine) -> None:
    with Session(sync_engine) as db:
        world = build_world(db)
        db.execute(update(Call).values(state=CallState.COMPLETED))
        db.commit()

    def start_call(_: int) -> bool:
        with Session(sync_engine) as db:
            try:
                save(db, world.browser_call())
                db.commit()
            except IntegrityError:
                return False
            return True

    with ThreadPoolExecutor() as pool:
        assert sorted(pool.map(start_call, range(2))) == [False, True]


@pytest.mark.parametrize("state", OPEN_STATES)
def test_nobody_has_two_open_calls_from_runs(db: Session, world: World, state: CallState) -> None:
    second = save(db, new_run(world.published, world.owner)).id
    save(db, RunPerson(run_id=second, contact_id=world.contact))
    save(db, world.run_call(state=CallState.QUEUED))

    with pytest.raises(IntegrityError, match="uq_calls_one_open_per_person"):
        save(db, world.run_call(run_id=second, state=state))


def test_a_run_calls_only_the_people_it_was_launched_for(db: Session, world: World) -> None:
    stranger = save(db, contact()).id

    with pytest.raises(IntegrityError, match="fk_calls_run_id_contact_id"):
        save(db, world.run_call(contact_id=stranger))


def test_a_run_makes_each_attempt_once(db: Session, world: World) -> None:
    save(db, world.run_call(state=CallState.CANCELLED))
    save(db, world.run_call())
    save(db, world.run_call(attempt=2))

    with pytest.raises(IntegrityError, match="uq_calls_attempt"):
        save(db, world.run_call(attempt=2))


def test_a_launched_run_changes_only_by_being_stopped(db: Session, world: World) -> None:
    run = update(Run).where(Run.id == world.run)
    for change in ({"message": "Something else"}, {"source": CallSource.BROWSER}):
        with pytest.raises(IntegrityError, match="launched_run_is_fixed"), db.begin_nested():
            db.execute(run.values(change))
    db.execute(run.values(stopped_at=NOW, stopped_by=world.owner))

    with pytest.raises(IntegrityError, match="launched_run_is_fixed"):
        db.execute(run.values(stopped_at=None, stopped_by=None))


def test_job_moves_through_its_life(db: Session, world: World) -> None:
    job = update(Job).where(Job.subject_id == world.call)
    db.execute(job.values(status=JobStatus.RUNNING, leased_until=NOW, attempts=1))
    db.execute(job.values(status=JobStatus.QUEUED, leased_until=None, error="not_ready"))
    db.execute(job.values(status=JobStatus.FAILED))

    assert db.scalar(select(Job.error).where(Job.status == JobStatus.FAILED)) == "not_ready"


def test_proposal_edit_needs_a_new_version(db: Session, world: World) -> None:
    proposal = update(Proposal).where(Proposal.id == world.ready)
    db.execute(proposal.values(payload={"quantity": 2}, version=2))

    with pytest.raises(IntegrityError, match="new_payload_needs_new_version"), db.begin_nested():
        db.execute(proposal.values(payload={"quantity": 3}))
    with pytest.raises(IntegrityError, match="original_payload_is_immutable"):
        db.execute(proposal.values(original_payload={"quantity": 2}, version=3))


def test_approval_binds_to_the_version_seen(db: Session, world: World) -> None:
    proposal = update(Proposal).where(Proposal.id == world.ready)
    db.execute(proposal.values(version=2, status=ProposalStatus.APPROVED))
    with pytest.raises(IntegrityError, match="fk_approvals_proposal_id"), db.begin_nested():
        save(db, world.approval(proposal_version=1))

    save(db, world.approval(proposal_version=2))


@pytest.mark.parametrize("change", [{"status": ProposalStatus.READY}, {"version": 2}])
def test_decided_proposal_cannot_be_reopened(
    db: Session, world: World, change: dict[str, object]
) -> None:
    decided = select(Proposal.id).where(Proposal.status == ProposalStatus.APPROVED)
    with pytest.raises(IntegrityError, match="fk_approvals_proposal_id"):
        db.execute(update(Proposal).where(Proposal.id.in_(decided)).values(**change))


def test_proposal_is_decided_once(db: Session, world: World) -> None:
    proposal_id = db.scalar(select(Proposal.id).where(Proposal.status == ProposalStatus.APPROVED))
    with pytest.raises(IntegrityError, match="uq_approvals_proposal_id"):
        save(db, world.approval(proposal_id=proposal_id))


def test_approval_decision_cannot_be_written(db: Session, world: World) -> None:
    order = world.new_order(approval_id=world.declined, approval_decision=Decision.DECLINED)
    with pytest.raises(DBAPIError, match="approval_decision"):
        save(db, order)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (NotificationStatus.PREVIEW, NotificationStatus.QUEUED),
        (NotificationStatus.PREVIEW, NotificationStatus.SENDING),
        (NotificationStatus.UNKNOWN, NotificationStatus.QUEUED),
        (NotificationStatus.UNKNOWN, NotificationStatus.SENDING),
        (NotificationStatus.FAILED, NotificationStatus.QUEUED),
        (NotificationStatus.SENT, NotificationStatus.SENDING),
        (NotificationStatus.DELIVERED, NotificationStatus.SENT),
    ],
)
def test_a_message_cannot_be_sent_again(
    db: Session, world: World, before: NotificationStatus, after: NotificationStatus
) -> None:
    has_id = before in (NotificationStatus.SENT, NotificationStatus.DELIVERED)
    failed = before in (NotificationStatus.FAILED, NotificationStatus.UNKNOWN)
    changes = {
        "status": before,
        "provider_message_id": "wamid.1" if has_id else None,
        "reason": "whatsapp_timeout" if failed else None,
    }
    message = save(db, world.message(**changes))

    with pytest.raises(IntegrityError, match="message_leaves_once"):
        db.execute(update(Notification).where(Notification.id == message.id).values(status=after))


@pytest.mark.parametrize(
    "change", [{"body": "Edited"}, {"parameters": ["Test", "99 packets"]}, {"template": "other"}]
)
def test_a_message_stays_as_approved(db: Session, world: World, change: dict[str, object]) -> None:
    with pytest.raises(IntegrityError, match="message_is_as_approved"):
        db.execute(update(Notification).values(**change))


def test_available_follows_the_ledger(db: Session, world: World) -> None:
    save(db, world.movement(change=-4))
    assert available(db, world.product) == OPENING_STOCK - 4

    with pytest.raises(IntegrityError, match="available_follows_ledger"):
        db.execute(update(Product).values(available=99))


def test_simultaneous_orders_cannot_oversell(sync_engine: Engine) -> None:
    with Session(sync_engine) as db:
        world = build_world(db)
        db.commit()

    def take_stock(approval_id: UUID) -> bool:
        with Session(sync_engine) as db:
            try:
                save(db, world.movement(approval_id=approval_id, change=1 - OPENING_STOCK))
                db.commit()
            except IntegrityError:
                return False
            return True

    with ThreadPoolExecutor() as pool:
        results = list(pool.map(take_stock, [world.approved, world.unused_approval]))

    assert sorted(results) == [False, True]
    with Session(sync_engine) as db:
        assert available(db, world.product) == 1
