import gradio as gr
from operator import itemgetter

#from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.memory import ConversationBufferMemory
from langchain.schema.runnable import RunnableLambda, RunnablePassthrough
from langchain_community.utilities import SQLDatabase #used to ineract with database
from langchain import hub
from langchain_community.llms.huggingface_endpoint import HuggingFaceEndpoint




db = SQLDatabase.from_uri("sqlite:///../Chinook.db")



def call_llm():

    llm = HuggingFaceEndpoint(
        inference_server_url="http://tgi",
        max_new_tokens=50, #small number to keep responses short and more chat-like
        top_k=15,
        top_p=0.95,
        typical_p=0.95,
        temperature=0.1,
        repetition_penalty=1.03,
        streaming=True
    )
    return llm   

# Initialize chat model
llm = call_llm()

# Define a prompt template
#template = """[INST] You are a helpful AI assistant. You will answer user requests to the best of your abilities. Only answer the specific request and stop generating.[/INST]
#"""

query_prompt_template = hub.pull("langchain-ai/sql-query-system-prompt") #pulls a default SQL prompt
chat_prompt = query_prompt_template.invoke(
        {
            "dialect": db.dialect,
            "top_k": 2,
            "table_info": db.get_table_info(),
            "input" : input
        }
    )

# Create conversation history store
memory = ConversationBufferMemory(memory_key="history", return_messages=True)

chain = (
    RunnablePassthrough.assign(
        history=RunnableLambda(memory.load_memory_variables) | itemgetter("history")
    )
    | chat_prompt
    | llm
)

# chain = LLMChain(llm=llm, memory=memory, verbose=True, prompt=chat_prompt)


def stream_response(input, history):
    if input is not None:
        partial_message = ""
        # ChatInterface struggles with rendering stream
        # make the call to the bot
        for response in chain.stream({"input": input}):
            partial_message += response
            yield partial_message 

gr.ChatInterface(stream_response, analytics_enabled=False).queue(default_concurrency_limit=None).launch(debug=True, server_name='0.0.0.0', server_port=7000, share=False)