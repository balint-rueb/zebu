import gradio as gr
from operator import itemgetter
from langchain_community.utilities import SQLDatabase #used to ineract with database
import getpass
print("Effective user is [%s]" % (getpass.getuser()))
import requests
import json

db = SQLDatabase.from_uri("sqlite:///./Chinook.db")

def send_message(message, history):
    """Send a message to the server and stream back the response."""
    payload = {
        "model": "phi3:mini", #TODO: pass through env variable
        "prompt": message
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
                yield history + [(message, partial_message)]
            except json.JSONDecodeError as e:
                print("JSON decode error:", e)
                continue

with gr.Blocks() as app:
    chatbot = gr.Chatbot()
    msg = gr.Textbox(label="Type a message")
    
    msg.submit(send_message, inputs=[msg, chatbot], outputs=chatbot)

app.launch(debug=True, server_name='0.0.0.0', server_port=7000)