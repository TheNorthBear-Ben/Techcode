FROM node:18-slim AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Backend dependencies
COPY backend/pyproject.toml backend/uv.lock* ./backend/
RUN cd backend && uv sync --no-dev

# Backend source
COPY backend/ ./backend/

# Frontend built assets
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Uploads directory
RUN mkdir -p backend/uploads

# Serve frontend via Flask static + run backend
EXPOSE 3000 5001

CMD ["uv", "run", "--project", "backend", "python", "backend/run.py"]
