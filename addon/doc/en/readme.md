# Accessible n8n - NVDA Add-on

**Author:** Dr. Rakesh (<rakesh.honistyboy@gmail.com>)  
**Compatibility:** NVDA 2021.1 to 2026.2+  
**Shortcut:** `NVDA + Shift + N`  
**Repository:** [https://github.com/rakeshhonisty/accessible-n8n-nvda-addon](https://github.com/rakeshhonisty/accessible-n8n-nvda-addon)

---

## Overview

**Accessible n8n** makes the powerful workflow automation platform [n8n](https://n8n.io) completely accessible to visually impaired and blind screen reader users. 

Instead of struggling with n8n's visual 2D canvas, drag-and-drop wiring, and coordinate-based node layouts, this add-on provides a native, keyboard-driven interface with structured lists, hierarchical flow inspectors, linear connection builders, dynamic parameter dialogs, and a built-in workflow template hub.

---

## Key Features

1. **Complete Workflow Management**:
   - Create, list, search, duplicate, activate/deactivate, and delete workflows.
   - Import and export workflows to/from standard n8n JSON files.
2. **Accessible Node Graph & Wiring Builder**:
   - Add nodes from an extensive categorized catalog (Triggers, Actions, Data Transformers, Logic, AI/LLMs, Messaging).
   - Configure node parameters with accessible input controls and JSON editors.
   - Wire node outputs to inputs using accessible selection dropdowns without touching a mouse.
   - Inspect linear flow summaries (e.g. `[Schedule Trigger] -> [HTTP Request] -> [Filter] -> [Discord]`).
   - Built-in graph validation to detect disconnected nodes, errors, and cycles.
3. **Workflow Automation Template Hub & Custom Creator**:
   - Pre-loaded with official automation templates spanning scheduled polling, webhook ingestion, AI agents, incident alerting, and ETL batch processing.
   - Save any workflow as a reusable custom template with one click.
   - Import and export template packs to share with the community.
4. **Multi-Service API & Credential Hub**:
   - Centralized, persistent configuration for n8n API keys, OpenAI, Anthropic Claude, Google Gemini, Telegram Bots, Discord Webhooks, Slack, GitHub tokens, and custom Bearer authentication.
   - Built-in connection tester and secure JSON export/import.
5. **Execution Inspector & Live Log Viewer**:
   - Review past workflow execution runs with success/error status badges.
   - **Read the reason a run failed in plain words**: select a failed execution and press the *Why did it fail?* button, or open it and hear the failing node, the message and the node it came from. The raw stack trace stays available behind *Copy Error Details*.
   - Step through executed nodes and inspect inputs, outputs, and stack traces with copy-to-clipboard buttons.
6. **Local Server Controller**:
   - Check if n8n is running on `localhost:5678`.
   - Start and stop the local server directly from NVDA.
   - View and copy live server process logs.

---

## Keyboard Shortcuts

| Shortcut | Context | Action |
| :--- | :--- | :--- |
| `NVDA + Shift + N` | Global | Opens the Accessible n8n Workflow Manager dialog |
| `NVDA + Shift + Alt + N` | Global | Quick status announcement of n8n server connectivity |
| `Alt + W` | Main Dialog | Switch to Workflows tab |
| `Alt + T` | Main Dialog | Switch to Templates tab |
| `Alt + L` | Main Dialog | Switch to Executions Log tab |
| `Alt + C` | Main Dialog | Switch to API & Credentials tab |
| `Alt + S` | Main Dialog | Switch to Local Server tab |
| `F5` | Main Dialog | Refresh current list (Workflows or Executions) |
| `Alt + A` | Workflow Editor | Add new node |
| `Alt + C` | Workflow Editor | Configure selected node parameters |
| `Alt + W` | Workflow Editor | Wire / Connect nodes |
| `Alt + U` | Workflow Editor | Disconnect nodes |
| `Alt + I` | Workflow Editor | Inspect readable flow summary |
| `Alt + S` | Workflow Editor | Save workflow to n8n instance |

---

## Quick Start Tutorial

1. Press `NVDA + Shift + N` to open the Accessible n8n Manager.
2. Go to the **API & Credentials** tab (`Alt + C`) and select **n8n Instance API** -> press **Configure** (`Alt + K`).
3. Enter your n8n Base URL (defaults to `http://localhost:5678`) and your n8n API key (generated in n8n under *Settings > n8n API*).
4. Press **Test n8n Connection** (`Alt + T`) to verify connectivity.
5. Switch to the **Templates Hub** tab (`Alt + T`), select a template (e.g. *Scheduled API Polling, Filtering & Notification*), and press **Create Workflow from Selected Template**.
6. The accessible editor opens. Adjust node parameters (`Alt + C`) and press **Save to n8n** (`Alt + S`).
