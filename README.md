# ip-logger

Lightweight self-hosted IP, timestamp, and metadata logger with terminal dashboard and browser fingerprinting.

## Layout
- `ip-logger` — Python gradient CLI launcher (`--credits`, `--no-anim`, forwards args to `iplog.py`)
- `iplog.py` / `iplog/` — Core application & TUI modules (`iplog/ext/` extensions)
- `bin/ip_logger_cli` — Direct entry launcher
- `config/` & `profiles/` — Default settings and runtime profiles
- `scripts/` & `docs/` — Helper scripts and notes

## Usage
```bash
./ip-logger
./ip-logger <webhook_url> <target_url>
./ip-logger --credits

Credits
ip-logger · by swivel (@emptyworth) — say hi on discord (@emptyworth).
