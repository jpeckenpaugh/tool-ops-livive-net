# Time MCP server, stdio upstream bridged to Streamable HTTP by mcp-proxy
# (R-10.1, R-10.14). Two virtualenvs are required: mcp-server-time 2026.11.27
# requires mcp>=2.3,<3 and mcp-proxy 0.15.2 requires mcp<2,>=1.30.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Pinned at build time; nothing is fetched at runtime (R-10.14).
RUN python -m venv /opt/time \
    && /opt/time/bin/pip install --no-cache-dir mcp-server-time==2026.11.27 \
    && python -m venv /opt/proxy \
    && /opt/proxy/bin/pip install --no-cache-dir mcp-proxy==0.15.2

COPY docker/time/healthcheck.py /usr/local/bin/mcp-healthcheck.py
RUN chmod 0755 /usr/local/bin/mcp-healthcheck.py \
    && useradd --create-home --uid 10002 time \
    && chown -R time:time /opt/time /opt/proxy
USER time

EXPOSE 3002
HEALTHCHECK --interval=5s --timeout=5s --start-period=15s --retries=20 \
  CMD ["/opt/proxy/bin/python", "/usr/local/bin/mcp-healthcheck.py", "http://127.0.0.1:3002/mcp"]
CMD ["/opt/proxy/bin/mcp-proxy", "--transport", "streamablehttp", "--port", "3002", "--host", "0.0.0.0", "--allowed-host", "time:3002", "--", "/opt/time/bin/mcp-server-time"]
