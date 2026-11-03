# Oracle operation

Instance: index-desk, Ubuntu 24.04, VM.Standard.E2.1.Micro, x86_64, 1 GB RAM. SSH: ubuntu@129.225.81.114. Application location /opt/index-desk. Deployment uses the existing built frontend and one Python worker, not Node/Postgres/Redis services. A 2 GB swap file is configured as a memory-pressure buffer. Short live checks succeeded; sustained market-session reliability on the shared Micro CPU remains to be monitored.

The systemd unit index-desk is enabled at boot with restart-on-failure, a 750 MB memory limit and 1 GB swap limit for the service. Dashboard listens only on 127.0.0.1:8000 on Oracle. Runtime data and private token files are writable only by the desk service account; the environment file is private.

Oracle owns Telegram market/news monitoring and Dhan renewal. The local backend was stopped and local notification/Telegram/renewal flags disabled to prevent duplicates. The former DigitalOcean container remains stopped. Do not start a second production owner with the same credentials.

## Dashboard access

Open http://localhost:8080 while the private SSH tunnel is running. This serves the Oracle application, not a local backend. To reconnect after restarting the PC:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run-oracle.ps1
```

The current tunnel was started hidden; its PID is in .verification/oracle-tunnel.pid. Closing the tunnel or switching off the PC does not stop Oracle alerts; it only ends dashboard access from this PC. Direct public HTTP access is intentionally not configured.

## Data and recovery

Consistent SQLite snapshots from the local configured stores were copied to Oracle; source local databases remain intact. Runtime files are under /opt/index-desk/backend/data and the private renewal store under /opt/index-desk/backend/secrets. The original staging data is preserved under backend/staging-data. Keep backups private; never commit environment/key/token/database files.

Inspect/restart the service using systemctl status index-desk and sudo systemctl restart index-desk through SSH. Do not publish raw logs or environment contents. If reverting to local, stop Oracle first, transfer its latest effective credential and records privately, then enable exactly one local owner.

Initial production checks: health OK; dashboard HTTP200; all three index feeds usable; Telegram market/news enabled without reported delivery errors; renewal owner true and persistence pending false. Staging memory about89MB and live endpoint response times1.4-1.5seconds; these are short observations, not a reliability guarantee.

## Private mobile and laptop URL

https://index-desk-oracle.tailacb64c.ts.net is now enabled through persistent Tailscale Serve. Connect each device to the same Tailscale network, then open this URL. Phone access does not require the laptop. SSH tunnelling is optional. Laptop HTTPS root and health were verified HTTP200; phone access requires the user to connect their Tailscale app. No public Funnel was enabled.
