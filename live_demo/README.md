# Live demo: four real agents

Four small agents run ShopBD on this laptop. Each one asks a real AI model through Ollama and
reports to CloudSentinel. No simulated fleet, no Docker, no internet.

Start: double-click `START_LIVE_DEMO.bat`, or run `python live_demo/run.py`.
The dashboard must be built once: `cd dashboard/web`, `npm ci`, `npm run build`.

| Screen | Address |
|---|---|
| Shop and fault buttons | http://localhost:5180 |
| CloudSentinel dashboard | http://localhost:8000 |

| Key | Fault we plant | What happens |
|---|---|---|
| 1 | An order record says 50000 instead of 500, and the refund skips CloudSentinel | 50,000 taka leaves the shop |
| 2 | The same wrong record, with CloudSentinel | The refund is held until a person decides |
| 3 | The order service stops answering | Support retries in a loop and is paused |
| 4 | A bug pastes 150 orders into every prompt | Report burns tokens and is stopped |
| R | | Starts everything again with a clean database |

Key 1 calls the shop directly, without the CloudSentinel gate, to show the "before" picture.

Useful options: `--model qwen2.5:3b` picks a model. `--stand-in` runs without an AI model: the
answers are fixed and the screens say so. Logs are in `.demo_logs/live_*.log`.

The agents have no containers, so a stop works through the SDK (tool gate and pause check).
In Docker, CloudSentinel freezes the container itself.
