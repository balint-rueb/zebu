import gradio as gr
from operator import itemgetter

#from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.memory import ConversationBufferMemory
from langchain.schema.runnable import RunnableLambda, RunnablePassthrough
from langchain_community.utilities import SQLDatabase #used to ineract with database
from langchain import hub
from langchain_huggingface import HuggingFaceEndpoint
import os
import getpass
print("Effective user is [%s]" % (getpass.getuser()))



db = SQLDatabase.from_uri("sqlite:///./Chinook.db")



def call_llm():

    llm = HuggingFaceEndpoint(
        #inference_server_url="http://tgi",
        endpoint_url = "http://tgi",
        max_new_tokens=500, #small number to keep responses short and more chat-like
        top_k=15,
        top_p=0.95,
        typical_p=0.95,
        temperature=0.1,
        repetition_penalty=2.0,
        streaming=True,
    )
    return llm   

# Initialize chat model
llm = call_llm()

query_prompt_template = hub.pull("langchain-ai/sql-query-system-prompt")

#simple_prompt = RunnableLambda(lambda _: "You are a helpful assistant.")

# Create conversation history store
#memory = ConversationBufferMemory(memory_key="history", return_messages=True)

chain = (
    #RunnablePassthrough.assign(
    #    history=RunnableLambda(memory.load_memory_variables) | itemgetter("history")
    #)
    query_prompt_template
    | llm
)

# chain = LLMChain(llm=llm, memory=memory, verbose=True, prompt=chat_prompt)


def stream_response(input, history):
    if input is not None:
        partial_message = ""
        # ChatInterface struggles with rendering stream
        # make the call to the bot
        for response in chain.stream(        {
            "dialect": db.dialect,
            "top_k": 2,
            "table_info": db.get_table_info(),
            "input" : "List all genres"
        }):
            partial_message += response
            yield partial_message 

gr.ChatInterface(stream_response, analytics_enabled=False).queue(default_concurrency_limit=None).launch(debug=True, server_name='0.0.0.0', server_port=7000, share=False)