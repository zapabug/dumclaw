from config import PRIVATE_KEY, PUBLIC_KEY

RELAY_PUBLIC = "wss://relay.snort.social"

# Configuration for publisher system
PUBLISHER_CONFIG = {
    "relay_url": RELAY_PUBLIC,
    "ping_interval": 30,
    "ping_timeout": 10,
    "reconnect_delay": 3,
    "max_retries": 5
}