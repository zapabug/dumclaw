Bunker Command Approval System
The bunker has different command permissions:
| Command Type | Requires Signing | Requires Human Approval | Examples |
|-------------|-----------------|----------------------|----------|
| Auto-approved | ✅ | ❌ | Reply to DM, default responses |
| User-approved | ✅ | ✅ | Send new DM, post note, admin commands |
So the flow is:
1. Auto-approved commands: Dumclaw can execute without asking user (e.g., "reply to the DM that just came in")
2. User-approved commands: Dumclaw requests bunker to sign, bunker prompts user in their app, user approves/rejects
This is the security model - the bunker (user's key holder) controls what actions require human approval!
What Dumclaw Needs
1. Command registry with approval requirements
2. Bunker integration for signing requests
3. Human approval flow - when bunker prompts user
Plan for this
Let me ask clarifying questions about:
1. Command permission levels
2. How to configure permissions
3. Default permissions
4. User approval UX (bunker app handles this)
Understanding: Bunker Command Permission Levels
Command Type	Signing	Human Approval	Example
Auto-approved	✅	❌	Reply to incoming DM, default nostr replies
User-approved	✅	✅	Send new DM, post note, admin commands
Flow
Auto-approved (no prompt):
Dumclaw → Bunker → Sign → Done (instant)
User-approved (human prompt):
Dumclaw → Bunker → User approves in app → Sign → Done
---
Questions for Plan
1. Command permission registry:
   - Where define which commands need approval?
   - Config file? Code? Both?
   - Default: everything user-approved?
2. Permission levels:
   - Just 2 levels (auto/user)?
   - More granular (e.g., send_dm, post_note, set_admin)?
   - Per-user overrides?
3. Bunker prompts user:
   - Bunker handles UX (e.g., Amber app)
   - Dumclaw just requests and waits
4. For admin commands:
   - set_admin = user-approved?
   - add_npub / remove_npub = user-approved?
   - Others?
5. Priority:
   - 1: Paste URI + basic bunker
   - 2: Command permission registry
   - 3: Admin commands with approval
   - 4: QR/generate flow
   - 5: Cleanup nostr-sdk