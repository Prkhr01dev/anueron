# Anueron: Deployment

How the live site runs, how to put it up the first time, and what to do when something breaks. Rules are in [SECURITY.md](SECURITY.md). Lightsail prices were read on **26 Dec 2026**, other prices and limits a day earlier, in US dollars, before tax.

**Status: the app is live since 26 Dec 2026 at https://anueron-app.amplify.app, on the server described here. It has answered real phone calls since 27 Dec.** Every pull request runs these scripts on a throwaway Intel server. [Section 12](#12-what-was-tested) lists what only the real one can prove. The landing page is separate: it is static and runs on AWS Amplify.

## 1. The choice

**One small server: AWS Lightsail, Mumbai, Ubuntu 24.04, 2 GB memory, $12 a month.** Docker Compose runs four parts on it. The free name comes from DuckDNS and the free HTTPS certificate from Let's Encrypt.

- **Size:** 2 vCPUs, 60 GB disk and 1.5 TB of traffic (`small_3_1`). The app uses models over the network and runs none itself, so it needs little. 1 GB ($7) is too small to build a release beside a running site; 4 GB ($24) is there if 2 GB proves short: make a snapshot, start a larger server from it and move the static IP.
- **Cost:** $12 plus 18% GST: **about $14.20 a month**. Daily snapshots are optional and add about $0.30 to $1 before tax ($0.05 per GB). The static IP is free while attached. DuckDNS and Let's Encrypt cost nothing.
- **Free credit:** AWS lists Lightsail among the services that credit pays for on its free plan. On that plan nothing is charged to a card: **the account closes, with this server in it, after 6 months or when the credit ends**, whichever is first. See what is left, and the end date:
  ```sh
  aws freetier get-account-plan-state --profile anueron --region us-east-1
  ```
- **Fallback:** a DigitalOcean Droplet with 2 GB, also $12 a month. `create-server.sh` and `setup-server.sh` are for Lightsail; the rest is the same.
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

**What we do since 26 Dec: a clean address on Amplify, in front of the one server.** `front/` is a small Node program on Amplify's free plan. It passes each request on to the server and keeps nothing, so the visitor sees only `anueron-app.amplify.app`. The server is still needed for everything else. How the two problems below are solved:

- **One address for cookies:** the browser talks to Amplify only. `PUBLIC_ORIGIN` in `.env` names that address, and the server sends pages opened at its own name there.
- **Live calls:** Amplify refuses WebSockets, so the page opens a live call at the server itself (`CALL_ORIGIN`). A one-time ticket admits it, not a cookie, and the CSP names this one other address.
- **Login limits:** Amazon's edge writes the visitor's address and overwrites a faked one. The program sends it on with `FRONT_SECRET`. Caddy believes an address only next to that secret, which is stored in `.env` and as an Amplify secret.
- **No mixed-up answers:** the API marks its answers `no-store`, so the edge keeps none of them.

To put a change of `front/` live: `cd front && aws amplifygen3 deploy --env production --profile anueron --region ap-south-1`. To change the secret, set it in both places, then deploy and run `dc up --detach`.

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
| `deploy/create-server.sh` | Creates the server in Lightsail. Costs money |
| `deploy/setup-server.sh` | Prepares the new server: SSH, Docker, spare memory, logs |
| `deploy/create-env.sh` | Makes `.env` with new random keys, without showing them |
| `deploy/release.sh` | Puts a commit live, after a backup. Also rolls back |
| `deploy/backup.sh`, `deploy/restore.sh` | Save and restore |
| `deploy/try-server.sh` | Tries all of this in the check workflow. Never on the live server |
| `.github/workflows/check.yaml` | Checks every pull request. Never deploys and holds no secret |

## 3. Launch day

Allow two hours. **Owner** steps need your accounts, keys or password, and nobody else does them. **Operator** steps are commands that whoever helps you may run; none of them shows a secret. Run every step from the top folder of the repository. Calls, WhatsApp messages and sign-up stay off throughout.

| # | Who | Step | Where |
|---|---|---|---|
| 1 | Owner | Say yes to the cost, and make an SSH key | Your computer |
| 2 | Operator | Create the server | Your computer |
| 3 | Owner | Point the free name at it | duckdns.org |
| 4 | Operator | Connect, get the code, make the settings file | Server |
| 5 | Owner | Fill in the live keys | Server |
| 6 | Operator | Go live and check from outside | Both |
| 7 | Owner | Open the first owner account | Server, browser |
| 8 | Operator | First backup and the daily one | Server |
| 9 | Both | Second business, then a practice restore | Server, browser |
| 10 | Owner | Connect Sarvam and set its retention | Sarvam |
| 11 | Both | Security checklist, then share the link | Section 9 |

