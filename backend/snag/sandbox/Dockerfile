# Sandbox image: runs untrusted repository code. Started with --network none.
FROM python:3.12-slim
RUN pip install --no-cache-dir "pytest>=8.2" "hypothesis>=6.100" \
 && useradd -m runner
USER runner
