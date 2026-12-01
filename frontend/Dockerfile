# Build context: repo root (needs contracts/fixtures for mocks)
FROM node:22-alpine
WORKDIR /repo/frontend
COPY frontend/package*.json ./
RUN npm install
COPY contracts /repo/contracts
COPY frontend /repo/frontend
EXPOSE 5173
CMD ["npm", "run", "dev"]
