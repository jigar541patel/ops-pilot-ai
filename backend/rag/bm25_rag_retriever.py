import bm25s
from vector_store import get_collection


def tokenize_text(text: str | list[str]):
    tokens = bm25s.tokenize(text)
    # print(tokens)
    return tokens

def build_bm25_index():
    collection=get_collection()
    records = collection.get(include=["documents","metadatas"])
    documents=records["documents"]
    corpus_token=tokenize_text(text=documents)
    retriever= bm25s.BM25()
    retriever.index(corpus=corpus_token)
    return retriever, records
    # print(corpus_token)

# def query_by_bm25_search(query : str):
def query_by_bm25_search(query: str, top_k: int = 5):
    retriever, records=build_bm25_index()
    results, scores = retriever.retrieve(k=5,query_tokens=tokenize_text(query))
    formatted_results = []
    for rank, (document_index, score) in enumerate(zip(results[0],scores[0]),start=1):
        if score <= 0:
             continue
        chunk_id = records["ids"][document_index]
        document = records["documents"][document_index]
        metadata = records["metadatas"][document_index]
        formatted_results.append({
            'chunk_id':chunk_id,
            'content' : document,
            'metadata': metadata,
            'score' :float(score),
            'rank' : rank,
            'retrieval_type': 'bm25'
    })


        print(results)
        print(scores)
        print(formatted_results)
    return formatted_results        


if __name__=="__main__":
    # tokenize_text(text="Promotional samples have Price = 0.00.")   
    # build_bm25_index()     
    query_by_bm25_search(
    query="How should promotional samples be recorded?"
)
