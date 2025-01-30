FROM python:3.12-bullseye

RUN apt-get update && apt-get install -y build-essential libpq-dev

WORKDIR /app

COPY . /app

RUN pip3 install --no-cache-dir -r src/requirements.txt

CMD ["python3", "-u", "src/bot.py"]