import gradio as gr
from operator import itemgetter
from langchain_community.utilities import SQLDatabase #used to ineract with database
import getpass
print("Effective user is [%s]" % (getpass.getuser()))
import requests
import json
import os

# Get the directory of the current file
current_dir = os.path.dirname(os.path.abspath(__file__))
# Compute the parent directory
parent_dir = os.path.abspath(os.path.join(current_dir, ".."))
# Construct the full path to Chinook.db in the parent directory
db_path = os.path.join(current_dir, "Chinook.db")
# Create the URI
db_uri = f"sqlite:///{db_path}"
print(os.getenv("MODEL_ID"))

db = SQLDatabase.from_uri(db_uri)

db_info = db.get_context()

def send_message(user_request, history):
    """Send a message to the server and stream back the response."""
    prompt = f"""You are a SQL generation assistant. Given the database schema below and a user request, output a valid SQL query that answers the request and NOTHING ELSE! Do not include any extra text, only valid SQL!

    Database schema:
    {db_info}

    User request: "{user_request}"
    """

    payload = {
        "model": "phi3.5", 
        "prompt": prompt,
        "options": {"num_ctx": 4096} 
    }

    response = requests.post("http://ollama:11434/api/generate", json=payload, stream=True)
    
    partial_message = ""
    # Iterate over each line in the streamed response (assuming NDJSON format)
    for line in response.iter_lines(decode_unicode=True):
        if line:  # ignore empty lines
            try:
                data = json.loads(line)
                # Extract only the text portion from the response field
                text = data.get("response", "")
                partial_message += text
                yield history + [(user_request, partial_message)]
            except json.JSONDecodeError as e:
                print("JSON decode error:", e)
                continue

with gr.Blocks() as app:
    chatbot = gr.Chatbot()
    msg = gr.Textbox(label="Type a message")
    table_info = db.get_table_info()
    print(table_info)
    msg.submit(send_message, inputs=[msg, chatbot], outputs=chatbot) 

app.launch(debug=True, server_name='0.0.0.0', server_port=7000)