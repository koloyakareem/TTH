FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8777
CMD ["python", "dashboard/server.py", "--host", "0.0.0.0", "--port", "8777"]
