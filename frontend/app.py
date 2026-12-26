import streamlit as st

import sys
from pathlib import Path

# Streamlit can launch this file with only frontend/ on its import path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.rag.rag_service import generate_rag_answer



st.title("OPS Pilot")

st.caption("Local document search · Experimental")
if "messages" not in st.session_state:
   st.session_state.messages = []

if not st.session_state.messages:
    st.chat_message("assistant").write("How can i help you?")

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])
   

# Receive user input
user_input_query = st.chat_input("Ask me anything about your business...")

query = user_input_query if user_input_query else ""
    
if query:
    # Save and display user message
    st.session_state.messages.append({
        "role": "user",
        "content": query
        })

    with st.chat_message("user"):
        st.write(query)


    with st.chat_message("assistant"):
        with st.spinner("Please wait OPS pilot is thinking...."):

            response= generate_rag_answer(user_query=query)
    

        st.write(response)

    st.session_state.messages.append({
                "role":"assistant",
                "content":response})




