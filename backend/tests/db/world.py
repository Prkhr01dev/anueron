"""Synthetic rows for the schema tests: one valid example of each table to break rules against."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.actions.models import Approval, Decision, Proposal, ProposalEdit, ProposalStatus
from app.audit.models import AuditEvent
from app.calls.models import (
    Call,
    CallSource,
    CallState,
    Direction,
    PhoneLine,
    Run,
    Speaker,
    Utterance,
)
from app.commerce.models import Order, OrderLine, Product, StockMovement, StockReason
from app.contacts.models import Consent, ConsentPurpose, Contact, ContactKind, Suppression
from app.core.db import Base
from app.core.ids import new_id
from app.core.roles import Role
from app.evidence.models import FieldValue, ValueEvidence, ValueStatus
from app.identity.models import Invitation, User
from app.jobs.models import Job
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.models import Playbook, PlaybookVersion
from app.sarvam.models import UsageEvent
from app.webhooks.models import WebhookEvent

NOW = datetime(2026, 12, 25, 6, 30, tzinfo=UTC)
OPENING_STOCK = 10
TICKET_HASH = bytes(32)
LINE_HASH = b"l" * 32


def user(**changes: object) -> User:
    return User(
        **{"email": f"{new_id()}@example.test", "password_hash": "x", "role": Role.OWNER} | changes
    )


def invitation(**changes: object) -> Invitation:
    defaults: dict[str, object] = {
        "email": "invited@example.test",
        "role": Role.MANAGER,
        "token_hash": new_id().bytes * 2,
        "expires_at": NOW,
    }
    return Invitation(**defaults | changes)


def contact(**changes: object) -> Contact:
    defaults: dict[str, object] = {
        "kind": ContactKind.SHOP,
        "phone_encrypted": bytes(40),
        "phone_hash": new_id().bytes * 2,
        "phone_last4": "0000",
    }
    return Contact(**defaults | changes)


def suppression(**changes: object) -> Suppression:
    return Suppression(**{"phone_hash": new_id().bytes * 2, "method": "call"} | changes)


def product(**changes: object) -> Product:
    return Product(**{"name": f"Product {new_id()}", "unit": "packet"} | changes)


@dataclass(frozen=True)
class World:
    owner: UUID
    contact: UUID
    playbook: UUID
    published: UUID
    draft: UUID
    run: UUID
    call: UUID
    utterance: UUID
    other_utterance: UUID
    value: UUID
    ready: UUID
    approved: UUID
    unused_approval: UUID
    declined: UUID
    product: UUID
    order: UUID

    def version(self, **changes: object) -> PlaybookVersion:
        defaults = {"playbook_id": self.playbook, "version": 3, "spec": {}}
        return PlaybookVersion(**defaults | changes)

    def consent(self, **changes: object) -> Consent:
        defaults: dict[str, object] = {
            "contact_id": self.contact,
            "purpose": ConsentPurpose.WHATSAPP,
            "method": "form",
            "granted_at": NOW,
        }
        return Consent(**defaults | changes)

    def new_call(self, **changes: object) -> Call:
        return new_call(self.published, **changes)

    def browser_call(self, **changes: object) -> Call:
        """Live by default; the world already holds one, so its owner cannot start another."""
        defaults: dict[str, object] = {
            "source": CallSource.BROWSER,
            "state": CallState.QUEUED,
            "tester_id": self.owner,
        }
        return self.new_call(**defaults | changes)

    def job(self, **changes: object) -> Job:
        return Job(**{"kind": "transcribe", "subject_id": self.call} | changes)

    def phone_line(self, **changes: object) -> PhoneLine:
        defaults: dict[str, object] = {
            "phone_hash": new_id().bytes * 2,
            "phone_last4": "0000",
            "playbook_id": self.playbook,
        }
        return PhoneLine(**defaults | changes)

    def webhook_event(self, **changes: object) -> WebhookEvent:
        return WebhookEvent(**{"event_key": "20261225/one", "call_id": self.call} | changes)

    def new_utterance(self, **changes: object) -> Utterance:
        return new_utterance(self.call, **{"seq": 1} | changes)

    def new_value(self, **changes: object) -> FieldValue:
        return new_value(self.call, **{"field_key": "other"} | changes)

    def evidence(self, **changes: object) -> ValueEvidence:
        defaults = {
            "field_value_id": self.value,
            "utterance_id": self.utterance,
            "call_id": self.call,
        }
        return ValueEvidence(**defaults | changes)

    def usage(self, **changes: object) -> UsageEvent:
        defaults = {"model": "test", "prompt_version": "v1", "cost_paise": 1}
        return UsageEvent(**defaults | changes)

    def proposal(self, **changes: object) -> Proposal:
        return new_proposal(self.call, ProposalStatus.READY, **{"action": "other"} | changes)

    def edit(self, **changes: object) -> ProposalEdit:
        defaults: dict[str, object] = {
            "proposal_id": self.ready,
            "from_version": 1,
            "before": {},
            "after": {"quantity": 2},
            "edited_by": self.owner,
        }
        return ProposalEdit(**defaults | changes)

    def approval(
        self,
        proposal_id: UUID | None = None,
        decision: Decision = Decision.APPROVED,
        **changes: object,
    ) -> Approval:
        return new_approval(proposal_id or self.ready, decision, self.owner, **changes)

    def new_order(self, **changes: object) -> Order:
        return Order(**{"approval_id": self.unused_approval} | changes)

    def line(self, **changes: object) -> OrderLine:
        defaults: dict[str, object] = {
            "order_id": self.order,
            "product_id": self.product,
            "quantity": 1,
            "unit": "packet",
        }
        return OrderLine(**defaults | changes)

    def movement(self, **changes: object) -> StockMovement:
        defaults: dict[str, object] = {
            "product_id": self.product,
            "change": -1,
            "reason": StockReason.ORDER,
            "approval_id": self.unused_approval,
        }
        return StockMovement(**defaults | changes)

    def notification(self, **changes: object) -> Notification:
        defaults: dict[str, object] = {
            "approval_id": self.approved,
            "recipient_id": self.contact,
            "template": "order_confirmed",
            "language": "en-IN",
            "parameters": ["Test", "Product × 1 packet"],
            "body": "Order confirmed",
            "status": NotificationStatus.QUEUED,
        }
        return Notification(**defaults | changes)

    def message(self, **changes: object) -> Notification:
        """A second one, which breaks no rule by itself."""
        return self.notification(**{"template": "another"} | changes)


def new_call(version_id: UUID, **changes: object) -> Call:
    defaults: dict[str, object] = {
        "playbook_version_id": version_id,
        "playbook_spec": {},
        "direction": Direction.INBOUND,
        "source": CallSource.PHONE,
        "state": CallState.COMPLETED,
        "started_at": NOW,
    }
    return Call(**defaults | changes)


def new_utterance(call_id: UUID, **changes: object) -> Utterance:
    defaults: dict[str, object] = {
        "call_id": call_id,
        "seq": 0,
        "speaker": Speaker.CONTACT,
        "text": "दस पैकेट",
        "start_ms": 0,
        "end_ms": 900,
    }
    return Utterance(**defaults | changes)


def new_value(call_id: UUID, **changes: object) -> FieldValue:
    defaults: dict[str, object] = {
        "call_id": call_id,
        "field_key": "items",
        "status": ValueStatus.NEEDS_REVIEW,
        "value": 10,
        "model": "test",
        "prompt_version": "v1",
        "prism_score": 0.9,
    }
    return FieldValue(**defaults | changes)


def new_proposal(call_id: UUID, status: ProposalStatus, **changes: object) -> Proposal:
    defaults: dict[str, object] = {
        "call_id": call_id,
        "action": "create_order",
        "original_payload": {},
        "payload": {},
        "status": status,
    }
    return Proposal(**defaults | changes)


def new_approval(
    proposal_id: UUID, decision: Decision, user_id: UUID, **changes: object
) -> Approval:
    approved = decision is Decision.APPROVED
    defaults: dict[str, object] = {
        "proposal_id": proposal_id,
        "proposal_version": 1,
        "decision": decision,
        "decided_by": user_id,
        "original_payload": {},
        "final_payload": {} if approved else None,
        "reason": None if approved else "Wrong product",
    }
    return Approval(**defaults | changes)


def save[Row: Base](db: Session, row: Row) -> Row:
    db.add(row)
    db.flush()
    return row


def decide(db: Session, call_id: UUID, user_id: UUID, decision: Decision) -> UUID:
    # A call has one proposal per action, so each of these needs its own.
    action = f"action_{new_id().hex}"
    proposal = save(db, new_proposal(call_id, ProposalStatus(decision), action=action))
    return save(db, new_approval(proposal.id, decision, user_id)).id


def build_world(db: Session) -> World:
    owner = save(db, user()).id
    shop = save(db, contact()).id
    playbook = save(db, Playbook(key="test", name="Test")).id
    published = PlaybookVersion(
        playbook_id=playbook, version=1, spec={}, published_at=NOW, published_by=owner
    )
    version = save(db, published).id
    draft = save(db, PlaybookVersion(playbook_id=playbook, version=2, spec={})).id
    call, other_call = (save(db, new_call(version)).id for _ in range(2))
    item = save(db, product()).id
    opening = StockMovement(
        product_id=item, change=OPENING_STOCK, reason=StockReason.OPENING_STOCK, imported_by=owner
    )
    save(db, opening)
    approved = decide(db, call, owner, Decision.APPROVED)
    world = World(
        owner=owner,
        contact=shop,
        playbook=playbook,
        published=version,
        draft=draft,
        run=save(db, Run(playbook_version_id=version, launched_by=owner)).id,
        call=call,
        utterance=save(db, new_utterance(call)).id,
        other_utterance=save(db, new_utterance(other_call)).id,
        value=save(db, new_value(call)).id,
        ready=save(db, new_proposal(call, ProposalStatus.READY)).id,
        approved=approved,
        unused_approval=decide(db, call, owner, Decision.APPROVED),
        declined=decide(db, call, owner, Decision.DECLINED),
        product=item,
        order=save(db, Order(approval_id=approved)).id,
    )
    save(db, world.line())
    save(db, world.consent())
    save(db, world.notification())
    save(db, world.edit())
    save(db, invitation())
    save(db, world.browser_call(nonce_hash=TICKET_HASH))
    save(db, world.job())
    save(db, world.phone_line(phone_hash=LINE_HASH))
    save(db, world.webhook_event())
    event = AuditEvent(action="order.approved", entity_type="order", entity_id=world.order)
    event.detail = {}
    save(db, event)
    return world
