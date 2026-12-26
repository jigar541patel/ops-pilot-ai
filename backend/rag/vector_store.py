import chromadb
if __package__:
    from backend.rag.embedding_service import generate_batch_embedding
    from backend.rag.document_processor import process_document
else:
    from embedding_service import generate_batch_embedding
    from document_processor import process_document

def get_collection(db_path ="data/chroma_db") : 
    ops_chroma_db= chromadb.PersistentClient(path=db_path)
    collection=ops_chroma_db.get_or_create_collection("opspilot_documents")
    return collection

def store_document_chunks(chunk_list : list[dict]):
    collection_name=get_collection() 

    document= [chunk["content"] for chunk in chunk_list]
    chunk_id_list = [chunk["chunk_id"] for chunk in chunk_list]
    meta_data_list:list[dict]=[]

    for item in chunk_list:
        meta_data_list.append({
            "file_name":item["source"],
            "page_number": item["page_number"]
            })
            
    embedding_list= generate_batch_embedding(document)

    collection_name.upsert(embeddings=embedding_list,ids=chunk_id_list,metadatas=meta_data_list,documents=document)
 
    return len(chunk_id_list)


if __name__ == "__main__":

    document_path="documents/inventory_and_operations_guidelines.pdf"
    document_chunk_list=process_document(document_path=document_path)
    count=store_document_chunks(chunk_list=document_chunk_list)

    collection_doc=get_collection()

    print(collection_doc.name)
    print(collection_doc.count())
    print(count)
