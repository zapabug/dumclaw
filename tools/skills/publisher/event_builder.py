import json
import time
from pynostr.event import Event
from pynostr.key import PrivateKey
from nip44 import get_conversation_key, encrypt as nip44_encrypt

from config import PRIVATE_KEY, PUBLIC_KEY


def create_note_event(text):
    event = Event(
        kind=1,
        content=text,
        pubkey=PUBLIC_KEY
    )
    
    event.sign(PRIVATE_KEY.hex())
    return event


def create_tagged_note_event(text, tagged_pubkey):
    event = Event(
        kind=1,
        content=text,
        pubkey=PUBLIC_KEY
    )
    
    event.tags.append(["p", tagged_pubkey])
    event.sign(PRIVATE_KEY.hex())
    return event


def create_dm_event(recipient_pubkey, text, reply_to=None):
    """
    Create NIP-17 DM (gift wrap → seal → rumor)
    """
    
    # Step 1 — rumor (kind 14)
    tags = [["p", recipient_pubkey]]
    
    if reply_to:
        tags.append(["e", reply_to])
    
    rumor = {
        "kind": 14,
        "pubkey": PUBLIC_KEY,
        "created_at": int(time.time()),
        "tags": tags,
        "content": text
    }
    
    rumor_json = json.dumps(rumor)
    
    # Step 2 — seal (kind 13)
    conv_key = get_conversation_key(PRIVATE_KEY, recipient_pubkey)
    
    encrypted_rumor = nip44_encrypt(rumor_json, conv_key)
    
    seal_event = Event(
        kind=13,
        content=encrypted_rumor,
        pubkey=PUBLIC_KEY
    )
    
    seal_event.sign(PRIVATE_KEY.hex())
    seal_json = json.dumps(seal_event.to_dict())
    
    # Step 3 — gift wrap (1059)
    ephemeral = PrivateKey()
    
    wrap_key = get_conversation_key(ephemeral, recipient_pubkey)
    
    encrypted_seal = nip44_encrypt(seal_json, wrap_key)
    
    gift = Event(
        kind=1059,
        content=encrypted_seal,
        pubkey=ephemeral.public_key.hex()
    )
    
    gift.tags.append(["p", recipient_pubkey])
    gift.sign(ephemeral.hex())
    
    return gift