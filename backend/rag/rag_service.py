# Direct script execution puts backend/rag on the import path.
if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.rag.retriever import (
    query_by_semantic_search,
    format_semantic_search
)
from backend.llm.client import generate_response

def build_context(retrieved_chunks : list[dict])-> str:
    curated_list=[]
    for document in retrieved_chunks :
        content = document["content"]
        page_number = document["metadata"]["page_number"]
        source = document["metadata"]["file_name"]  
        curated_list.append(
            f"Source: {source}\nPage: {page_number}\nContent: {content}")


    return "\n\n".join(curated_list)    



def generate_rag_answer(user_query : str)-> str:
    query_semantic_search=query_by_semantic_search(query=user_query)
    formatted_retireved_chunk=format_semantic_search(retrieved_doc=query_semantic_search)    
    context_for_llm=build_context(retrieved_chunks=formatted_retireved_chunk)
    chat_history = [
    {
        "role": "user",
        "content": f"""
    Context:
    {context_for_llm}

    Question:
    {user_query}

    Answer using only the provided context.
    If the information is unavailable, say so.
    Include the source filename and page number.

    you can answer naturally for greetings like hi, hello, how are you
    For greetings, respond briefly and explain how you can
    help with business-related questions.

"""
    }]
    return generate_response(chat_history=chat_history)






if __name__ == "__main__":
    answer = generate_rag_answer(
        user_query="How should promotional samples be recorded?"
    )
    print(answer)