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


class FakeLLMClient:
    """Replays canned replies; records (system, user) of every call in `.calls` and the
    requested max_tokens in `.max_tokens`."""

    def __init__(self, json_replies: list[dict] = (), text_replies: list[str] = ()) -> None:
        self.json_replies = list(json_replies)
        self.text_replies = list(text_replies)
        self.calls: list[tuple[str, str]] = []
        self.max_tokens: list[int] = []

    def generate_json(self, *, system: str, user: str, schema: dict, max_tokens: int) -> dict:
        self.calls.append((system, user))
        self.max_tokens.append(max_tokens)
        return self.json_replies.pop(0)

    def generate_text(self, *, system: str, user: str, max_tokens: int) -> str:
        self.calls.append((system, user))
        self.max_tokens.append(max_tokens)
        return self.text_replies.pop(0)
