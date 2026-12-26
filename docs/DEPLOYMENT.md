# Anueron: Deployment

How the live site runs, how to put it up the first time, and what to do when something breaks. Rules are in [SECURITY.md](SECURITY.md). Prices and limits were read on **25 Dec 2026**, in US dollars, before tax.

**Status: planned, not deployed.** The files were tested on a Mac with Docker. [Section 12](#12-what-was-tested) lists what only a real server can prove.

## 1. The choice

**One small server: AWS Lightsail, Mumbai, Ubuntu 24.04, 2 GB memory, $12 a month.** Docker Compose runs four parts on it. The free name comes from DuckDNS and the free HTTPS certificate from Let's Encrypt.

- **Cost:** $12 a month plus tax. A new AWS account gets $100 of credit, and AWS says it can be used for Lightsail, so the hackathon should cost **$0**. On AWS's free plan the account closes after 6 months or when the credit ends.
- **Fallback:** the same files on a DigitalOcean Droplet with 2 GB, also **$12 a month**. Use it if AWS does not approve the account in time. Only steps 1 to 3 differ. Choose the region nearest India on its creation page.
- Sarvam's charges are separate.

### Why not Vercel, Amplify or a container host

| | One server | Vercel | AWS Amplify | Render, Railway or Fly.io |
|---|---|---|---|---|
| Five-minute call (WebSocket) | Yes, tested to the full 300 s | Beta. Free plan stops every function at 300 s, so a full call has no margin | Not found in its docs | Yes on Render and Railway; Fly.io not checked |
| Worker that never sleeps | Yes | No: code runs per request | Not found in its docs | Yes, as a second paid service |
| Audio files on disk | Yes, API and worker share it | No lasting disk | Not found in its docs | **One disk belongs to one service.** Our worker writes the audio and our API reads it, so this needs new code |
| PostgreSQL | Included | Another service | Another service | Another service |
| Session cookie | One address, works | See below | See below | One address, works |
| HTTPS without a domain | DuckDNS and Let's Encrypt | Included | Included | Included |
| Cost a month | $12, or $0 with credit | $0 for screens, **plus the same server** | Not checked for screens, **plus the same server** | Render: about $20 (API $7, worker $7, database $6, disk $0.25 per GB). Railway: $5, more if usage passes $5 |

**Vercel or Amplify for the screens only** still needs the $12 server, because the API, worker, database and audio must live somewhere. It saves nothing and adds two problems:

1. **Two addresses.** `*.vercel.app` and our server count as different sites. A `SameSite=Lax` cookie is not sent between them. We would have to weaken the cookie, the origin check and the CSP, and browsers that block third-party cookies would still fail to log in.
2. **A proxy instead.** Vercel can forward `/api` to our server. Its docs do not say that this works for WebSockets, and every visitor would reach us from Vercel's addresses, which breaks our login limits. The new Amplify forwards only to paths inside its own app.

Our screens are about 120 KB of compressed code, so a separate global network would not be noticeable.

### HTTPS without buying a domain

| Option | Decision |
|---|---|
| **DuckDNS**, `something.duckdns.org` | **Use this.** Free. It is on the Public Suffix List, so browsers keep other people's DuckDNS sites away from our cookies |
| `1-2-3-4.sslip.io` | Backup if DuckDNS is down. Needs no account, but it is not on that list, so its sites share one weekly certificate limit and count as the "same site". Our origin check still protects us |
| Certificate for the bare IP address | Real since January 2026, but lasts six days, and Caddy calls its support experimental |

DuckDNS is a small free service. If it stops, our address stops. Whoever controls that account can redirect our site and webhooks, so protect the login it uses. For real customers, buy a domain.

## 2. How it fits together

```mermaid
flowchart LR
  V[Visitor's browser] -->|HTTPS 443| P
  S[Sarvam webhooks and lookup] -->|HTTPS 443| P
  subgraph Server
    P[Caddy proxy] --> A[API and screens]
    A --> D[(PostgreSQL)]
    W[Worker] --> D
    M[Migration, runs once and exits] --> D
    A --- F[(Recordings)]
    W --- F
  end
  A -->|live call| X[Sarvam]
  W -->|recordings, models| X
```

Only Caddy has open ports. The database has no route to the internet in either direction. Every part runs without root rights.

| File | Purpose |
|---|---|
| `Dockerfile` | Builds the screens and the API into one image, and Caddy into another |
| `deploy/compose.yaml` | The parts, their networks and limits |
| `deploy/Caddyfile` | HTTPS and forwarding |
| `deploy/create-app-role.sql` | Creates the app's database user, which is not a superuser |
| `deploy/release.sh` | Puts a commit live, after a backup. Also rolls back |
| `deploy/backup.sh`, `deploy/restore.sh` | Save and restore |
| `.github/workflows/check.yaml` | Checks every pull request. Never deploys and holds no secret |

## 3. First deploy

Allow two hours, and do it by **27 Dec**, so that a day is left for problems. **Owner** marks steps that need your accounts, keys or payment; nobody else should do them.

1. **Owner: AWS account.** Sign up at aws.amazon.com and turn on two-step login (MFA). Under **Billing → Budgets**, add a $5 alert.
2. **Owner: server.** In Lightsail choose **Create instance → Mumbai → Linux → OS only → Ubuntu 24.04 → $12 (2 GB)**. Then, in **Networking**:
   - Attach a **static IP**. It is free while attached.
   - Turn **IPv6 off**. Otherwise all IPv6 visitors can look like one address to the login limits.
   - Firewall: allow **HTTP 80** and **HTTPS 443** from anywhere. For **SSH 22**, allow only Lightsail's browser SSH and your own address. Delete everything else.
   - In **Snapshots**, turn on automatic snapshots. They are charged by size; check the price shown.
3. **Owner: name.** Sign in at duckdns.org, create a name and set its **current ip** to the static IP.
4. **Prepare the server.** Click **Connect using SSH**, then:
   ```sh
   sudo apt-get update && sudo apt-get upgrade --yes
   # Spare memory for building the screens
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   # Delete logs after 14 days
   sudo mkdir -p /etc/systemd/journald.conf.d
   printf '[Journal]\nStorage=persistent\nMaxRetentionSec=14day\nMaxFileSec=1day\nSystemMaxUse=1G\n' | sudo tee /etc/systemd/journald.conf.d/anueron.conf
   sudo systemctl restart systemd-journald
   # Must print: passwordauthentication no
   sudo sshd -T | grep '^passwordauthentication'
   ```
   Install Docker with the commands under "Install using the apt repository" at [docs.docker.com](https://docs.docker.com/engine/install/ubuntu/). Then run `sudo usermod -aG docker ubuntu`, `sudo reboot`, and connect again.
5. **Owner: code access.** While the repository is private, give the server a read-only key:
   ```sh
   ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_ed25519 && cat ~/.ssh/id_ed25519.pub
   ```
   Add the printed line in GitHub under **Settings → Deploy keys**, with write access **off**. Then:
   ```sh
   git clone git@github.com:Prkhr01dev/anueron.git ~/anueron && cd ~/anueron
   ```
6. **Owner: settings.** Make new keys for the live site; do not reuse the ones on your laptop (SECURITY S3). This fills in the generated ones without showing them:
   ```sh
   (umask 077 && cp .env.example .env)
   for name in POSTGRES_PASSWORD APP_DATABASE_PASSWORD VOICE_TOOL_TOKEN WHATSAPP_VERIFY_TOKEN; do
     sed -i "s|^$name=.*|$name=$(openssl rand -hex 32)|" .env; done
   for name in PHONE_ENCRYPTION_KEY PHONE_HASH_KEY; do
     sed -i "s|^$name=.*|$name=$(openssl rand -base64 32)|" .env; done
   nano .env
   ```
   In `nano`, fill in the rest from section 4. **Copy `PHONE_ENCRYPTION_KEY` and `PHONE_HASH_KEY` into your password manager.** Without them, a backup's phone numbers can never be read. Run these commands once only: changing the database passwords later in `.env` does not change them in the database.
7. **Go live.**
   ```sh
   deploy/release.sh origin/main
   echo "alias dc='docker compose --file ~/anueron/deploy/compose.yaml --env-file ~/anueron/.env'" >> ~/.bashrc
   source ~/.bashrc
   dc ps --all
   ```
   `migrate` should say `Exited (0)`; the others `Up`. Open `https://your-name.duckdns.org`. The certificate can take a minute.
8. **First account.**
   ```sh
   dc exec api python -m app.cli invite-owner --email you@example.com
   ```
   Open the printed link within 48 hours. Do not share it: it makes an owner.
9. **Daily backup.** Run `crontab -e` and add this line. It runs at 2:45 AM IST.
   ```text
   15 21 * * * $HOME/anueron/deploy/backup.sh >> $HOME/backup.log 2>&1
   ```
10. **Owner: Sarvam.** Do section 7, then the checks in section 9.

## 4. Settings

All live in `~/anueron/.env`, with mode 600. **Names only here; never paste a value into chat, a screenshot or an issue.** After a change, run `dc up --detach`. This restarts the API and worker and ends live calls.

| Group | Names |
|---|---|
| This server | `SITE_HOST` (name only, without `https://`), `POSTGRES_PASSWORD`, `APP_DATABASE_PASSWORD`; `RELEASE` is filled in by the script |
| Phone number protection | `PHONE_ENCRYPTION_KEY`, `PHONE_HASH_KEY` |
| Sarvam | `SARVAM_API_KEY`, `SARVAM_AGENTS_API_KEY`, `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`, `SARVAM_AGENT_ID`, `SARVAM_AGENT_VERSION`, `SARVAM_WEBHOOK_SECRET`, `VOICE_TOOL_TOKEN`. **The worker does not start without the first five** |
| WhatsApp, optional | `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `MESSAGES_ENABLED` |
| Safety | `CALLS_ENABLED`, `SPEND_CAP_PAISE`, and the setting that declares our phone number, which stays `false` |
| Sign-up | `SIGN_UP_ENABLED`, `DAILY_SPEND_CAP_PAISE`, `BUSINESS_SPEND_CAP_PAISE`. **Sign-up does not start without both caps** |
| Leave empty | `DATABASE_URL`, `APP_ORIGIN`, `DATA_DIR`: `compose.yaml` sets them |

**Open sign-up safely:**

1. Set all three caps first. `SPEND_CAP_PAISE` limits the whole site, `DAILY_SPEND_CAP_PAISE` the whole site in a day, and `BUSINESS_SPEND_CAP_PAISE` one business. The first should be what you can afford to lose completely.
2. Set `SIGN_UP_ENABLED=true` and run `dc up --detach`.
3. Test with a second business: it must see none of the first one's data.
4. Keep Sarvam's prepaid balance low. Our caps count only what our server starts. Sarvam bills incoming phone calls itself.

## 5. New version, migration and rollback

```sh
cd ~/anueron && git fetch && deploy/release.sh origin/main
```

The script saves a backup, builds, runs the migration once, then starts the new version. If the build fails, the old version keeps running. If the migration fails, the new API and worker do not start: read `dc logs migrate`, then roll back. Expect less than a minute offline. Live calls end, so check that nobody is on one.

**Roll back.** `docker images anueron-app` lists earlier commits.

- **No new migration in between:** `deploy/release.sh <earlier commit>`.
- **With a new migration:** the old code cannot use the new database, so restore the backup that the release made. **Anything saved since then is lost.**
  ```sh
  git checkout <earlier commit>
  sed -i "s/^RELEASE=.*/RELEASE=$(git rev-parse --short=12 HEAD)/" .env
  deploy/restore.sh ~/anueron-backups/<name>
  ```

Migrations are not undone with `downgrade` on the live site, because that deletes data. Each build uses disk space; when `df -h` passes 80%, run `docker image prune --all` and `docker builder prune`.

## 6. Backup, restore and logs

- `deploy/backup.sh` writes the database and recordings to `~/anueron-backups` and keeps 7 days. They hold names and voices, so never commit or email them.
- A backup on the same server does not survive losing the server. Keep Lightsail snapshots on, and before the demo download one copy to an encrypted laptop.
- `deploy/restore.sh ~/anueron-backups/<name>` replaces everything with that backup. **Practise once before launch**, while there is only test data.
- After a privacy deletion, that person's data stays in backups for up to 7 days, and in snapshots for as long as Lightsail keeps them. Delete those by hand if it must go at once.

| To see | Command |
|---|---|
| What is running | `dc ps --all` |
| Problems in the last hour | `dc logs --since 1h api worker \| grep -E 'ERROR\|failed'` |
| Follow live | `dc logs --follow api worker` |
| HTTPS problems | `dc logs proxy` |
| One request | `dc logs api \| grep <request id from the error message>` |

Logs hold IDs, not names, numbers or web addresses with tickets. They are deleted after 14 days.

## 7. Tell Sarvam and Meta the address

Replace `HOST` with your name. Every address starts with `https://HOST/api/v1`.

| Where | Address | Notes |
|---|---|---|
| Sarvam **Settings → Webhooks** | `/webhooks/sarvam/calls` | A new webhook shows its signing secret **once**: put it in `SARVAM_WEBHOOK_SECRET`. Choose this saved webhook in the inbound line. A typed URL is not signed, so we refuse it |
| Sarvam agent, lookup tool | `/voice/products/lookup` | Bearer token from Sarvam's **Secrets**, equal to `VOICE_TOOL_TOKEN` |
| Sarvam agent, `on_start` | `/voice/on-start` | Same token |
| Meta webhook, if WhatsApp is used | `/webhooks/whatsapp` | Verify token equal to `WHATSAPP_VERIFY_TOKEN` |

After changing the agent, **commit a new version in Sarvam**, set `SARVAM_AGENT_VERSION` to it and run `dc up --detach`. If the address ever changes, repeat this section and set `SITE_HOST`.

## 8. Kill switch

| To stop | Do | Effect |
|---|---|---|
| Browser and outgoing calls | `CALLS_ENABLED=false` in `.env`, then `dc up --detach` | Live calls end; none can start |
| Incoming phone calls | **Pause the inbound line in Sarvam** | Our switch cannot do this: Sarvam answers without us |
| WhatsApp | `MESSAGES_ENABLED=false`, then `dc up --detach` | Previews only |
| New sign-ups | `SIGN_UP_ENABLED=false`, then `dc up --detach` | Existing accounts still work |
| The whole site | `dc stop proxy` | Offline; data stays |

## 9. Security checklist

Do this before sharing the link. "Built in" means that the files here do it.

| Rule | How it is met | Check |
|---|---|---|
| S1, S4 Secrets only in `.env` | Built in: the image build can read only the files listed in `.dockerignore` | `ls -l .env` shows `-rw-------` |
| S2 Full-history scan | Hooks and the check workflow | `gitleaks git --redact .` finds nothing |
| S3 Separate live keys | **Owner** | New Sarvam keys for this server |
| S5 Leaked key | **Owner** | Section 10 |
| S6, S7 Sarvam key stays on the server | Built in; restricted proxy | Search `dist/` as section 13 of SECURITY says |
| P1 Locked installs, no scripts | Built in: `uv sync --locked`, `npm ci --ignore-scripts` | Check workflow is green |
| P2 Dependency audits | Check workflow | Same |
| P3 Not root, only 80 and 443, SSH keys | Built in, plus step 2 | From your laptop, `nc -vz HOST 5432` and `nc -vz HOST 8000` must fail |
| P4 Pinned actions, read-only token | Built in | |
| P5 No API docs or debug mode | Built in | `https://HOST/openapi.json` gives 404 |
| D2 HTTPS; database is private | Built in | `http://HOST` moves to `https://` |
| D6 Sarvam retention | **Owner** | 1 month for Voice Agents, 1 day for models; public signed URLs off |
| B3 Spend caps | **Owner**: section 4 | A call over the cap is refused |
| Release check: private window | **Owner** | Private pages and recordings give 401 or 404 |
| Release check: consent | **Owner** | Every contact has consent; demo clips have their own |
| Release check: attack tests | Backend tests | Check workflow is green |
| Release check: kill switch | **Owner**: try section 8 once | `CALLS_ENABLED=false` after the last demo call |

## 10. When something goes wrong

**Site is down.** Run `dc ps --all`, then `dc logs --tail 50` for the part that is not `Up`. A part that stops is restarted by itself. If a release caused it, roll back.

**Data or a key may have leaked.** Follow this order:

1. **Stop:** `dc stop proxy`, and pause the inbound line in Sarvam.
2. **Revoke** the key where it was made (Sarvam, Meta, GitHub), then make a new one. For a leaked server login, delete the key in Lightsail too.
3. **Keep the evidence:** `dc logs > ~/incident.log`, and take a Lightsail snapshot. Do not delete anything yet.
4. **Sign everyone out:** `dc exec db psql -U postgres anueron -c 'DELETE FROM sessions'`.
5. **Check** usage in Sarvam's dashboard, and what data was reachable, whose and for how long.
6. **Tell** the people affected, and check the legal duty to report (SECURITY, section 14).
7. **Fix** it with a test, deploy, then `dc up --detach`.

If `PHONE_ENCRYPTION_KEY` leaks, changing it makes saved numbers unreadable. There is no tool for changing it yet: keep the site offline and ask for one.

## 11. After the hackathon

Submit by 8 PM IST on 29 Dec, and change nothing on the server after that. When judging ends: download what you need, delete the instance, its snapshots **and the static IP** (an unattached one is charged), remove the Sarvam webhook, and revoke the live keys.

## 12. What was tested

On 25 Dec 2026, on an Apple Silicon Mac with Docker 29.8, with test keys and Sarvam's hosts blocked:

- **Works:** both images build; the migration runs once and the API waits for it; security headers; `HttpOnly`, `Secure`, `SameSite=Lax` cookie; another site's request and WebSocket get 403; a WebSocket call to a fake Sarvam stayed open for the full 300 seconds; a forged `X-Forwarded-For` does not avoid the login limit; no part runs as root; the database has no port and no internet access; failed requests leave no address or cookie in Caddy's log; a release, a backup, a restore after damage, and a rollback without a migration.
- **Not tested:** Lightsail, DuckDNS, a real Let's Encrypt certificate, an Intel server, the 14-day log setting, visitors' real addresses reaching the login limits, building with 2 GB of memory, the check workflow on GitHub, webhooks or calls from the real Sarvam, and rollback across a migration.
- `/api/v1/health` comes from another branch. **Until it is merged, the API never becomes healthy and Caddy does not start.** For the test, an open port was checked instead.

## Sources

[Lightsail prices](https://aws.amazon.com/lightsail/pricing/) · [Lightsail billing and credit](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-frequently-asked-questions-faq-billing-and-account-management.html) · [AWS free plan](https://aws.amazon.com/free/) · [DigitalOcean prices](https://www.digitalocean.com/pricing/droplets) · [Vercel limits](https://vercel.com/docs/functions/limitations) · [Vercel WebSockets](https://vercel.com/docs/functions/websockets) · [Vercel rewrites](https://vercel.com/docs/routing/rewrites) · [Amplify rewrites](https://docs.aws.amazon.com/amplify/latest/userguide/redirects.html) · [Render prices](https://render.com/pricing) · [Render disks](https://render.com/docs/disks) · [Railway volumes](https://docs.railway.com/volumes/reference) · [Railway plans](https://docs.railway.com/pricing/plans) · [Fly.io volumes](https://fly.io/docs/volumes/overview/) · [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat) · [Let's Encrypt limits](https://letsencrypt.org/docs/rate-limits/) · [IP certificates](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability) · [Caddy TLS](https://caddyserver.com/docs/caddyfile/directives/tls) · [Sarvam webhooks](https://docs.sarvam.ai/voice-agents/settings/webhooks)
