FROM ghcr.io/home-assistant/base:3.24

# Node.js aus Alpine (3.24 → Node 24). npm wird nur zum Bauen gebraucht.
RUN apk add --no-cache nodejs npm

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev \
    && npm cache clean --force \
    && apk del npm

COPY src ./src
COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD [ "/run.sh" ]
