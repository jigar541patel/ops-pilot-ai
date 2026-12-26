from backend.llm.schemas import ChatMessage

def test_valid_user_message():
    message = ChatMessage(
        role="user",
        content="Show me total revenue"
    )

    assert message.role == "user"
    assert message.content == "Show me total revenue"