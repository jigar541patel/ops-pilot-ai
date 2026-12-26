if __package__:
    from backend.rag.vector_store import get_collection
    from backend.rag.embedding_service import generate_embedding
else:
    from vector_store import get_collection
    from embedding_service import generate_embedding


def query_by_semantic_search(query : str,top_k : int =5):
    embedded_query=generate_embedding(document_text=[query])
    collection=get_collection()
    document=collection.query(query_embeddings=embedded_query
                              ,n_results=top_k,include=['documents','metadatas','distances'])
    format_semantic_search(retrieved_doc=document)
    return document


def format_semantic_search(retrieved_doc : dict)-> list[dict]:

    documents = retrieved_doc["documents"][0]
    ids=retrieved_doc["ids"][0]
    metadatas_list=retrieved_doc["metadatas"][0]
    distance_list=retrieved_doc["distances"][0]
    formatted_document_list=[]
    
    for rank, (chunk_id, document, metadata,distance) in enumerate(zip(ids,documents,metadatas_list,distance_list), start=1):
        formatted_document_list.append({
            'chunk_id':chunk_id,
            'content' : document,
            'metadata': metadata,
            'score' :distance,
            'rank' : rank,
            'retrieval_type': 'semantic'
    })
        
    return formatted_document_list

if __name__ == "__main__":
    result = query_by_semantic_search(query="How should promotional samples be recorded?")
    # print(result)


    
