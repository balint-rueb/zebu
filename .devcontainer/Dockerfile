FROM mcr.microsoft.com/devcontainers/python:3.12

# [Optional] Uncomment this section to install additional OS packages.
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends make docker-compose curl sqlite3\
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
#COPY requirements.txt /workspace/

RUN adduser --disabled-password --gecos '' dev && chown -R dev /workspace
USER dev

#RUN pip install --no-cache-dir --upgrade pip \
#&& if [ -f "requirements.txt" ]; then pip install -r requirements.txt; fi
