#!/usr/bin/env bash
#
# Dumclaw v2 Installer
# Local-first AI agent platform
#
# Single-line install (public repo):
#   curl -sSL https://raw.githubusercontent.com/dumclaw/dumclaw/main/install.sh | sh
#
# Or with pip install directly:
#   pip install git+https://github.com/dumclaw/dumclaw
#
set -e

VERSION="2.0.0"
INSTALL_DIR="${HOME}/.dumclaw"
BIN_DIR="${HOME}/.local/bin"
PYTHON_MIN="3.11"

GITHUB_REPO="dumclaw/dumclaw"
GITHUB_BRANCH="main"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

usage() {
    cat << EOF
Dumclaw v2 Installer

Usage: install.sh [OPTIONS]

Options:
    --dir DIR          Installation directory (default: ~/.dumclaw)
    --python PYTHON    Python executable (default: python3)
    --no-ollama        Skip Ollama installation
    --no-config        Skip config file creation
    --uninstall        Uninstall Dumclaw
    --help             Show this help message

Single-line install (public repo):
    curl -sSL https://raw.githubusercontent.com/dumclaw/dumclaw/main/install.sh | sh

Or use pip directly:
    pip install git+https://github.com/dumclaw/dumclaw

Examples:
    # Default installation
    curl -sSL https://.../install.sh | sh

    # Skip Ollama (if already installed)
    curl -sSL https://.../install.sh | sh -s -- --no-ollama

    # Uninstall
    curl -sSL https://.../install.sh | sh -s -- --uninstall

EOF
    exit 0
}

uninstall() {
    log_info "Uninstalling Dumclaw..."

    if [ -d "$INSTALL_DIR" ]; then
        rm -rf "$INSTALL_DIR"
        log_success "Removed $INSTALL_DIR"
    fi

    if [ -f "${HOME}/.local/bin/dumclaw" ]; then
        rm -f "${HOME}/.local/bin/dumclaw"
        log_success "Removed binary"
    fi

    log_success "Dumclaw uninstalled"
    exit 0
}

check_requirements() {
    log_info "Checking requirements..."

    # Check Python
    PYTHON_CMD="${PYTHON:-python3}"
    if ! command -v $PYTHON_CMD &> /dev/null; then
        log_error "Python 3 not found. Please install Python $PYTHON_MIN+"
        exit 1
    fi

    PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | sed 's/Python //' | cut -d. -f1,2)
    if [ "$(printf '%s\n' "$PYTHON_MIN" "$PYTHON_VERSION" | sort -V | head -n1)" != "$PYTHON_MIN" ]; then
        log_error "Python $PYTHON_MIN+ required, found $PYTHON_VERSION"
        exit 1
    fi
    log_success "Python $PYTHON_VERSION"

    # Check pip
    if ! $PYTHON_CMD -m pip --version &> /dev/null; then
        log_warn "pip not found, installing..."
        $PYTHON_CMD -m ensurepip --upgrade 2>/dev/null || {
            log_error "Failed to install pip"
            exit 1
        }
    fi

    # Check Ollama (optional)
    if command -v ollama &> /dev/null; then
        OLLAMA_VERSION=$(ollama --version 2>&1 | sed 's/ollama version //')
        log_success "Ollama $OLLAMA_VERSION"
    else
        log_warn "Ollama not found (optional)"
        OLLAMA_FOUND=false
    fi

    # Check git
    if command -v git &> /dev/null; then
        log_success "Git found"
    else
        log_warn "Git not found (optional)"
    fi
}

create_dirs() {
    log_info "Creating directories..."

    mkdir -p "$INSTALL_DIR"
    mkdir -p "$INSTALL_DIR/data"
    mkdir -p "$INSTALL_DIR/skills"
    mkdir -p "$INSTALL_DIR/logs"
    mkdir -p "$BIN_DIR"

    log_success "Directories created at $INSTALL_DIR"
}

install_dependencies() {
    log_info "Installing Python dependencies..."

    $PYTHON_CMD -m pip install --upgrade pip --quiet

    # Core dependencies
    pip install --quiet \
        requests \
        websockets \
        pycryptodome \
        toml \
        aiohttp

    log_success "Dependencies installed"
}

install_ollama() {
    if [ "$OLLAMA_FOUND" = false ] && [ "$SKIP_OLLAMA" != true ]; then
        log_info "Installing Ollama..."

        curl -fsSL https://ollama.com/install.sh | sh

        if command -v ollama &> /dev/null; then
            log_success "Ollama installed"

            # Pull recommended model
            log_info "Pulling recommended model (granite4:1b)..."
            ollama pull granite4:1b || log_warn "Failed to pull model"

            # Pull embedding model
            log_info "Pulling embedding model (nomic-embed-text)..."
            ollama pull nomic-embed-text || log_warn "Failed to pull embedding model"
        fi
    fi
}

