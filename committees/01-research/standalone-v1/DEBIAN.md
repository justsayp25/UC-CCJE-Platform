# Running on a Debian server

Same code as Windows. Do this once on the server:

```
sudo apt update
sudo apt install -y python3 python3-venv caddy
sudo useradd --system --create-home --home-dir /opt/ccje ccje
# copy this folder's contents to /opt/ccje, then:
sudo chown -R ccje:ccje /opt/ccje
sudo -u ccje python3 /opt/ccje/run.py import "/opt/ccje/CCJE Research Repository.xlsx"
sudo cp /opt/ccje/deploy/ccje.service /etc/systemd/system/
sudo systemctl enable --now ccje
sudo journalctl -u ccje | grep "Setup code"      # code for creating the first account in the browser
sudo cp /opt/ccje/deploy/Caddyfile /etc/caddy/Caddyfile   # edit the name first
sudo systemctl reload caddy
```

The first `run.py` call builds the Python environment by itself. Then open the site and create the first
account (administrator); it asks for the setup code from the line above. That administrator adds everyone else.

Rules for a shared server:
- Always put HTTPS (Caddy) in front. Without it, passwords cross the network in plain text.
- Keep port 5000 closed to everyone but the server itself (the service listens on 127.0.0.1 only).
- For access from off-campus, use a VPN such as Tailscale or WireGuard. Don't open the server to the internet.
- Back up `/opt/ccje/data` (the database). The app also keeps 30 automatic copies in `data/backups`.
- Delete the .xlsx from the server after import if it isn't needed there.

Local AI on the server: install Ollama (`curl -fsSL https://ollama.com/install.sh | sh`), then
`sudo -u ccje python3 /opt/ccje/run.py ai-setup`. Without a graphics card, use the smaller model:
`... run.py ai-setup gemma3:1b`.
