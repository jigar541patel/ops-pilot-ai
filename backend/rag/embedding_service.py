import ollama
import numpy as nmp

dummy_text = "OpsPilot AI helps businesses analyze sales and inventory."
def generate_embedding(document_text : str) -> list[float]:
    embedding_text_model=ollama.embed(model="nomic-embed-text:latest",input=document_text)
    vector_list= embedding_text_model.get("embeddings")
    return vector_list[0]
def cosine_similarity(alpha:str,beta:str,gamma:str):
    anser_dot= nmp.dot(a=alpha,b=beta)
    anser_gamma_dot= nmp.dot(a=alpha,b=gamma)

    cossine_simillarity = anser_dot / (nmp.linalg.norm(alpha_vectored)*nmp.linalg.norm(beta_vectored))
    
    print(cossine_simillarity)
    # print(anser_gamma_dot)
    # print(nmp.linalg.norm(alpha_vectored))
    # print(nmp.linalg.norm(beta_vectored))
    # print(nmp.linalg.norm(gamma_vectored))
    
def generate_batch_embedding(document_list : list[str])-> list[list[float]]:


        embedded_model=ollama.embed(model="nomic-embed-text:latest",input=document_list)
        # print("embed batch items are : ",embedded_model.embeddings)
       
        return embedded_model.get("embeddings")

if __name__ == "__main__":

    # answer_vectored=generate_embedding(dummy_text)
    # print(len(answer_vectored))
    # print(type(answer_vectored))
    alpha = "How much revenue did our business generate?"
    beta = "What were our total sales?"
    gamma = "How do I cook pasta?"

    alpha_vectored=generate_embedding(alpha)
    beta_vectored=generate_embedding(beta)
    gamma_vectored=generate_embedding(gamma)
    cosine_similarity(alpha=alpha_vectored,beta=beta_vectored,gamma=gamma_vectored)
    anser_dot= nmp.dot(a=alpha_vectored,b=beta_vectored)
    anser_gamma_dot= nmp.dot(a=alpha_vectored,b=gamma_vectored)
    sentences = [
    "How much revenue did our business generate?",
    "What were our total sales?",
    "How do I cook pasta?"
]

    print(generate_batch_embedding(document_list=sentences))
    # print(anser_dot)
    # print(anser_gamma_dot)
    # print(nmp.linalg.norm(alpha_vectored))
    # print(nmp.linalg.norm(beta_vectored))
    # print(nmp.linalg.norm(gamma_vectored))

    # print(anser_gamma_dot)