**1. Owner: yes and an SSH key.** Lightsail takes RSA keys only. Choose a passphrase when asked.

```sh
ssh-keygen -t rsa -b 4096 -f ~/.ssh/anueron_live
ssh-add ~/.ssh/anueron_live
```

*Worked if* `ssh-add -l` lists the key. The file without `.pub` never leaves your computer.

**2. Operator: create the server.** This starts the monthly charge. The script shows the price and waits for the word `CREATE`.

```sh
deploy/create-server.sh ~/.ssh/anueron_live.pub
```

It makes one server, attaches a static IP, turns IPv6 off, and opens only 80 and 443 to everyone and 22 to your address and Lightsail's browser window. The server then installs Docker, allows SSH keys only, adds spare memory, keeps logs for 14 days and restarts (`deploy/setup-server.sh`).

*Worked if* it prints an address, and this lists only 22, 80 and 443:

```sh
aws lightsail get-instance-port-states --instance-name anueron-server --profile anueron --region ap-south-1 \
  --query 'portStates[?state==`open`].[fromPort,cidrs,cidrListAliases]' --output json
```

If it stops half way, look in the Lightsail console before you run it again: a server that exists is charged.

**3. Owner: the name.** Sign in at duckdns.org, create a name and set its **current ip** to the address from step 2. Turn on two-step login for the account you sign in with.

*Worked if* `dig +short your-name.duckdns.org` prints that address. Do not go on before it does, or the certificate will fail.

**4. Operator: connect and prepare.** Wait 5 minutes after step 2. The first command saves the server's identity as AWS knows it, so nobody can pretend to be the server.

```sh
HOST=your-name.duckdns.org
aws lightsail get-instance-access-details --instance-name anueron-server --profile anueron --region ap-south-1 \
  --query 'accessDetails.hostKeys[].[algorithm,publicKey]' --output text | sed "s/^/$HOST /" >> ~/.ssh/known_hosts
ssh ubuntu@$HOST
```

On the server:

```sh
ls /var/lib/anueron-ready && docker version --format '{{.Server.Version}}' && docker compose version
sudo sshd -T | grep '^passwordauthentication'    # must print: no
git clone https://github.com/Prkhr01dev/anueron.git ~/anueron && cd ~/anueron
deploy/create-env.sh your-name.duckdns.org
echo "alias dc='docker compose --file ~/anueron/deploy/compose.yaml --env-file ~/anueron/.env'" >> ~/.bashrc
```

*Worked if* the first line shows versions and the last script says `Made .env`. If `anueron-ready` is missing, read `/var/log/cloud-init-output.log`.

The repository is public, so the server needs no key to read it, and a stolen server cannot change our code. Only if the repository becomes private: run `ssh-keygen -t ed25519` on the server, add the `.pub` line in GitHub under **Settings → Deploy keys** with write access **off**, and change the address with `git remote set-url origin git@github.com:Prkhr01dev/anueron.git`.

**5. Owner: live keys.** Make **new** keys in Sarvam for this server; do not reuse the ones on your laptop (SECURITY S3). Connect to the server yourself, then:

```sh
nano ~/anueron/.env
```

Fill in the five Sarvam values, `SARVAM_AGENT_VERSION` and the spending caps (section 4). **Copy `PHONE_ENCRYPTION_KEY` and `PHONE_HASH_KEY` into your password manager**: without them, a backup's phone numbers can never be read. Leave the other filled-in values alone. Never paste any of them into chat.

*Worked if* this prints only names that you mean to leave empty. It never prints a value:

```sh
grep -E '^[A-Z_]+=$' ~/anueron/.env
```

**6. Operator: go live.** On the server. The first build takes several minutes.

```sh
cd ~/anueron && deploy/release.sh origin/main
source ~/.bashrc && dc ps --all
```

*Worked if* `migrate` says `Exited (0)` and the other four say `Up`. Then, from your computer:

