from pathlib import Path
if __package__:
    from backend.rag.document_loader import load_document
    from backend.rag.text_chunker import chunking_document
else:
    from document_loader import load_document
    from text_chunker import chunking_document


def process_document(document_path: str,
                     chunk_size: int = 100,
    over_lap: int = 15
                     ):

    
    pages = load_document(document_path)
    document_name= Path(document_path).name
    processed_chunks=[]

    for page in pages:
        chunks = chunking_document(document_text=page["text"],chunk_size=chunk_size,over_lap=over_lap)    


        for chunkindex, chunk in enumerate(chunks,start=1):
            processed_chunks.append({
                "source": document_name,
                "chunk_id":f"{document_name}_p{page["page_number"]}_c{chunkindex}",
                "content": chunk,
                "page_number": page["page_number"],
            }) 

    return processed_chunks

if __name__ == "__main__" :
    filepath = Path("documents/inventory_and_operations_guidelines.pdf")
    print(process_document(filepath))


