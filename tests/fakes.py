from app.models.push_subscription import PushSubscription
from app.services.push import PushOutcome


class FakePushSender:
    """Records sends instead of calling a push service. Default outcome is "sent"."""

    def __init__(self, outcomes: dict[str, PushOutcome] | None = None) -> None:
        self.outcomes = outcomes or {}
        self.sent: list[tuple[str, dict]] = []

    def send(self, sub: PushSubscription, payload: dict) -> PushOutcome:
        self.sent.append((sub.endpoint, payload))
        return self.outcomes.get(sub.endpoint, "sent")
