# Bonus: run with Docker
#   docker build -t ml-chatbot .
#   docker run -p 8000:8000 --env-file .env ml-chatbot
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# the index is built when the container starts (needs GEMINI_API_KEY)
CMD python -m scripts.build_index && uvicorn app.main:app --host 0.0.0.0 --port 8000
