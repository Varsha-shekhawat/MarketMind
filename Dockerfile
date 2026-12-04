FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p results

CMD ["python", "-m", "src.experiments.benchmark", "--steps", "200", "--seeds", "11", "22", "33", "--output", "results"]