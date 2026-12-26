from backend.llm import generate_response

if __name__ == "__main__":
    questions = [
        "Explain revenue in simple terms.",
        "Write a poem about a cat.",
        "What was our total revenue in 2011?"
    ]

    for question in questions:
        print("\nQuestion:", question)
        print("Answer:", generate_response(question))