# Ongoing

## Now

### Testing Tool Calling (qwen3.5:9b)
- Found issue: qwen3.5:9b wraps args as `{'kwargs': ...}` instead of `{'npub': ...}`
- Cause: Wrapper functions had no type signatures
- Fix: Added inspect.Signature to get_tools_functions()
- Status: Fixed, need to restart Dumclaw and test

### Testing Models for Tool Calling
| Model | Status |
|-------|--------|
| qwen3:8b | ✅ works |
| qwen3.5:2b | ✅ works |
| qwen3.5:9b | ✅ fixed (needed proper signatures) |
| granite4:350m-h | ✅ works |
| granite4:1b-h | ✅ works |

### NIP-46 Bunker
- Fixed: connect_to_bunker() now works (PublicKey.parse bug)
- Fixed: _send_request() decryption (needed PublicKey, not hex string)
- Found: some relays fail, order matters - primal.net works first
- Next: Test reconnection after Dumclaw restart

## Next

- [ ] Restart Dumclaw, test set_admin_npub tool call
- [ ] Test Paste URI flow
- [ ] Test DM sending/receiving
- [ ] Add set_allowed with Amber flow

## Found

- granite4:350m-h and granite4:1b-h work with tool calling (h = hybrid mode)
- qwen3.5:9b has model bug with kwargs naming


## Done but **Not** tested by user