# Local operation

The PC runs one backend serving both dashboard and API at http://localhost:8000. Telegram market/news monitoring and Dhan automatic renewal run in that process. Keep the PC awake and connected to the internet. Closing the browser does not stop the backend; shutting down or sleeping the PC interrupts monitoring.

Cloud app ownership was stopped during migration. Keep it stopped while local renewal and Telegram workers are enabled. Do not start the old cloud container in parallel. Cloud volumes were preserved.

Migrated records are stored separately under backend/data/cloud-migration-20261013. The local private renewal store is backend/secrets/local-owner-token.json. These paths and .env are excluded from Git. Do not share them.

To restart manually after stopping the background backend, run from this project:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

Do not start a second copy while port 8000 is in use. The initial local run is a hidden background process, with its PID recorded in .verification/local-app.pid and output in .verification/local-app.stdout.log / local-app.stderr.log. It is not a Windows startup service; restart it after a PC reboot. Log files may contain operational details and should not be published.

## Superseded by Oracle migration

The app now runs on Oracle. Local alert/renewal workers are disabled. Use run-oracle.ps1 and http://localhost:8080 for the private Oracle dashboard; see ORACLE_OPERATION.md.
