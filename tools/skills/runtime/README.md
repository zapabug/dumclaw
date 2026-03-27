# DumClaw Skills Runtime

This directory contains the **DumClaw skill execution framework**.
It is responsible for loading, validating, and executing installed skills.

The runtime is intentionally lightweight so DumClaw can operate on **low-resource systems and small local LLMs**.

---

# Runtime Components

All runtime logic lives in:

```
dumclaw/tools/skills/runtime/
```

### controller.py

The **entry point for skill execution**.

Responsibilities:

* receives tool/skill calls from the router or agent
* verifies the requested skill exists
* passes execution to the runtime pipeline

---

### registry.py

Handles **skill discovery and loading**.

Responsibilities:

* discover installed skills
* read `manifest.json`
* locate the skill entrypoint
* load the `execute()` function dynamically

The registry only loads **locally installed skills**.

External discovery (CVMI, ClawHub, etc.) happens outside the runtime.

---

### executor.py

The **compatibility execution wrapper**.

Responsibilities:

* enforce the DumClaw Skill Execution Standard
* support weak models and legacy skills
* provide safe fallback behavior

All skills are executed through this layer.

---

# Execution Flow

```
User Input
↓
LLM Router
↓
Controller.execute_skill()
↓
Registry.discover_skills()
↓
Registry.load_skill_entrypoint()
↓
Executor.run_skill()
↓
Skill.execute()
```

This separation keeps execution logic deterministic while allowing the LLM to focus on **intent detection and response formatting**.

---

# DumClaw Skill Execution Standard

All skills are executed through a compatibility wrapper that supports two input modes.

### Direct Input

Used when the router or LLM provides a final message.

```
message → skill.execute(message)
```

### Hint-Based Execution

Used when a small model cannot produce a final message.

```
message_hint
↓
local persona generation
↓
skill.execute(message)
```

This ensures:

* small models remain usable
* skills degrade gracefully
* older hardware can run DumClaw
* AI-generated skills remain compatible

---

# Skill Structure

Each skill must contain:

```
skill_name/
├── manifest.json
└── execute.py
```

### manifest.json

Contains skill metadata such as:

* skill name
* description
* entrypoint
* parameters

### execute.py

Defines the execution function:

```
def execute(...):
```

This function is loaded dynamically by the runtime registry.

---

# Installing New Skills

To add a skill manually:

1. Create a directory inside:

```
dumclaw/tools/skills/
```

2. Add:

```
manifest.json
execute.py
```

3. The runtime registry will automatically detect the skill.

---

# Skill Sources

Skills may originate from multiple sources:

* local filesystem
* CVMI discovery
* ClawHub
* AI-generated skills

However, **only locally installed skills are executed by the runtime**.

External discovery and installation are handled separately from the execution system.
