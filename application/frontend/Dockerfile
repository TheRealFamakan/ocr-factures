FROM node:20-alpine

WORKDIR /app
COPY application/frontend/package.json ./package.json
RUN npm install
COPY application/frontend/ ./
EXPOSE 3000
CMD ["npm", "run", "dev", "--", "--hostname", "0.0.0.0"]
