from app.core.schemas import Schema


class SeenErasure(Schema):
    seen: str
    """From the preview, so that nothing is deleted which the owner was not shown."""


class ErasurePreview(SeenErasure):
    """What goes with a contact, and what stays. Counts only."""

    calls: int
    recordings: int
    transcript_lines: int
    values: int
    messages: int
    chat_messages: int
    """Of anyone in the business to the assistant, naming this person."""
    open_requests: int
    """Not decided yet. They are deleted, because nobody could approve them any more."""
    decisions_kept: int
    orders_kept: int
    """Kept without the person: products, quantities, who decided and when."""
    stays_blocked: bool
    """The number is on the do-not-call list, which outlives the contact."""
    copies_at_sarvam: int
    """Calls that Sarvam also holds. It offers no way to delete one, only a retention period."""
