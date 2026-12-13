# Accessible n8n - NVDA Screen Reader Add-on

[![Release NVDA Addon](https://github.com/rakeshhonisty/accessible-n8n-nvda-addon/actions/workflows/release.yml/badge.svg)](https://github.com/rakeshhonisty/accessible-n8n-nvda-addon/actions)
[![License: GPL v2](https://img.shields.io/badge/License-GPL%20v2-blue.svg)](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html)
[![NVDA Compatibility](https://img.shields.io/badge/NVDA-2021.1%20to%202026.2%2B-brightgreen)](https://www.nvaccess.org/)

**Accessible n8n** makes [n8n](https://n8n.io) (the popular workflow automation and AI orchestration platform) completely accessible to visually impaired and blind screen reader users.

**Author:** Dr. Rakesh (<rakesh.honistyboy@gmail.com>)  
**Repository:** [https://github.com/rakeshhonisty/accessible-n8n-nvda-addon](https://github.com/rakeshhonisty/accessible-n8n-nvda-addon)

By utilizing n8n's public REST API and local process management, this add-on replaces the inaccessible graphical 2D drag-and-drop canvas with a keyboard-driven, screen-reader-first native interface.

---

## Key Highlights

- **Linearized Node Graph & Accessible Wiring**: Add, configure, wire, and inspect connections between nodes without drag-and-drop.
- **Workflow Template Hub & Creator**: Includes pre-built automation templates across scheduled syncs, webhooks, AI agent pipelines, DevOps error alerting, and ETL batch processors. Easily save your own custom templates.
- **Multi-Service API Hub**: Manage credentials for n8n API, OpenAI, Anthropic Claude, Google Gemini, Telegram, Discord, Slack, GitHub, and custom Bearer tokens.
- **Execution & Output Log Inspector**: Inspect node-by-node JSON payloads, execution status, and error stack traces with quick copy-to-clipboard functionality. A failed run tells you *why* it failed in plain words, announced by the screen reader.
- **Integrated Local Server Controller**: Launch, check, and stop the local `n8n` process directly from NVDA.

---

## Keyboard Shortcuts

| Shortcut | Context | Action |
| :--- | :--- | :--- |
| `NVDA + Shift + N` | Global | Opens the Accessible n8n Workflow Manager |
| `NVDA + Shift + Alt + N` | Global | Speaks current n8n server connectivity and status |
| `Alt + W` | Main Dialog | Switch to Workflows tab |
| `Alt + T` | Main Dialog | Switch to Templates tab |
| `Alt + L` | Main Dialog | Switch to Executions Log tab |
| `Alt + C` | Main Dialog | Switch to API & Credentials tab |
| `Alt + S` | Main Dialog | Switch to Local Server tab |
| `F5` | Main Dialog | Refresh current list |
| `Alt + A` | Workflow Editor | Add new node |
| `Alt + C` | Workflow Editor | Configure selected node parameters |
| `Alt + W` | Workflow Editor | Wire / Connect nodes |
| `Alt + U` | Workflow Editor | Disconnect nodes |
| `Alt + I` | Workflow Editor | Inspect readable flow summary |
| `Alt + S` | Workflow Editor | Save workflow to n8n instance |

---

## Installation

1. Download the latest `accessible_n8n-1.0.0.nvda-addon` from the [Releases](https://github.com/rakeshhonisty/accessible-n8n-nvda-addon/releases) page (or from your Downloads folder).
2. Press `Enter` on the `.nvda-addon` file in Windows Explorer or install it from NVDA Menu -> Tools -> Add-on store -> Install from file.
3. Confirm the installation and restart NVDA.

---

## Building from Source

```bash
# Clone the repository
git clone https://github.com/rakeshhonisty/accessible-n8n-nvda-addon.git
cd accessible-n8n-nvda-addon

# Run unit tests
python -m unittest discover -s tests

# Build the .nvda-addon package (automatically packages and copies to Downloads)
python build.py
```

---

## License

This project is licensed under the GPL v2 License.
