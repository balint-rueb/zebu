#Makefile commands used in case we just want to build and run the contaienr instead of an entire dev container in the cloud.
#docker is not available within the dev container but must be available on the local machine for the below make commands to work

#-v to have a docker managed volume for model storage
run:
	docker run -d -p 8080:8080 --name text-to-sql-app -v hf-cache:/root/.cache/huggingface text-to-sql

#needs to be run from project root for correct context.
build:
	docker build -f .devcontainer/Dockerfile -t text-to-sql .


#Set of commands to start streamlit app and ollama server
start_streamlit_server:
	streamlit run app.py --server.port 8080



