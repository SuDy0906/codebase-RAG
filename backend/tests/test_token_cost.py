import pytest

from app.config import Settings
from app.utils.token_cost import (
    ChatTurnUsage,
    build_chat_turn_usage,
    count_tokens,
    estimate_chat_cost,
)


def test_count_tokens_nonempty():
    assert count_tokens("hello world") > 0


def test_estimate_chat_cost():
    settings = Settings(groq_price_per_1m_input=1.0, groq_price_per_1m_output=2.0)
    cost = estimate_chat_cost(1_000_000, 500_000, settings)
    assert cost == pytest.approx(2.0)


def test_build_chat_turn_usage():
    usage = build_chat_turn_usage(
        question="What is foo?",
        context="[1] foo.py\n def foo(): pass",
        prompt_text="system\nhuman",
        completion="foo does bar [1]",
    )
    assert isinstance(usage, ChatTurnUsage)
    assert usage.prompt_tokens > 0
    assert usage.completion_tokens > 0
    assert usage.total_tokens == usage.prompt_tokens + usage.completion_tokens
    assert usage.estimated_usd >= 0
