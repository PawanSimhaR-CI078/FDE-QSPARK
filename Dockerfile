FROM python:3.11-slim
# Use PYTHONUNBUFFERED so that logs appear immediately during build
ENV PYTHONUNBUFFERED=1

# Create a virtual environment for the project
WORKDIR /app

ENV ENV_FILE="C:/Users/PawanSimha/Conneqtion/Internship/FDE - Projects/QSPARK - Parking Management System/.env"

## Copy only the requirements first – Docker will cache this layer
COPY requirements.txt .

# Install Python dependencies inside the virtual environment.
# The slim image already provides the minimal libs needed for Flask, Pillow,
# qrcode, reportlab, etc. No extra system packages are required.
RUN python -m venv .venv && \
    .venv/bin/pip install --upgrade pip && \
    .venv/bin/pip install -r requirements.txt

# Copy the rest of the application source code
COPY . .

# Expose the port Flask listens on (default 8080 for shared‑VM deployment)
EXPOSE 8080

# Ensure the virtual environment's python is used
ENV PATH="/app/.venv/bin:$PATH"

# Use the project's own entry point (Flask development server).
CMD ["python", "run.py"]