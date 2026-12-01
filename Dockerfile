FROM python:3.11-slim

# Avoid prompting tzdata
ENV DEBIAN_FRONTEND=noninteractive

# Install minimal runtime dependencies (curl, gcc for dlib, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set work directory
WORKDIR /app

# Create a non-root user for security
RUN useradd -m qspark
USER qspark

# Copy only requirements first to leverage Docker cache
COPY --chown=qspark:qspark requirements.txt .

# Install dependencies inside the virtual environment
RUN python -m venv .venv && \
    .venv/bin/pip install --upgrade pip && \
    .venv/bin/pip install -r requirements.txt

# Copy the rest of the application code
COPY --chown=qspark:qspark . .

# Expose the port the app runs on (Flask default 5000)
EXPOSE 5000

# Use waitress as production WSGI server
# (uncomment the following line if you prefer Flask's built‑in server)
# CMD ["python", "run.py"]
CMD [".venv/bin/waitress-serve", "--listen", "0.0.0.0:5000", "app:create_app"]