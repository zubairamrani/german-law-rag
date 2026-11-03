FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

# CPU torch first (the default wheel pulls ~2 GB of CUDA libraries we can't use).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code is bind-mounted in docker-compose.yml for live reload; this copy makes the image runnable alone.
COPY backend/ ./backend/
WORKDIR /app/backend

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate && python manage.py runserver 0.0.0.0:8000"]
