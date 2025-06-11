# Docker Deployment Guide

This guide explains how to deploy the posting application using Docker containers.

## Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- At least 2GB of available RAM
- Valid API credentials (REQUESTY_API_KEY and REQUESTY_BASE_URL)

## Quick Start

### 1. Environment Setup

Ensure your `.env` file contains the required environment variables:

```env
REQUESTY_API_KEY=your_api_key_here
REQUESTY_BASE_URL=https://router.requesty.ai/v1
```

### 2. Deploy with Docker Compose (Recommended)

```bash
# Start the application
./deploy.sh start

# View logs
./deploy.sh logs

# Stop the application
./deploy.sh stop
```

### 3. Deploy Standalone Container

```bash
# Start standalone container
./deploy.sh start standalone

# View logs
docker logs -f posting-app
```

## Deployment Options

### Docker Compose Deployment

The recommended approach using `docker-compose.yml`:

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

**Benefits:**
- Easier management
- Automatic restart policies
- Network isolation
- Volume management

### Standalone Container Deployment

For simpler deployments or when Docker Compose isn't available:

```bash
docker build -t posting-app .
docker run -d \
  --name posting-app \
  --env-file .env \
  -v $(pwd)/cookies:/app/path/to:rw \
  --shm-size=2g \
  --security-opt seccomp:unconfined \
  --cap-add SYS_ADMIN \
  posting-app
```

## Container Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `REQUESTY_API_KEY` | API key for the language model | Yes |
| `REQUESTY_BASE_URL` | Base URL for the API service | Yes |
| `CHROME_BINARY_PATH` | Path to Chrome binary | No (auto-detected) |
| `DISPLAY` | X11 display for virtual screen | No (set to :99) |

### Volume Mounts

- `./cookies:/app/path/to:rw` - Persistent browser cookies and session data

### Security Options

The container requires elevated privileges for Chrome browser automation:
- `--shm-size=2g` - Increased shared memory for Chrome
- `--security-opt seccomp:unconfined` - Required for Chrome sandboxing
- `--cap-add SYS_ADMIN` - System administration capabilities

## Deployment Script Usage

The `deploy.sh` script provides convenient commands for container management:

```bash
# Build Docker image
./deploy.sh build

# Start application (docker-compose)
./deploy.sh start

# Start application (standalone)
./deploy.sh start standalone

# Stop application
./deploy.sh stop

# Restart application
./deploy.sh restart

# View logs
./deploy.sh logs

# Check status
./deploy.sh status

# Clean up (remove containers and images)
./deploy.sh cleanup
```

## Production Deployment

### VM Requirements

**Minimum Requirements:**
- 2 vCPUs
- 4GB RAM
- 20GB storage
- Ubuntu 20.04+ or similar Linux distribution

**Recommended:**
- 4 vCPUs
- 8GB RAM
- 50GB storage

### Installation on VM

1. **Install Docker:**
```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Add user to docker group
sudo usermod -aG docker $USER
newgrp docker

# Install Docker Compose
sudo apt install docker-compose-plugin
```

2. **Deploy Application:**
```bash
# Clone or copy your project files
cd /opt/posting

# Set up environment
cp .env.example .env
# Edit .env with your API credentials

# Make deploy script executable
chmod +x deploy.sh

# Start application
./deploy.sh start
```

3. **Set up as System Service (Optional):**
```bash
# Create systemd service
sudo tee /etc/systemd/system/posting-app.service > /dev/null <<EOF
[Unit]
Description=Posting App Container
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=true
WorkingDirectory=/opt/posting
ExecStart=/opt/posting/deploy.sh start
ExecStop=/opt/posting/deploy.sh stop
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
sudo systemctl enable posting-app.service
sudo systemctl start posting-app.service
```

## Monitoring and Maintenance

### Health Checks

Monitor container health:
```bash
# Check container status
docker ps -f name=posting-app

# View resource usage
docker stats posting-app

# Check logs for errors
docker logs --tail 50 posting-app
```

### Log Management

Container logs can grow large over time:
```bash
# View logs with timestamp
docker logs -t posting-app

# Follow logs in real-time
docker logs -f posting-app

# Limit log size in docker-compose.yml
services:
  posting-app:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

### Updates and Maintenance

```bash
# Update application
git pull  # if using git
./deploy.sh restart

# Clean up old containers and images
./deploy.sh cleanup
docker system prune -a

# Backup cookies and configuration
tar -czf backup-$(date +%Y%m%d).tar.gz cookies/ .env
```

## Troubleshooting

### Common Issues

1. **Container fails to start:**
   - Check if ports are available
   - Verify environment variables
   - Check Docker daemon status

2. **Chrome browser issues:**
   - Ensure `--shm-size=2g` is set
   - Verify security options are configured
   - Check if X11 virtual display is running

3. **Permission errors:**
   - Ensure proper file permissions
   - Check if user is in docker group
   - Verify volume mount permissions

4. **Network connectivity:**
   - Check firewall rules
   - Verify DNS resolution
   - Test API endpoint connectivity

### Debug Mode

Run container interactively for debugging:
```bash
docker run -it --rm \
  --env-file .env \
  -v $(pwd)/cookies:/app/path/to:rw \
  --shm-size=2g \
  --security-opt seccomp:unconfined \
  --cap-add SYS_ADMIN \
  posting-app /bin/bash
```

### Logs Analysis

Common log patterns to watch for:
- `Task completed successfully` - Normal operation
- `Error occurred:` - Application errors
- `Chrome` or `browser` errors - Browser automation issues
- `API` errors - Service connectivity issues

## Security Considerations

### Production Security

1. **Environment Variables:**
   - Never commit `.env` files to version control
   - Use Docker secrets or external secret management
   - Rotate API keys regularly

2. **Container Security:**
   - Run containers as non-root user (already configured)
   - Use specific image tags instead of `latest`
   - Regularly update base images

3. **Network Security:**
   - Use custom Docker networks
   - Implement proper firewall rules
   - Consider using reverse proxy (nginx, traefik)

### Example Production docker-compose.yml

```yaml
version: '3.8'

services:
  posting-app:
    build: .
    container_name: posting-app
    environment:
      - REQUESTY_API_KEY=${REQUESTY_API_KEY}
      - REQUESTY_BASE_URL=${REQUESTY_BASE_URL}
    volumes:
      - cookies-data:/app/path/to:rw
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    shm_size: 2gb
    security_opt:
      - seccomp:unconfined
    cap_add:
      - SYS_ADMIN
    networks:
      - posting-network

volumes:
  cookies-data:

networks:
  posting-network:
    driver: bridge
```

## Support

For issues and questions:
1. Check container logs first
2. Verify environment configuration
3. Test API connectivity outside container
4. Review Chrome browser requirements
5. Check Docker system resources