# bot_logic.py

import google.generativeai as genai
from google.cloud import dialogflow_v2 as dialogflow
import random
from datetime import datetime, timedelta
import pandas as pd

# --- NEW: Load your CSV dataset ---
# This will load your data into a pandas DataFrame.
# Make sure 'sample.csv' is in the same folder as your script.
try:
    df = pd.read_csv('sample.csv')
    # Filter for inbound tweets to use as examples
    inbound_tweets = df[df['inbound'] == True]['text'].tolist()
except FileNotFoundError:
    # If the file isn't found, create a default list of issues
    inbound_tweets = ["My screen is cracked.", "The package never arrived.", "I was charged twice."]

# --- NEW: Load your chitchat dataset from dialogs.txt ---
# This creates a dictionary for quick lookups of common conversational phrases.
chitchat_dialogs = {}
try:
    with open('dialogs.txt', 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) == 2:
                # Store in lowercase for case-insensitive matching
                chitchat_dialogs[parts[0].lower()] = parts[1]
except FileNotFoundError:
    print("dialogs.txt not found, chitchat functionality will be limited.")
    # Add a few default examples so it doesn't crash
    chitchat_dialogs = {
        "how's it going?": "I'm doing well. how about you?",
        "how are you doing?": "i'm fine. how about yourself?"
    }


def detect_intent(dialogflow_client, project_id, session_id, text_to_analyze):
    """
    Sends user text to Dialogflow and returns the detected intent.
    """
    session_path = dialogflow_client.session_path(project_id, session_id)
    text_input = dialogflow.TextInput(text=text_to_analyze, language_code="en-US")
    query_input = dialogflow.QueryInput(text=text_input)
    try:
        response = dialogflow_client.detect_intent(request={"session": session_path, "query_input": query_input})
        return response.query_result.intent.display_name
    except Exception as e:
        print(f"Error in Dialogflow detection: {e}")
        return "fallback"

def create_airtable_ticket(airtable_client, issue_description):
    """
    Creates a new support ticket record in Airtable.
    """
    try:
        # Use a random tweet from your dataset as the issue description
        random_issue = random.choice(inbound_tweets)
        record = airtable_client.insert({'Issue': random_issue, 'Status': 'Open'})
        return record.get('id')
    except Exception as e:
        print(f"Error creating Airtable ticket: {e}")
        return None

def generate_gemini_response(gemini_model, airtable_client, intent, user_message):
    """
    Generates a response using the Gemini API based on the detected intent.
    """
    # --- Reworked Prompts for Better, Dynamic Conversations ---
    
    # Generate random data to make the order status response more realistic
    customer_name = random.choice(["Alex", "Maria", "David", "Priya", "Chen"])
    order_id = f"#{random.randint(100000, 999999)}"
    delivery_date = (datetime.now() + timedelta(days=random.randint(1, 5))).strftime("%A, %B %d")
    shipment_update = random.choice([
        "is out for delivery and should arrive today",
        "has shipped from our warehouse and is on its way",
        "is currently being processed at the local sorting facility",
        "is scheduled to arrive tomorrow"
    ])

    prompts = {
        "greeting": (
            "You are 'Sparky', a warm and friendly support assistant for an e-commerce store. "
            "The user has just greeted you after your initial welcome message. "
            "Acknowledge their greeting cheerfully and gently guide them back to your main functions. Keep it brief and positive. "
            "Example: 'Hello again! I'm ready to help. Just let me know if you'd like to check an order, learn about returns, or create a ticket.'"
        ),
        "faq.order-status": (
            f"You are 'Sparky', a helpful support assistant. The user is asking about their order status. "
            f"Provide a detailed and reassuring update using the following random information. Be conversational and friendly. "
            f"Customer Name: {customer_name}, Order ID: {order_id}, Estimated Delivery: {delivery_date}, Latest Update: The package {shipment_update}. "
            f"Example: 'Hi {customer_name}! I've found your order, {order_id}. It looks like your package {shipment_update} and is expected to be delivered on {delivery_date}.'"
        ),
        "faq.return-policy": (
            "You are 'Sparky', an informative support assistant. The user is asking about returns. "
            "Confirm you can answer the question. Clearly state the core policy (e.g., 'a 30-day return policy'). "
            "Then, guide them to the 'Returns' page on the website for complete instructions. "
            "Example: 'Great question! We offer a 30-day return policy. You can find all the details and start the process on our official Returns page.'"
        ),
    }
    
    if intent == "create.ticket":
        ticket_id = create_airtable_ticket(airtable_client, user_message)
        if ticket_id:
            return f"I've created a support ticket for you. Your ticket ID is **{ticket_id}**. Our team will get back to you shortly."
        else:
            return "I'm sorry, I had trouble creating a support ticket. Please try again later."
    
    # NEW: If Dialogflow doesn't recognize an intent, first check the chitchat dataset.
    if intent == "fallback":
        response = chitchat_dialogs.get(user_message.lower().strip())
        if response:
            return response
    
    fallback_prompt = (
        f"You are 'Sparky', a helpful support assistant. The user's request was: '{user_message}'. This is a task you cannot perform. "
        "Acknowledge their request empathetically. Apologize that you can't handle that specific task. "
        "Immediately and positively pivot to what you *can* do, restating your three core functions. "
        "Example: 'I understand you're asking about that, but it's outside of what I can do. My apologies! As a reminder, I can help you with checking an order status, explaining our return policy, or creating a support ticket.'"
    )
    
    prompt = prompts.get(intent, fallback_prompt)
    
    try:
        response = gemini_model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Error in Gemini generation: {e}")
        return "I'm sorry, I'm having trouble connecting to my brain right now. Please try again in a moment."

def get_bot_response(dialogflow_client, gemini_model, airtable_client, project_id, session_id, user_message):
    """
    Orchestrates the full workflow: detect intent -> generate response.
    """
    intent = detect_intent(dialogflow_client, project_id, session_id, user_message)
    response = generate_gemini_response(gemini_model, airtable_client, intent, user_message)
    return response
