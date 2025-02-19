FROM mcr.microsoft.com/devcontainers/python:3.12

# [Optional] Uncomment this section to install additional OS packages.
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get -y install --no-install-recommends make docker-compose curl sqlite3\
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
#COPY requirements.txt /workspace/

# Replace 999 with the actual GID from your host
RUN groupadd -g 984 docker && usermod -aG docker vscode
#RUN adduser --disabled-password --gecos '' dev && chown -R dev /workspace
#USER dev
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
&& pip install -r requirements.txt
RUN curl -s https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sql