```sh
curl -s https://$HOST/api/v1/health                                 # {"status":"ok"}
curl -s -o /dev/null -w '%{http_code}\n' https://$HOST/openapi.json  # 404
nc -vz -w 5 $HOST 5432; nc -vz -w 5 $HOST 8000                      # both must fail
```

The certificate can take a minute. If it does not come, read `dc logs proxy`.

**7. Owner: first account.** Run this yourself, because the link it prints makes an owner:

```sh
dc exec api python -m app.cli invite-owner --email you@example.com --business "Your shop's name"
```

Open the link within 48 hours and set a password. *Worked if* you see the empty dashboard, and `dc exec api python -m app.cli businesses` lists one business.

**8. Operator: backups.** The second line repeats it daily at 2:45 AM IST.

```sh
~/anueron/deploy/backup.sh
(crontab -l 2> /dev/null; echo '15 21 * * * $HOME/anueron/deploy/backup.sh >> $HOME/backup.log 2>&1') | crontab -
```

*Worked if* it prints `Saved` and a folder name. Keep that name for step 9. The next day, `cat ~/backup.log` shows another.

These backups are on the server itself, so they are lost with it. **Owner: decide about daily snapshots**, which cost extra (section 1). To turn them on, for 3:30 AM IST:

```sh
aws lightsail enable-add-on --resource-name anueron-server --profile anueron --region ap-south-1 \
  --add-on-request 'addOnType=AutoSnapshot,autoSnapshotAddOnRequest={snapshotTimeOfDay=22:00}'
```

**9. Both: second business and practice restore.** Do this before there is real data.

```sh
dc exec api python -m app.cli invite-owner --email second@example.com --business "Test two"
```

The owner opens that link in a private window and adds a product. *Worked if* neither business sees the other's products, people or calls. Now go back to the backup from step 8:

```sh
~/anueron/deploy/restore.sh ~/anueron-backups/<name from step 8>
dc exec api python -m app.cli businesses
```

*Worked if* only the first business is left, the site opens, and you are still signed in.

**10. Owner: Sarvam.** First set its **retention**: 1 month for Voice Agents, 1 day for Model APIs, public signed URLs off. It does not apply to calls that already exist. Then do section 7. *Worked if* `dc ps worker` says `Up` and not `Restarting`.

**11. Both: checklist.** Do section 9. Only then share the link, and add it to the landing page. Turning calls on is a separate decision of the owner: set the caps and `CALLS_ENABLED=true`, make one browser call, and check its cost.

**If launch fails,** nothing public depends on this server yet. `dc stop proxy` takes the site offline. To stop paying, follow section 11.

## 4. Settings

All live in `~/anueron/.env`, with mode 600. **Names only here; never paste a value into chat, a screenshot or an issue.** Do not change the two database passwords later: `.env` does not change them in the database. After a change, run `dc up --detach`. This restarts the API and worker and ends live calls.

