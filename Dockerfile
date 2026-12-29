FROM python:3.13-alpine
WORKDIR /srv
COPY app ./app
USER 10001
EXPOSE 8080
CMD ["python", "-m", "app.server"]
