# app.py

import streamlit as st
import os
import uuid
from google.cloud import dialogflow_v2 as dialogflow
import google.generativeai as genai
from airtable import Airtable

# Import the backend functions from bot_logic.py
from bot_logic import get_bot_response

# --- Configuration Section with Hardcoded Keys ---
try:
    # Google Cloud / Dialogflow Configuration
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "evident-ethos-469708-k9-89e6ea1fbe38.json"
    # UPDATED: Changed to your new Project ID
    DIALOGFLOW_PROJECT_ID = "supportagent-ka9b"

    # Gemini API Configuration
    GEMINI_API_KEY = "AIzaSyBqnWA_aGPrQgVJLrXLdl67nSEnijieufU"
    genai.configure(api_key=GEMINI_API_KEY)

    # Airtable Configuration
    AIRTABLE_API_KEY = "pat9QgOzAHW6aYkue.76d2411d55f2c863760f36d7b1fd1d58f9e3bc3331b1936bf8d54a8a0a66f635"
    AIRTABLE_BASE_ID = "appiwaqf2A71yoRgD"
    AIRTABLE_TABLE_NAME = "Support Tickets"

except (KeyError, FileNotFoundError) as e:
    st.error(f"🔴 Configuration Error: Please ensure the GCP credentials file is present. Details: {e}")
    st.stop()

# --- Initialize API Clients ---
@st.cache_resource
def initialize_clients():
    """Initializes and returns API clients for all services."""
    try:
        dialogflow_session_client = dialogflow.SessionsClient()
        gemini_model = genai.GenerativeModel('gemini-1.5-flash-latest')
        airtable_client = Airtable(AIRTABLE_BASE_ID, AIRTABLE_TABLE_NAME, api_key=AIRTABLE_API_KEY)
        return dialogflow_session_client, gemini_model, airtable_client
    except Exception as e:
        st.error(f"Error initializing backend clients. Details: {e}")
        return None

clients = initialize_clients()
if clients is None:
    st.stop()
else:
    dialogflow_client, gemini_model, airtable_client = clients


# --- Build the Streamlit Frontend ---
st.set_page_config(page_title="AI Support Chatbot", layout="centered")
st.title("E-Commerce AI Support Chatbot 💬")

# --- Session State Initialization ---
if "messages" not in st.session_state:
    # Start with an automated welcome message
    welcome_message = (
        "Hi there! How's your day going? I'm here to help. I can:\n\n"
        "1.  Check your **order status**\n"
        "2.  Explain our **return policy**\n"
        "3.  **Create a support ticket** for you\n\n"
        "How can I assist you today?"
    )
    st.session_state.messages = [{"role": "assistant", "content": welcome_message}]

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Handle new user input
if prompt := st.chat_input("How can I help you?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.spinner("Thinking..."):
        bot_response = get_bot_response(
            dialogflow_client=dialogflow_client,
            gemini_model=gemini_model,
            airtable_client=airtable_client,
            project_id=DIALOGFLOW_PROJECT_ID,
            session_id=st.session_state.session_id,
            user_message=prompt
        )
    
    st.session_state.messages.append({"role": "assistant", "content": bot_response})
    with st.chat_message("assistant"):
        st.markdown(bot_response)
