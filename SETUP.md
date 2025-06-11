# Quick Setup Guide

This guide will get your posting application running in Docker within minutes.

## Prerequisites

- Docker installed on your system
- Valid API credentials (REQUESTY_API_KEY and REQUESTY_BASE_URL)

## 1. Environment Setup

Create your `.env` file:

```bash
cp .env.example .env
```

Edit `.env` with your API credentials:

```env
REQUESTY_API_KEY=your_actual_api_key_here
REQUESTY_BASE_URL=https://router.requesty.ai/v1
```

## 2. Deploy (Choose One Method)

### Method A: Using Deploy Script (Recommended)

```bash
# Make script executable
chmod +x deploy.sh

# Start the application
./deploy.sh start
```

### Method B: Using Docker Compose

```bash
# Start the application
docker-compose up -d

# View logs
docker-compose logs -f
```

### Method C: Manual Docker Run

```bash
# Build image
docker build -t posting-app .

# Create cookies directory
mkdir -p ./cookies

# Run container
docker run -d \
  --name posting-app \
  --env-file .env \
  -v $(pwd)/cookies:/app/path/to:rw \
  --shm-size=2g \
  --security-opt seccomp:unconfined \
  --cap-add SYS_ADMIN \
  posting-app
```

## 3. Monitor

```bash
# Check status
./deploy.sh status

# View logs
./deploy.sh logs

# Or with Docker directly
docker logs -f posting-app
```

## 4. Stop

```bash
# Using deploy script
./deploy.sh stop

# Or with Docker Compose
docker-compose down

# Or manual
docker stop posting-app && docker rm posting-app
```

## Troubleshooting

### Container won't start:
- Check if Docker is running: `docker version`
- Verify .env file exists and has correct values
- Check available disk space: `df -h`

### Application errors:
- View logs: `docker logs posting-app`
- Run health check: `docker exec posting-app /app/healthcheck.sh`
- Verify API credentials are correct

### Permission errors:
- Ensure cookies directory exists: `mkdir -p ./cookies`
- Check file permissions: `ls -la cookies/`

## Quick Commands Reference

```bash
# Start application
./deploy.sh start

# View logs
./deploy.sh logs

# Check health
./deploy.sh status

# Restart
./deploy.sh restart

# Stop and cleanup
./deploy.sh cleanup
```

## What Happens Next

Once running, the application will:
1. Start a headless Chrome browser
2. Navigate to X.com (Twitter)
3. Attempt to post "hello world" message
4. Log the results

Check the logs to see the progress and results.

## Need Help?

- Check `DOCKER_README.md` for detailed documentation
- Run health check: `./healthcheck.sh`
- View container resources: `docker stats posting-app`
