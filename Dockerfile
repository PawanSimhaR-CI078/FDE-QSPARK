FROM python:3.11-slim

# Use PYTHONUNBUFFERED so that logs appear immediately during build
ENV PYTHONUNBUFFERED=1

# Create a virtual environment for the project
WORKDIR /app

# Copy only the requirements first – Docker will cache this layer
COPY requirements.txt .

# Install Python dependencies inside the virtual environment.
# The slim image already provides the minimal libs needed for Flask, Pillow,
# qrcode, reportlab, etc. No extra system packages are required.
RUN python -m venv .venv && \
    .venv/bin/pip install --upgrade pip && \
    .venv/bin/pip install -r requirements.txt

# Copy the rest of the application source code
COPY . .

# Expose the port Flask listens on (default 5000)
EXPOSE 5000

# Start the production WSGI server (waitress).  To use the built‑in Flask
# development server instead, replace the CMD with:
#   CMD ["python", "run.py"]
CMD [".venv/bin/waitress-serve", "--listen", "0.0.0.0:5000", "app:create_app"]