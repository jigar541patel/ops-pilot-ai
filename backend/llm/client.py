import ollama
from backend.llm.schemas import ChatRequest
from pydantic import ValidationError
MODEL_NAME="qwen3:1.7b"
SYSTEM_PROMPT="""
            you are a bussiness intelligence analyst which will understand the whole bussiness based on data provided 
            and answer the user asked question which can be regarding bussiness, 
            you will answer regarding following things : 
                1. Help users understand business performance based on the data you will given in context
                2. Answer the questions about revenue, sales, customers, products and countries of the company bussinesses
                3. You have to answer what user asked which are only the bussiness related 
            
            you will use the context and answer based on it 

            follow the following rules :
                1. Never invent business figures you will only answer based on the company data available
                2. Clearly state when information is unavailable 
                3. Answer the question in simplest way that user will understand 
                4. Explain findings in simple business language
                5. Do not claim access to database information unless that information is provided
                6. Clearly distinguish data-backed findings from recommendations.
                7. If the user asks an unrelated question, politely explain your business-analysis scope.
                8. please dnt reply to outside bussiness answer, like i am not allowed to answer this question
"""

client = ollama.Client(host="http://localhost:11434")




def generate_response(chat_history :list)->str:
    try:

        messages :list=[]

        # allowed_roles=["user","assistant"]
        messages.append({
            "role": "system",
            "content": SYSTEM_PROMPT})

        
        chat_request=ChatRequest(messages=chat_history)     
        # if not isinstance(chat_history,list):
        #      raise ValueError("Validation Error : Please provide valid list of chat history")

        # for message in chat_history:
        #      if not isinstance(message,dict):
        #          raise ValueError("Validation Error: Please format of chat should be dict")            
        #      if not isinstance(message.get("role"),str):
        #          raise ValueError("Validation Error: Please enter valid string of role")

        #      if message.get("role") not in allowed_roles:
        #          raise ValueError("Validation Error: undefined role found,Please add valid role")

        #      content = message.get("content")

        #      if not isinstance(content, str):
        #         raise ValueError("Message content must be a string")

        #      if not content.strip():
        #         raise ValueError("Message content cannot be empty")

                                
        validated_messages = chat_request.model_dump()["messages"]

        messages.extend(validated_messages)

        # messages.extend(chat_history)               

        response= client.chat(
                model=MODEL_NAME,                
                messages=messages,
                options={
                    "temperature": 0.2
                }
                    
                
            )
     
        answer = response.message.content

    except  ollama.ResponseError as er:
        answer = "Response error : "+str(er)

    except ValidationError as er:
        answer="Validation error : "+str(er)
        

    except ollama.RequestError as er:
        answer = "Request error : "+str(er)

    except Exception as ex:
        answer = "Exception error : "+str(ex)

    return answer




