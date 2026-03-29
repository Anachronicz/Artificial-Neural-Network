FROM python:3.10-slim

# System dependencies for PostgreSQL, GeoPandas, and HDF5
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    gcc \
    libgdal-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (Docker cache layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY . .

# Expose port
EXPOSE 5000

# Environment
ENV FLASK_APP=run.py
ENV FLASK_ENV=production
ENV DEBUG=False

# Run with Gunicorn
CMD ["gunicorn", "--config", "gunicorn-cfg.py", "run:app"]