install_dumclaw() {
    log_info "Installing Dumclaw..."

    # Get script directory (works for both local and piped install)
    if [ -f "${BASH_SOURCE[0]}" ] && [ "$(dirname "${BASH_SOURCE[0]}")" != "." ]; then
        SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    else
        SCRIPT_DIR="$INSTALL_DIR"
    fi

    # Copy source files if available locally
    if [ -d "$SCRIPT_DIR/src" ]; then
        cp -r "$SCRIPT_DIR/src" "$INSTALL_DIR/"
        log_success "Source files copied"
    else
        # Download from GitHub
        log_info "Downloading from GitHub..."
        TEMP_DIR=$(mktemp -d)
        
        git clone --depth 1 -b "$GITHUB_BRANCH" "https://github.com/${GITHUB_REPO}.git" "$TEMP_DIR" 2>/dev/null || {
            log_error "Failed to download Dumclaw"
            rm -rf "$TEMP_DIR"
            exit 1
        }
        mkdir -p "$INSTALL_DIR/src"
        cp -r "$TEMP_DIR/src/dumclaw" "$INSTALL_DIR/src/"
        rm -rf "$TEMP_DIR"
        log_success "Downloaded and installed"
    fi

    # Create __init__.py for package
    touch "$INSTALL_DIR/src/dumclaw/__init__.py"
    touch "$INSTALL_DIR/src/dumclaw.egg-info"

    # Verify installation
    PYTHONPATH="$INSTALL_DIR/src" $PYTHON_CMD -c "import dumclaw" 2>/dev/null && {
        log_success "Package installed"
    } || {
        log_error "Package installation failed"
        exit 1
    }
}

create_config() {
    if [ "$SKIP_CONFIG" = true ]; then
        log_info "Skipping config (--no-config)"
        return
    fi

    log_info "Creating configuration..."

    cat > "$INSTALL_DIR/dumclaw.toml" << 'EOF'
# Dumclaw v2 Configuration
# Local-first AI agent platform

[agent]
name = "Gerald"
persona = "grumpy"

[llm]
model = "auto"
tier = "auto"

[network]
mode = "nostr"
relay = "wss://relay.dumclaw.com"

[embedding]
scheduler = "idle_aware"
batch_size = 50

[privacy]
shield_enabled = true
audit_log = true

[skills]
directory = "~/.dumclaw/skills"
auto_update = true
EOF

    log_success "Config created at $INSTALL_DIR/dumclaw.toml"
}

create_entrypoint() {
    log_info "Creating entry point..."

    mkdir -p "$BIN_DIR"

    cat > "$BIN_DIR/dumclaw" << 'DUMCLAW_SCRIPT'
#!/usr/bin/env bash
# Dumclaw CLI entry point

DIR="${HOME}/.dumclaw"
export PYTHONPATH="${DIR}/src:${PYTHONPATH}"

if [ ! -d "$DIR/src" ]; then
    echo "Error: Dumclaw not installed. Run installer first."
    exit 1
fi

python3 -m dumclaw.main "$@"
DUMCLAW_SCRIPT

    chmod +x "$BIN_DIR/dumclaw"
    log_success "Entry point created at $BIN_DIR/dumclaw"
}

post_install() {
    log_info "Post-installation steps..."

    # Create alias suggestion
    SHELL_RC="${HOME}/.bashrc"
    if [ -f "$SHELL_RC" ]; then
        if ! grep -q "dumclaw" "$SHELL_RC" 2>/dev/null; then
            echo '' >> "$SHELL_RC"
            echo '# Dumclaw' >> "$SHELL_RC"
            echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$SHELL_RC"
            echo 'alias dumclaw="$HOME/.local/bin/dumclaw"' >> "$SHELL_RC"
        fi
    fi

    log_success "Post-install complete"
}

print_summary() {
    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}  Dumclaw v$VERSION Installation Complete!${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo ""
    echo "Binary location: $BIN_DIR/dumclaw"
    echo ""
    echo -e "${BOLD}Run these commands:${NC}"
    echo ""
    echo "  1. Add to PATH:"
    echo -e "     ${GREEN}export PATH=\"\$HOME/.local/bin:\$PATH\"${NC}"
    echo ""
    echo "  2. Initialize Dumclaw:"
    echo -e "     ${GREEN}dumclaw init${NC}"
    echo ""
    echo "  3. Start Dumclaw:"
    echo -e "     ${GREEN}dumclaw start${NC}"
    echo ""
    echo "For help: dumclaw --help"
    echo ""
    echo -e "${YELLOW}Tip:${NC} Add the PATH export to ~/.bashrc to make it permanent:"
    echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc"
    echo ""
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --dir)
            INSTALL_DIR="$2"
            shift 2
            ;;
        --python)
            PYTHON="$2"
            shift 2
            ;;
        --base-url)
            export DUMCLAW_BASE_URL="$2"
            shift 2
            ;;
        --no-ollama)
            SKIP_OLLAMA=true
            shift
            ;;
        --no-config)
            SKIP_CONFIG=true
            shift
            ;;
        --uninstall)
            uninstall
            ;;
        --help|-h)
            usage
            ;;
        *)
            log_error "Unknown option: $1"
            usage
            ;;
    esac
done

# Run installation
check_requirements
create_dirs
install_dependencies
install_ollama
install_dumclaw
create_config
create_entrypoint
post_install
print_summary
