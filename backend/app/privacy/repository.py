"""Queries that delete personal data. The only code that may change a saved decision's text."""

from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    TEXT,
    ColumnElement,
    Delete,
    LargeBinary,
    Select,
    Update,
    case,
    cast,
    delete,
    exists,
    func,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.actions.models import Approval, Proposal, ProposalEdit
from app.assistant.models import LONGEST_QUOTE, AssistantMessage
from app.callers.models import SaidName
from app.calls.conditions import OPEN, opt_out_unknown
from app.calls.models import Call, RunPerson, Utterance
from app.calls.who import number_ending
from app.commerce.models import Order
from app.contacts.models import Consent, Contact, ContactKind, Suppression
from app.core.fields import PERSONAL, FieldType
from app.core.paging import AnyRow
from app.evidence.models import FieldValue
from app.evidence.phones import phone_spans
from app.jobs.models import Job, JobStatus
from app.notifications.models import Notification, NotificationStatus
from app.quotes.models import IndexedExchange
from app.themes.models import AnswerGrouping, GroupedAnswer
from app.webhooks.models import WebhookEvent

REMOVED = "Removed to protect privacy."
# The fewest characters of an answer that can point at the person who gave it.
_TELLING = 12
_FREE = {FieldType.TEXT, *PERSONAL}

# When the call took place, or was asked for if it never began.
_happened_at = func.coalesce(Call.ended_at, Call.started_at, Call.created_at)


async def lock_calls_of(session: AsyncSession, contact_id: UUID) -> Sequence[Call]:
    statement = select(Call).where(Call.contact_id == contact_id).order_by(Call.id)
    return (await session.scalars(statement.with_for_update())).all()


async def lock_call(session: AsyncSession, call_id: UUID) -> Call | None:
    """None while someone else works on it."""
    statement = select(Call).where(Call.id == call_id, Call.erased_at.is_(None))
    return await session.scalar(statement.with_for_update(skip_locked=True))


async def lock_proposals(session: AsyncSession, calls: Collection[UUID]) -> Sequence[Proposal]:
    statement = select(Proposal).where(Proposal.call_id.in_(calls)).order_by(Proposal.id)
    return (await session.scalars(statement.with_for_update())).all()


async def lock_contact(session: AsyncSession, contact_id: UUID) -> Contact | None:
    return await session.get(Contact, contact_id, with_for_update=True)


def messages_about(calls: Collection[UUID], contact_id: UUID | None) -> ColumnElement[bool]:
    approvals = _approvals_of(calls)
    about = Notification.approval_id.in_(approvals)
    return or_(about, Notification.recipient_id == contact_id) if contact_id else about


async def lock_messages(
    session: AsyncSession, calls: Collection[UUID], contact_id: UUID | None
) -> Sequence[Notification]:
    statement = select(Notification).where(messages_about(calls, contact_id))
    return (await session.scalars(statement.order_by(Notification.id).with_for_update())).all()


async def lock_jobs(session: AsyncSession, subjects: Collection[UUID]) -> Sequence[Job]:
    """While these are held, no worker can start one of them."""
    statement = select(Job).where(Job.subject_id.in_(subjects)).order_by(Job.id)
    return (await session.scalars(statement.with_for_update())).all()


