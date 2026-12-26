
def chunking_document(
    document_text: str,
    chunk_size: int = 300,
    over_lap: int = 50
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero")

    if over_lap < 0 or over_lap >= chunk_size:
        raise ValueError("Invalid overlap size")

    start = 0
    words = document_text.split()
    chunked_data = []

    while start < len(words):

        end = start + chunk_size

        chunked_data.append(" ".join(words[start:end]))

        if end >= len(words):
            break

        start = end - over_lap

    return chunked_data
