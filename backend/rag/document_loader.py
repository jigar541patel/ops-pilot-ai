from pathlib import Path
import pymupdf




def load_document(document_path : str) :
        document_text_list=[]
        with pymupdf.open(document_path) as pdf_document:
                for page_number,document_item in enumerate(pdf_document,start=1):
                       document_text_list.append({"page_number": page_number,"text":document_item.get_text()
             })
             
        return document_text_list                     


if __name__ == "__main__":
        filepath = Path("documents/inventory_and_operations_guidelines.pdf")
        print(load_document(filepath))