async def counts(session: AsyncSession, contact: Contact) -> AnyRow:
    own_calls = (await session.scalars(select(Call.id).where(Call.contact_id == contact.id))).all()
    chats = await chats_about(session, contact, own_calls)
    calls = select(Call.id).where(Call.contact_id == contact.id)
    proposals = select(Proposal.id).where(Proposal.call_id.in_(calls))

    def count(table: type, *chosen: ColumnElement[bool]) -> ColumnElement[int]:
        return select(func.count()).select_from(table).where(*chosen).scalar_subquery()

    of_contact = Call.contact_id == contact.id
    statement = select(
        count(Call, of_contact).label("calls"),
        count(Call, of_contact, Call.recording_ms.is_not(None)).label("recordings"),
        count(Call, of_contact, Call.interaction_id.is_not(None)).label("copies_at_sarvam"),
        count(Utterance, Utterance.call_id.in_(calls)).label("transcript_lines"),
        count(FieldValue, FieldValue.call_id.in_(calls)).label("values"),
        count(Notification, Notification.recipient_id == contact.id).label("messages"),
        count(AssistantMessage, chats).label("chat_messages"),
        count(Proposal, Proposal.id.in_(proposals), Proposal.status.in_(OPEN)).label(
            "open_requests"
        ),
        count(Approval, Approval.proposal_id.in_(proposals)).label("decisions_kept"),
        count(Order, Order.approval_id.in_(_approvals_of(calls))).label("orders_kept"),
        or_(
            exists().where(Suppression.phone_hash == contact.phone_hash),
            exists().where(of_contact, opt_out_unknown),
        ).label("stays_blocked"),
    )
    return (await session.execute(statement)).one()


async def unread_contacts(session: AsyncSession, calls: Collection[UUID]) -> Sequence[AnyRow]:
    """Whoever may have asked, in one of these calls, not to be called again."""
    statement = (
        select(Contact.id, Contact.phone_hash)
        .join(Call, Call.contact_id == Contact.id)
        .where(Call.id.in_(calls), opt_out_unknown)
        .distinct()
    )
    return (await session.execute(statement)).all()


async def versions(session: AsyncSession, contact_id: UUID) -> Sequence[AnyRow]:
    """Which records the counts stand for, so that a swap with equal counts is noticed too."""
    calls = select(Call.id, Call.state, Proposal.id, Proposal.version, Proposal.status)
    calls = calls.outerjoin(Proposal, Proposal.call_id == Call.id)
    return (
        await session.execute(
            calls.where(Call.contact_id == contact_id).order_by(Call.id, Proposal.id)
        )
    ).all()


async def allow_erasing(session: AsyncSession) -> None:
    """Until the transaction ends, triggers let the text of a decision be cleared."""
    await session.execute(select(func.set_config("app.erasing", "on", True)))


async def delete_words(session: AsyncSession, calls: Collection[UUID]) -> None:
    """Values go first: their evidence points at the words. Cards name the calls."""
    await _run(
        session,
        delete(AssistantMessage).where(_points_at(calls)),
        delete(IndexedExchange).where(IndexedExchange.call_id.in_(calls)),
        # Whole groupings, because a label may repeat what this person said.
        delete(AnswerGrouping).where(
            AnswerGrouping.id.in_(
                select(GroupedAnswer.grouping_id)
                .join(FieldValue, FieldValue.id == GroupedAnswer.field_value_id)
                .where(FieldValue.call_id.in_(calls))
            )
        ),
        delete(FieldValue).where(FieldValue.call_id.in_(calls)),
        delete(Utterance).where(Utterance.call_id.in_(calls)),
        delete(WebhookEvent).where(WebhookEvent.call_id.in_(calls)),
        delete(Job).where(Job.subject_id.in_(calls)),
    )


async def delete_undecided(session: AsyncSession, calls: Collection[UUID]) -> None:
    undecided = select(Proposal.id).where(Proposal.call_id.in_(calls), Proposal.status.in_(OPEN))
    await _run(
        session,
        delete(ProposalEdit).where(ProposalEdit.proposal_id.in_(undecided)),
        delete(Proposal).where(Proposal.id.in_(undecided)),
    )


