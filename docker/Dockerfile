# Image for the ledgerlite test repo. Build context = testrepo/ :
#   docker build -f docker/Dockerfile -t leanrules-testrepo:latest testrepo
# CLAUDE.md is excluded (see Dockerfile.dockerignore): the agent only gets the context file
# through its system prompt, so the NONE condition really has no instructions.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest==9.2.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /repo
COPY . /repo

# A git commit of the original state lets the harness diff the agent's changes and
# restore the original visible tests and tools before grading.
RUN git init -q \
    && git config user.email "agent@leanrules.invalid" \
    && git config user.name "agent" \
    && git add -A \
    && git commit -qm "original"

CMD ["sleep", "infinity"]