| Group | Names |
|---|---|
| This server | `SITE_HOST` (name only, without `https://`), `POSTGRES_PASSWORD`, `APP_DATABASE_PASSWORD`; `RELEASE` is filled in by the script |
| Phone number protection | `PHONE_ENCRYPTION_KEY`, `PHONE_HASH_KEY` |
| Sarvam | `SARVAM_API_KEY`, `SARVAM_AGENTS_API_KEY`, `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`, `SARVAM_AGENT_ID`, `SARVAM_AGENT_VERSION`, `SARVAM_WEBHOOK_SECRET`, `VOICE_TOOL_TOKEN`. **The worker does not start without the first five** |
| Phone calls, optional | `SARVAM_CONNECTION_ID`, `SARVAM_PHONE_NUMBER`, `OUTBOUND_NUMBER_DECLARED`, which stays `false` without the telecom provider's written word |
| WhatsApp, optional | `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `MESSAGES_ENABLED` |
| Safety | `CALLS_ENABLED`, `SPEND_CAP_PAISE` |
| Models | `CHAT_MODEL`, `DECISION_MODEL`, `EMBEDDING_MODEL`, `EVIDENCE_THRESHOLD`: keep the values from `.env.example` |
| Deletion after 45 days | `PURGE_ENABLED`. Turn it on once a restore has been practised; nothing brings the data back |
| Demo | `DEMO_BUSINESS_ID`, from `python -m app.cli businesses`, and `DEMO_KEY`, from `openssl rand -hex 32`. Without both there is no demo |
| Sign-up | `SIGN_UP_ENABLED`, `DAILY_SPEND_CAP_PAISE`, `BUSINESS_SPEND_CAP_PAISE`. **Sign-up does not start without both caps** |
| Leave empty | `DATABASE_URL`, `APP_ORIGIN`, `DATA_DIR`: `compose.yaml` sets them |

**Open sign-up safely:**

1. Set all three caps first. `SPEND_CAP_PAISE` limits the whole site, `DAILY_SPEND_CAP_PAISE` the whole site in a day, and `BUSINESS_SPEND_CAP_PAISE` one business. The first should be what you can afford to lose completely.
2. Set `SIGN_UP_ENABLED=true` and run `dc up --detach`.
3. Sign up as a second business: it must see none of the first one's data, and `python -m app.cli businesses` must say that it may not reach people and is `free`: 3 browser calls of up to 2 minutes each. `python -m app.cli set-plan --business-id ID --plan full` lifts that. `set-spend-cap --business-id ID --rupees 100` keeps the plan but counts rupees instead of calls, including what was already spent. The caps in `.env` still apply.
4. Set `CONTACT_EMAIL` to the address that people may write to for a paid plan. Everyone can see it.
5. Keep Sarvam's prepaid balance low. Our caps count only what our server starts. Sarvam bills incoming phone calls itself.

**Open the demo to chosen people:**

1. Find the ID of the business that made the test calls with `python -m app.cli businesses`, set `DEMO_BUSINESS_ID` and `DEMO_KEY` and run `dc up --detach`.
2. As its owner, open a finished call, listen to all of it, and share it under **Public demo**. The person must have agreed to exactly that. Calls without a contact, or in which an address may have been said, cannot be shared.
3. Open `/demo#token=` with the key behind it, in a private window, and play each clip. Send that link only to the people who may see it: they can pass it on.

To end every link, set a new `DEMO_KEY`. To close the demo, empty it. Then run `dc up --detach`.

**Someone forgot their password.** The app sends no email, so they ask you. First make sure it is really them, for example by calling a number you already know: whoever has the link can open the account. Then:

```sh
dc exec api python -m app.cli reset-password person@example.com
```

Send the printed link only to them. It works once, within 1 hour, and a newer one replaces it. Setting the password signs them out everywhere else. Never ask for a password or set one for them.

## 5. New version, migration and rollback

```sh
cd ~/anueron && git fetch && deploy/release.sh origin/main
```

The script saves a backup, even when the site is down, then builds, runs the migration once, then starts the new version. If the build fails, the old version keeps running. If the backup fails, nothing changes. If the migration fails, the new API and worker do not start: read `dc logs migrate`, then roll back. Expect less than a minute offline. Live calls end, so check that nobody is on one.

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
- A backup on the same server does not survive losing the server. Turn on Lightsail snapshots (section 3, step 8), or download copies often. Before the demo, download one copy to an encrypted laptop.
- `deploy/restore.sh ~/anueron-backups/<name>` replaces everything with that backup. Step 9 of section 3 practises it.
- **After a restore, before turning on calls or messages:** opt-outs and privacy deletions made since that backup are undone. Enter them again. Calls and messages that were waiting are marked as failed, so nobody is contacted twice.
- **The whole server is lost:** if snapshots were on, in Lightsail, open **Snapshots**, create a new server from the newest one with the same size and IPv4 only, set its firewall as in step 2, and move the static IP to it. The name keeps working.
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
| Sarvam agent, `on_start` | `/voice/on-start` | Same token. Body: `user_identifier`, filled with **User Identifier** from the `@` list |
| Meta webhook, if WhatsApp is used | `/webhooks/whatsapp` | Verify token equal to `WHATSAPP_VERIFY_TOKEN` |

After changing the agent, **commit a new version in Sarvam**, set `SARVAM_AGENT_VERSION` to it and run `dc up --detach`. If the address ever changes, repeat this section and set `SITE_HOST`.

### How the agent talks and sounds

The opening line is ours and changes with a deployment. **The instructions and the voice live only in Sarvam's agent.** Its API accepts a first message, a starting language, a starting state and variables for a call, and nothing about the voice ([OpenAPI](https://docs.sarvam.ai/openapi/voice-agents.json), `OutboundAppOverrides`; [Web SDK](https://docs.sarvam.ai/voice-agents/deploy/sdks/web)). The list of goods and the rules in `goods` and `call_manners` go with every call, so they need only a deployment and nothing in Sarvam. A new `backend/prompts/voice_agent.v5.md` has no effect until these steps are done:

