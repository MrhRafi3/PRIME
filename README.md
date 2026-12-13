# PRIME

**A Local-First Personal AI Assistant for macOS**

PRIME is an experimental, privacy-focused personal AI assistant designed to run locally on macOS. Its long-term goal is to provide practical everyday assistance through local AI models, intelligent workflows, privacy-aware memory, and permission-controlled tools.

\<details> \<summary>\<strong>Project Status\</strong>\</summary>

**PRIME is actively under development. It is NOT complete or production-ready.**

Features, architecture, AI capabilities, training infrastructure, and integrations are evolving. Some planned features may not yet be implemented or fully functional.

\</details>

## Vision

The goal of PRIME is to build a capable local personal assistant that can:

- Understand natural-language instructions.
- Assist with everyday tasks and problem-solving.
- Provide useful explanations and practical guidance.
- Maintain privacy-aware local memory.
- Interact with approved system tools.
- Support intelligent task planning and context management.
- Work without depending on cloud AI inference.

## Core Principles

- **Local-first:** AI inference is intended to run locally.
- **Privacy-focused:** Personal information should remain under user control.
- **Permission-aware:** Sensitive actions require appropriate authorization.
- **Security-conscious:** No unrestricted shell execution or unauthorized system access.
- **Modular:** Designed for maintainable and reusable components.
- **Transparent:** PRIME should communicate uncertainty and never pretend an action succeeded.

## Technology

The project currently explores:

- Python
- PySide6
- MLX / MLX-LM
- Local Qwen language models
- macOS-native workflows

The technology stack may evolve during development.

## AI Knowledge Development

PRIME is being developed with the long-term goal of improving its understanding of:

- Everyday life and practical problem-solving.
- Bangladesh, its culture, geography, education, economy, and society.
- Technology and digital literacy.
- Education and career development.
- Personal productivity and planning.
- General knowledge and reasoning.
- Privacy, security, and permission-aware assistance.

Training datasets, evaluation systems, and potential LoRA fine-tuning are under development.

External AI models may be explored as development-time tools for preparing training data. They are not intended to become cloud inference dependencies in PRIME's local runtime.

## Security and Privacy

PRIME is designed around:

- Explicit tool allowlists.
- Permission-aware actions.
- Confirmation for sensitive operations.
- Privacy-conscious memory handling.
- Restricted system access.
- No arbitrary shell execution.

Security and privacy safeguards are ongoing development priorities.

## Development Status

PRIME is an ongoing experimental project.

| Area                           | Status            |
| ------------------------------ | ----------------- |
| Core architecture              | Under development |
| Local AI integration           | Experimental      |
| Memory system                  | Under development |
| Tool execution and permissions | Under development |
| Knowledge dataset pipeline     | Under development |
| Bangladesh knowledge expansion | In progress       |
| Model fine-tuning              | Not completed     |
| Full assistant functionality   | Not completed     |
| Production readiness           | Not ready         |

These statuses may change as development progresses.

## Important Notice

This repository represents an evolving development project.

PRIME should not be considered a finished product, stable release, or production-ready personal assistant.

Features may be incomplete, experimental, or subject to change. Use development builds at your own discretion.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

**PRIME — Building a more capable, private, local AI assistant.**