async def strip_decisions(
    session: AsyncSession,
    calls: Collection[UUID],
    structured_actions: Collection[str],
    personal: Collection[str],
) -> None:
    """Quantities and dates stay. Everything that a person said or typed goes.

    `personal` names the parts to clear also in what stays, such as an address.
    """
    decided = Proposal.call_id.in_(calls)
    spoken = select(Proposal.id).where(decided, Proposal.action.not_in(structured_actions))
    empty: dict[str, object] = {}
    messages = select(Notification.id).where(
        Notification.approval_id.in_(select(Approval.id).where(Approval.proposal_id.in_(spoken)))
    )
    await _run(
        session,
        delete(Job).where(Job.subject_id.in_(messages)),
        delete(Notification).where(Notification.id.in_(messages)),
        update(ProposalEdit)
        .where(ProposalEdit.proposal_id.in_(spoken))
        .values(before=empty, after=empty),
        update(Approval)
        .where(Approval.proposal_id.in_(spoken))
        .values(
            original_payload=empty,
            final_payload=case((Approval.final_payload.is_not(None), literal(empty, JSONB))),
        ),
        update(Proposal)
        .where(Proposal.id.in_(spoken))
        .values(original_payload=empty, payload=empty),
        *_without(personal, decided),
        update(Proposal).where(decided).values(warnings=[]),
        update(Approval)
        .where(Approval.id.in_(_approvals_of(calls)), Approval.reason.is_not(None))
        .values(reason=REMOVED),
    )


def _without(parts: Collection[str], decided: ColumnElement[bool]) -> list[Update]:
    keys = cast(list(parts), ARRAY(TEXT))
    proposals = select(Proposal.id).where(decided)

    def cleared(payload: InstrumentedAttribute[Any]) -> ColumnElement[Any]:
        return payload.op("-", return_type=JSONB)(keys)

    return [
        update(ProposalEdit)
        .where(ProposalEdit.proposal_id.in_(proposals))
        .values(before=cleared(ProposalEdit.before), after=cleared(ProposalEdit.after)),
        update(Approval)
        .where(Approval.proposal_id.in_(proposals))
        .values(
            original_payload=cleared(Approval.original_payload),
            final_payload=cleared(Approval.final_payload),
        ),
        update(Proposal)
        .where(decided)
        .values(
            original_payload=cleared(Proposal.original_payload),
            payload=cleared(Proposal.payload),
        ),
    ]


async def delete_contact(session: AsyncSession, contact_id: UUID) -> None:
    messages = select(Notification.id).where(Notification.recipient_id == contact_id)
    await _run(
        session,
        delete(Job).where(Job.subject_id.in_(messages)),
        delete(Notification).where(Notification.recipient_id == contact_id),
        update(Call).where(Call.contact_id == contact_id).values(contact_id=None),
        delete(RunPerson).where(RunPerson.contact_id == contact_id),
        delete(Consent).where(Consent.contact_id == contact_id),
        delete(Contact).where(Contact.id == contact_id),
    )


async def delete_chats_about(
    session: AsyncSession, contact_id: UUID, calls: Collection[UUID]
) -> None:
    """While the answers from these calls still exist, because they say which chats repeat them."""
    if contact := await session.get(Contact, contact_id):
        about = await chats_about(session, contact, calls)
        await _run(session, delete(AssistantMessage).where(about))


async def delete_old_chats(session: AsyncSession, before: datetime) -> None:
    await _run(session, delete(AssistantMessage).where(AssistantMessage.created_at < before))


def _written() -> ColumnElement[str]:
    chat = AssistantMessage
    return func.concat_ws(
        " ",
        chat.text,
        chat.reply,
        chat.outline,
        cast(chat.cards, TEXT),
        cast(chat.file, TEXT),
        func.array_to_string(chat.suggestions, " "),
    )


def _names(contact: Contact) -> ColumnElement[bool]:
    """Chats with this person's name, number or record in them. A shared name goes too."""
    about = [
        func.strpos(_written(), str(contact.id)) > 0,
        AssistantMessage.phones_hash.contains(cast([contact.phone_hash], ARRAY(LargeBinary))),
    ]
    shown = contact.name or number_ending(contact.phone_last4)
    about.append(func.strpos(func.lower(_written()), shown.lower()) > 0)
    return or_(*about)


