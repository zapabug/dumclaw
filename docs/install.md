# Installation Guide

## Requirements

- Python 3.10+
- Ollama (for local inference)
- Unix-like system (Linux, macOS)
- 4GB RAM minimum (8GB recommended)

## Quick Install

```bash
curl -sSL https://raw.githubusercontent.com/dumclaw/dumclaw/main/install.sh | sh
```

## Manual Install

### 1. Clone Repository

```bash
git clone https://github.com/dumclaw/dumclaw.git
cd dumclaw
```

### 2. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -e .
```

### 4. Install Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### 5. Pull Models

```bash
# Recommended for old hardware (<7B)
ollama pull granite4:1b

# Embedding model (required for memory)
ollama pull nomic-embed-text

# Or for better hardware
ollama pull llama3.2:7b
```

### 6. Initialize

```bash
dumclaw init
```

## Docker Install

### 1. Build and Start

```bash
docker-compose up -d
docker-compose exec dumclaw dumclaw init
```

### 2. Pull Models (in container)

```bash
docker-compose exec ollama ollama pull granite4:1b
docker-compose exec ollama ollama pull nomic-embed-text
```

### 3. Access Web UI

Open http://localhost:8000

## Raspberry Pi Setup

```bash
# Install Ollama (ARM64)
curl -fsSL https://ollama.com/install.sh | sh

# Pull lightweight model
ollama pull granite4:1b

# Install Dumclaw
pip install -e .

# Initialize
dumclaw init --tier dumclaw
```

## Troubleshooting

### Ollama Not Running

```bash
# Start Ollama
ollama serve

# Or in background
systemctl --user enable ollama
systemctl --user start ollama
```

### Model Won't Load

```bash
# Check available memory
free -h

# Reduce context size
ollama run granite4:1b --keep 512
```

### Permission Errors

```bash
chmod +x ~/.local/bin/dumclaw
mkdir -p ~/.dumclaw
chmod 755 ~/.dumclaw
```
