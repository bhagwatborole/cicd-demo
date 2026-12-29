FROM python:3.12-alpine
WORKDIR /srv
COPY app ./app
USER 10001
EXPOSE 8080
CMD ["python", "-m", "app.server"]