def _points_at(calls: Collection[UUID]) -> ColumnElement[bool]:
    """Chats with one of these calls, or a request from it, in a card."""
    written = _written()
    return or_(
        exists().where(Call.id.in_(calls), func.strpos(written, cast(Call.id, TEXT)) > 0),
        exists().where(
            Proposal.call_id.in_(calls), func.strpos(written, cast(Proposal.id, TEXT)) > 0
        ),
    )


async def chats_about(
    session: AsyncSession, contact: Contact, calls: Collection[UUID]
) -> ColumnElement[bool]:
    """Chats that name this person, point at these calls, or repeat something said in them."""
    said = await session.scalars(select(SaidName.name).where(SaidName.call_id.in_(calls)))
    words = {*said, *await _own_words(session, calls)}
    repeats = [func.strpos(_written(), each) > 0 for each in words]
    return or_(_names(contact), _points_at(calls), *repeats)


async def _own_words(session: AsyncSession, calls: Collection[UUID]) -> set[str]:
    """Free answers only: a choice or a date is no one's own, and stands in many chats.

    A chat may cut an answer short, and keeps a token in the place of a phone number.
    """
    statement = (
        select(FieldValue.field_key, FieldValue.value, Call.playbook_spec)
        .join(Call, Call.id == FieldValue.call_id)
        .where(Call.id.in_(calls), func.jsonb_typeof(FieldValue.value) == "string")
    )
    found = set()
    for key, said, spec in await session.execute(statement):
        # Read as it was saved: a rule that came later must never stop a deletion.
        fields: Any = (spec or {}).get("fields", [])
        if any(each["key"] == key and each["type"] in _FREE for each in fields):
            shown = str(said)[: LONGEST_QUOTE - 1]
            ends = [0, *(at for span in phone_spans(shown) for at in span), len(shown)]
            parts = [shown[a:b].strip() for a, b in zip(ends[::2], ends[1::2], strict=True)]
            found.add(max(parts, key=len))
    return {words for words in found if len(words) >= _TELLING}


async def expired_calls(session: AsyncSession, before: datetime, limit: int) -> Sequence[UUID]:
    statement = select(Call.id).where(Call.erased_at.is_(None), _happened_at < before)
    return (await session.scalars(statement.order_by(Call.id).limit(limit))).all()


async def expired_contacts(
    session: AsyncSession, before: datetime, limit: int, only: UUID | None = None
) -> Sequence[UUID]:
    """Not the owners, who are the business itself and receive its confirmations."""
    statement = select(Contact.id).where(
        Contact.kind != ContactKind.OWNER,
        Contact.created_at < before,
        ~exists().where(Call.contact_id == Contact.id, _happened_at >= before),
        ~exists().where(RunPerson.contact_id == Contact.id, RunPerson.created_at >= before),
        ~exists().where(Notification.recipient_id == Contact.id, Notification.created_at >= before),
    )
    if only:
        statement = statement.where(Contact.id == only)
    return (await session.scalars(statement.order_by(Contact.id).limit(limit))).all()


async def forget_interactions(session: AsyncSession, before: datetime) -> None:
    """Until now the ID kept Sarvam's list of calls from bringing an erased one back."""
    await _run(
        session,
        update(Call)
        .where(Call.erased_at.is_not(None), Call.interaction_id.is_not(None), _happened_at < before)
        .values(interaction_id=None),
    )


def is_running(job: Job, now: datetime) -> bool:
    return (
        job.status is JobStatus.RUNNING and job.leased_until is not None and job.leased_until > now
    )


def is_sending(message: Notification) -> bool:
    return message.status is NotificationStatus.SENDING


def _approvals_of(calls: Collection[UUID] | Select[UUID]) -> Select[UUID]:
    return (
        select(Approval.id)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .where(Proposal.call_id.in_(calls))
    )


async def _run(session: AsyncSession, *statements: Update | Delete) -> None:
    for statement in statements:
        await session.execute(statement.execution_options(synchronize_session=False))
