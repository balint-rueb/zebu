# zebu
How to start:
1. build and start the llm container
2. docker exec -it llm /bin/bash/
Neccesary to start docker daemon in dev env.
2. make build
3. make start
-Will pull text-generation-interface from huggingface the first time it is called, can take a while
-once tgi is pulled, it can take a few minutes to start the model. To see progress, use make logs

