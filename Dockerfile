# Use official slim Python image
FROM python:3.15-slim

# Set working directory
WORKDIR /app

# Prevent Python from writing .pyc files and enable unbuffered stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install system dependencies commonly needed for Python packages (add/remove as needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    libssl-dev \
    libpq-dev \
    libjpeg-dev \
    zlib1g-dev \
    unixodbc-dev \
    curl \
  && rm -rf /var/lib/apt/lists/*

# Ensure pip/setuptools/wheel are up-to-date before installing requirements
RUN python -m pip install --upgrade pip

# Copy and install Python requirements first to leverage Docker cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files (manage.py at repo root, all code under app/)
COPY . .

# Version baked in at release time; local/dev builds fall back to unknown.
ARG APP_VERSION=dev
ENV MEAL_PROJECT_VERSION=${APP_VERSION}

# Create app user and required directories
RUN useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

ENV HOME=/home/appuser
ENV PATH="$HOME/.local/bin:$PATH"

# Collect static files at build time (will use settings configured in your project)
# If collectstatic fails during build and you want to continue, remove --noinput or
# run collectstatic at runtime instead.
RUN python manage.py collectstatic --noinput

# Expose default Django port
EXPOSE 8000

CMD ["gunicorn", "app.meal_project.wsgi:application", "-b", "0.0.0.0:8000", "--workers=4", "--access-logfile", "-", "--error-logfile", "-", "--log-level", "info"]
