# Low-cost personal hosting and Dhan renewal

## Hosting decision

Start with a DigitalOcean Basic regular-CPU Droplet, Bangalore, Ubuntu 24.04 LTS,
1 vCPU / 1 GB RAM / 25 GB disk, listed at $6/month before taxes and optional extras.
This is a pilot sizing estimate, not a measured capacity guarantee. The 2 GB / $12
plan gives more headroom. Monitor memory, disk and response latency during a full
market session before depending on it. A single server has no failover.

Signup credit eligibility was confirmed by the official signup-credit documentation:
all products except SaaS Add-Ons are eligible. The user's billing showed $4.98
remaining. Credits are not a spending cap.
[Signup credit](https://docs.digitalocean.com/platform/billing/signup-credit/).

## Deployment status: 19 September 2026

The app is deployed on 165.232.176.243 in /opt/index-desk using Docker Compose.
Ubuntu kernel 6.8.0-139-generic; approximately 1 GB RAM and 25 GB disk.
Docker and Tailscale are installed; a 1 GB swap file supports build-time peaks.
UFW is enabled with SSH allowed. The app port is bound only to 127.0.0.1.
The source image built successfully, frontend returned HTTP 200, and all three
Dhan index endpoints plus India VIX returned last-available market data. The
container was healthy and used approximately 70 MB in this idle check. This
is not a market-hours load test. Local history and notifications were copied
using SQLite online backups into the persistent server data volume.

Private phone HTTPS is enabled: https://index-desk.tailacb64c.ts.net/ .
The frontend and health endpoint both passed HTTPS checks. Keep Tailscale
connected on the phone with the same account. Dhan automatic renewal is ON on the server; status verified renewal_owner=true with no error. No local Python backend/listener was found, and local .env renewal was disabled to prevent competing owners.
The transferred token expiry was 20 September 2026, 13:02:51 IST. No token was
printed or renewed during deployment. GIFT Nifty and Dow Jones remain unavailable
without the additional provider credentials. Telegram delivery is unverified.

Temporary desktop access from Windows PowerShell (keep terminal open):

```powershell
ssh -N -L 18000:127.0.0.1:8000 -i "$env:USERPROFILE\.ssh\index_desk" root@165.232.176.243
```

Open http://localhost:18000. This tunnels to the cloud app; it does not start
the local backend. For phone access, use the private HTTPS address above with Tailscale connected.

## Deployment configuration

The production Compose file runs one backend serving the built frontend and
persistent SQLite databases. It has one renewal owner, automatic process
restart, a non-root container, private credential volume, log rotation, memory
limit and a process health check. An unhealthy health check alone does not
restart a container; it also does not establish broker freshness.

The HTTP port binds only to server loopback. Use Tailscale on the server and
your phone/desktop, signing into your personal tailnet. Restrict access to your
own devices. Tailscale Serve supplies a private HTTPS URL without buying a
domain. Keep the phone's Tailscale connection enabled when opening the dashboard.
Do not enable Funnel or publish port 8000 publicly; this application does not
implement its own user login.

References: [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve),
[Tailscale personal plan](https://tailscale.com/pricing),
[Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/).

After billing eligibility/cost is accepted and the server exists:

1. Install Docker Engine with the Compose plugin and Tailscale using their
   official instructions. Use SSH keys. Enable host security updates; allow
   SSH only from your admin IP or private network. Keep port 8000 closed in the
   cloud firewall.
2. Transfer a clean source checkout, excluding .env, node_modules, .venv,
   local databases and secrets. Do not upload the entire IDE directory.
3. Create .env.production privately from .env.example, chmod 600 it, set
   DATA_MODE=live, BROKER_PROVIDER=dhan, DHAN_CLIENT_ID, DHAN_ACCESS_TOKEN.
   Optional Telegram credentials enable background phone delivery.
4. Stop the local backend using the same token before enabling
   DHAN_AUTO_RENEW=true on the cloud instance. Use one worker and one server.
5. Build the image on a machine with enough RAM. A 1 GB VPS can run out of
   memory during dependency installation/build. Prefer building on another
   Linux amd64 machine and transferring with docker save/load, or provide
   temporary build capacity. The 700 MB limit is for runtime, not the build.
6. From the project root on the Linux server:

   ```sh
   docker compose -f docker-compose.production.yml up -d --build
   docker compose -f docker-compose.production.yml ps
   curl --fail http://127.0.0.1:8000/api/v1/health
   sudo tailscale up
   sudo tailscale serve --bg http://127.0.0.1:8000
   ```

   Follow Tailscale's HTTPS enablement prompt if needed. Open the printed
   private URL on your signed-in phone. Set FRONTEND_ORIGIN in .env.production
   to this HTTPS origin and recreate the app container.
7. Verify Alerts authentication expiry and data timestamps, restart the
   container and verify persistence, then test Telegram delivery. External delivery and phone checks remain pending.

Preserve both named volumes when updating. Do not use down -v. Keep encrypted
off-server backups of SQLite and protect any credential backups. Stop the app
before copying SQLite database files, or use SQLite's online backup API.
Document a restore test. Account for any provider backup charges separately.
Watch OS disk space, memory and application data freshness. Budget alerts
notify; they do not shut down the server automatically.

## Dhan renewal

Implemented but disabled by default. Set DHAN_AUTO_RENEW=true in the private
environment and restart a single backend to enable. This applies only to
still-active Dhan Web tokens. The worker checks every minute, renews within
two hours of expiry, and retries failed requests after five minutes. It runs
outside market hours as well.

Renewal invalidates the old token. In-flight Dhan calls and renewal share a
lock. A process lock prevents multiple local renewal owners sharing one store;
it cannot coordinate separate machines. Stop the laptop copy before cloud
ownership begins.

Replacement tokens are saved using atomic file replacement, private Linux
file permissions and a persistent volume. On Windows, protect the secrets
directory with your user-account ACLs as you protect .env. The original .env
token acts as a seed; it is not rewritten. The replacement is reloaded after
restart when the seed is unchanged. A manually changed .env token overrides
the stored replacement. Keep the secrets volume private and persistent.

If storage fails after rotation, the process keeps the replacement in memory
and retries saving rather than rotating again. Keep it running while fixing
storage. A crash between broker rotation and local persistence can still
require manual token regeneration. Expired tokens cannot be renewed.

Status appears in Alerts and /api/v1/auth/status without token values.
Renewal failures enter the SYSTEM / AUTHENTICATION alert feed when notification
monitoring is enabled, and use Telegram when configured. They are not
guaranteed to reach a phone unless delivery works.
[Official Dhan authentication](https://dhanhq.co/docs/v2/authentication/).

## Informational dropdown

India VIX uses Dhan instrument 21 in the same quote batch as the three indices.
A read-only check on 19 September returned 11.39, source timestamp
18 September 2026 20:08:53 IST; this is a last available quote.

GIFT Nifty and Dow Jones have Upstox adapters and require a valid
UPSTOX_ACCESS_TOKEN. They show unavailable when credentials/data are missing.
Exchange quote time is never replaced with the local fetch time. Prices are
cached for 60 seconds; these are informational levels, not entry signals.
Upstox publishes instrument refresh intervals of 120 seconds for GIFT Nifty
and 20 seconds for Dow Jones; refresh cadence does not guarantee quote age.
[Upstox global instruments](https://upstox.com/developer/api-documentation/announcements/global-instruments/).

## Historical pre-deployment verification

The paragraph below records an earlier development stage. For current deployment and verification status, see [SESSION_HANDOFF.md](SESSION_HANDOFF.md).

51 backend tests passed, including mocked renewal, concurrent calls, restart
recovery, changed seed, expiry gating, sanitized failures, local owner locking,
disk-failure recovery and informational quote freshness. Four frontend helper
tests and five server-render checks passed. The frontend production build
passed. No real token renewal was invoked. Production Compose schema validation passed using the example environment. Docker daemon access was unavailable, so the image was not built here. Container/cloud launch and mobile
browser visual verification remain to be completed on the target environment.

Cloud renewal handover verified: container healthy after recreation; HTTPS auth status confirms sole local owner. First scheduled broker rotation is still pending (last_renewed_at is null). Telegram is now configured for the verified private chat; dashboard alerts are enabled. A requested test message was accepted by Telegram and the user confirmed receipt on their phone. The laptop seed token may stop working after cloud rotation; keep renewal owned by the server.

Telegram handover: private chat identified from the bot hello/start update, server delivery enabled and local delivery disabled. Credentials transferred over SSH without output. A subsequently requested test message was sent and the user confirmed phone receipt.
