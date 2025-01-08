FROM mcr.microsoft.com/vscode/devcontainers/python:3

# [Optional] Uncomment this section to install additional OS packages.
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends make docker-compose \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

#COPY requirements.txt /tmp/requirements.txt deps needed for gui work
#RUN pip install -r /tmp/requirements.txt
