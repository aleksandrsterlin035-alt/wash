FROM python:3.12-bullseye

RUN apt-get update && apt-get install -y build-essential libpq-dev

WORKDIR /app

COPY entrypoint.sh /entrypoint.sh
COPY requirements.txt /tmp/
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt
COPY . /app
RUN chmod +x /entrypoint.sh

#CMD ["python3", "-u", "src/bot.py"]
ENTRYPOINT ["/bin/bash", "/entrypoint.sh"]