1. **Instruction** tab: replace the whole instructions with `backend/prompts/voice_agent.v5.md`. Its five `{{names}}` must become the variables `goal`, `questions`, `hand_over_when`, `hand_over_how` and `languages`. All of them must exist in the committed version: Sarvam refuses an outgoing call with 422 if we send one that it does not know, although a browser call still works (29 Dec); type `@` to insert one if it is not recognised. Leave the greeting as the variable `opening` alone.
2. **Settings, Speaking:** the values below. Play each voice with your own opening line before you choose. **We have not heard them.**
3. **Settings:** the other values below.
4. **Commit agent** in the version menu, and note the new number.
5. Set `SARVAM_AGENT_VERSION` to it, locally and on the server, and restart the API **and** the worker.
6. Make one browser call. Check that the notice is spoken, that you can interrupt, and that "no" ends the call.

| Setting ([voice](https://docs.sarvam.ai/voice-agents/build/voice-language), [conversation](https://docs.sarvam.ai/voice-agents/build/conversation-settings)) | Start with | Why |
|---|---|---|
| Model | Bulbul V4 | Sarvam ended V3 for voice agents on 30 Nov 2026 |
| Voice | Shubh, Hindi customer care (`shubh_hi_customer` in the API) | Sarvam's first male pick for Hindi sales calls. The model sometimes speaks of itself as a man, so a male voice fits |
| Second choice | Aparna, Hindi customer care (`aparna_hi_customer`) | Sarvam's first pick for Hindi customer care. Listen for "सकता हूँ" |
| Speaking speed, pitch, volume | 1.0, 0, 1.0 | Sarvam's own start for conversation. Change one at a time |
| Let callers interrupt | On | Otherwise it talks over people |
| Sound sensitivity | Medium, then High if it does not notice an interruption | High also reacts to noise |
| Eagerness to respond | Patient | On 27 Dec it spoke three times within four seconds while the caller was still listing goods. Try Normal again if the pauses get long |
| Advanced, Important words | The names of the most asked products, one at a time | Speech recognition wrote another word for a product. They belong to the agent, so all businesses share them |
| Detect when the caller stops talking | On | Fewer early answers |
| Switch language during call | On, with Hindi and English allowed | |
| Output numbers in Indic | On | "paanch sau", not "five hundred" |
| Model temperature | 0.3 | The default, and what we measured with |
| Background sound | No sound | |
| Nudge quiet callers | After 8 s: "हेलो, आवाज़ आ रही है?" and after 8 more: "लगता है आवाज़ नहीं आ रही। बाद में बात करते हैं, नमस्ते!" | |
| Hang up after unanswered nudges | On | |
| Max call length | 3 minutes | Our highest cost assumes it |

The names in Sarvam's agent settings may differ from the API's. Do not use voice cloning (SECURITY C8).

**Names that are said wrongly:** write the business name in the playbook as it sounds, in Hindi letters, as Sarvam advises. For other words, upload a pronunciation dictionary under Speaking, such as `{"pronunciations": {"Hindi": {"Roshni Fabrics": "रोशनी फ़ैब्रिक्स"}}}`. It belongs to the agent, so all businesses share it, and it cannot be sent with a call.

### Letting a caller reach a person

Only for calls people make to us, on a number rented from Sarvam or connected through Vobiz, Plivo, Exotel or SIP ([Sarvam's page](https://docs.sarvam.ai/voice-agents/build/tools/call-transfer)). Without these steps the agent promises a call back.

1. **Variables** tab: add `hand_over_how` with the text of `backend/prompts/hand_over_callback.v1.md` as its default, and `manager_phone` with an empty default. **Turn off sending `manager_phone` to the model** (SECURITY M6). Fill both from the answer of `on_start`.
2. **Settings, In Call Actions:** turn on **Call forwarding**, type **Phone number**, value from the variable `manager_phone`.
3. **Instruction** tab: version 5 of the instructions names `call_transfer`. Type `@` to insert the tool there.
4. Commit, set `SARVAM_AGENT_VERSION` and restart, as above.
5. In Anueron, an owner sets the manager's number for the phone line. It must be a phone that a person answers.
6. Test with a real call, once with the manager answering and once not. The browser cannot test a transfer. **We have not done this yet**, and do not know whether the part after the transfer is billed or has a time limit.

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
| P3 Not root, only 80 and 443, SSH keys | Built in, plus step 2 of section 3 | From your laptop, `nc -vz HOST 5432` and `nc -vz HOST 8000` must fail |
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
2. **Revoke** the key where it was made (Sarvam, Meta, GitHub), then make a new one. For a leaked server login, replace the key in `~/.ssh/authorized_keys` too.
3. **Keep the evidence:** `dc logs > ~/incident.log`, and take a Lightsail snapshot. Do not delete anything yet.
4. **Sign everyone out:** `dc exec db psql -U postgres anueron -c 'DELETE FROM sessions'`.
5. **Check** usage in Sarvam's dashboard, and what data was reachable, whose and for how long.
6. **Tell** the people affected, and check the legal duty to report (SECURITY, section 14).
7. **Fix** it with a test, deploy, then `dc up --detach`.

If `PHONE_ENCRYPTION_KEY` leaks, changing it makes saved numbers unreadable. There is no tool for changing it yet: keep the site offline and ask for one.

## 11. After the hackathon

Submit by 8 PM IST on 29 Dec, and change nothing on the server after that. When judging ends: download what you need, remove the Sarvam webhook, revoke the live keys, and delete the server, its snapshots **and the static IP**, because an unattached one is charged. **This deletes everything:**

```sh
aws lightsail delete-instance --instance-name anueron-server --force-delete-add-ons --profile anueron --region ap-south-1
aws lightsail release-static-ip --static-ip-name anueron-ip --profile anueron --region ap-south-1
```

Then look at **Snapshots** in Lightsail and delete any that remain.

## 12. What was tested

**On every pull request**, on an Intel Ubuntu 24.04 machine with test keys and no way out to the internet (`deploy/try-server.sh`): both images build; the 14 migrations run with a login that may not create roles; health, screens, the move to HTTPS and no API docs; the database has no open port; a WebSocket from another site is refused; the worker starts; an Excel file is read and one over 2 MB is refused; two businesses do not see each other's people; a backup and a restore with a recording; a release while the site is down makes a backup first; a forged `X-Forwarded-For` does not avoid the login limit.

**By hand on 25 Dec 2026**, on an Apple Silicon Mac: a WebSocket call to a fake Sarvam stayed open for the full 300 seconds, no part runs as root, and failed requests leave no address or cookie in Caddy's log.

**On the real Lightsail server, 26 Dec 2026:** creating it showed two faults, now fixed: Lightsail refuses one name for the key, server and static IP, and Ubuntu starts SSH through its socket, so `setup-server.sh` stopped there. Neither fixed script has been run from start to finish on a new server.

**Not tested:** DuckDNS, a real Let's Encrypt certificate, the 14-day log setting, building with 2 GB of memory, webhooks or calls from the real Sarvam, and a rollback across a migration.

## Sources

[Lightsail prices](https://aws.amazon.com/lightsail/pricing/) · [Lightsail billing and credit](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-frequently-asked-questions-faq-billing-and-account-management.html) · [AWS free plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html) · [Credit and Lightsail](https://aws.amazon.com/free/compute/) · [GST in India](https://aws.amazon.com/tax-help/india/) · [DigitalOcean prices](https://www.digitalocean.com/pricing/droplets) · [Vercel limits](https://vercel.com/docs/functions/limitations) · [Vercel WebSockets](https://vercel.com/docs/functions/websockets) · [Vercel rewrites](https://vercel.com/docs/routing/rewrites) · [Amplify rewrites](https://docs.aws.amazon.com/amplify/latest/userguide/redirects.html) · [Render prices](https://render.com/pricing) · [Render disks](https://render.com/docs/disks) · [Railway volumes](https://docs.railway.com/volumes/reference) · [Railway plans](https://docs.railway.com/pricing/plans) · [Fly.io volumes](https://fly.io/docs/volumes/overview/) · [Public Suffix List](https://publicsuffix.org/list/public_suffix_list.dat) · [Let's Encrypt limits](https://letsencrypt.org/docs/rate-limits/) · [IP certificates](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability) · [Caddy TLS](https://caddyserver.com/docs/caddyfile/directives/tls) · [Sarvam webhooks](https://docs.sarvam.ai/voice-agents/settings/webhooks)
