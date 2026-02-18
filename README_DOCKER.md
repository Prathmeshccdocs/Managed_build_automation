# 🐳 Managed CC Build - Docker Quick Start

Client onboarding automation system deployed with Docker + Ngrok.

---

## ⚡ Quick Deploy (3 Steps)

### 1️⃣ Configure Environment

```bash
# Copy environment template
cp env.docker.example .env

# Edit with your credentials
nano .env
```

### 2️⃣ Start Services

```bash
# Make script executable
chmod +x docker-start.sh

# Start everything
./docker-start.sh
```

### 3️⃣ Get Your Webhook URL

The script will display your public webhook URLs:

```
Main Form: https://unrotary-cutcha-bari.ngrok-free.dev/webhooks/ghl/form
Onboarding: https://unrotary-cutcha-bari.ngrok-free.dev/webhooks/ghl/onboarding-form
```

**Configure these URLs in your GoHighLevel forms!**

---

## 📊 Access Points

| Service | URL | Purpose |
|---------|-----|---------|
| FastAPI App | http://localhost:8000 | Main application |
| Health Check | http://localhost:8000/healthz | Status endpoint |
| OAuth Status | http://localhost:8000/oauth/status | ClickUp OAuth |
| Ngrok Dashboard | http://localhost:4040 | Inspect webhooks |

---

## 📝 View Logs

```bash
# All logs (live)
docker-compose logs -f

# Just the app
docker-compose logs -f app

# Last 100 lines
docker-compose logs --tail=100
```

---

## 🛑 Stop Services

```bash
docker-compose down
```

---

## 🔄 Restart After Code Changes

```bash
# Rebuild and restart
docker-compose up --build -d

# Or just restart (if no code changes)
docker-compose restart
```

---

## 📂 Important Files

```
.
├── Dockerfile                 # App container definition
├── docker-compose.yml         # Service orchestration
├── docker-start.sh           # Startup script
├── .env                      # Your configuration (DO NOT COMMIT!)
├── managed-cc-build-service.json  # Google service account
├── token.json                # Gmail OAuth tokens
└── template.json             # ClickUp template
```

---

## 🔍 Troubleshooting

### Services won't start?
```bash
docker-compose logs
```

### Need to reset everything?
```bash
docker-compose down -v
docker-compose up --build -d
```

### Webhook not triggering?
1. Check ngrok dashboard: http://localhost:4040
2. Verify GHL webhook URL matches your public URL
3. Check app logs: `docker-compose logs -f app`

---

## 📚 Full Documentation

For detailed configuration, troubleshooting, and production deployment:

👉 **See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md)**

---

## 🎯 What This System Does

When a GoHighLevel form is submitted:

1. ✅ **Phase 1:** Creates Drive folder + ClickUp list with 41 tasks
2. ✅ **Phase 2:** Creates Slack channel + adds team members
3. ✅ **Phase CRM:** Sends onboarding email to client
4. ✅ **Phase 3:** Schedules recurring CS Manager meeting (triggered by onboarding form)

All webhook payloads are saved to `webhook_test_captures/` for debugging.

---

## 🚀 Your Webhook URLs

**Pre-configured with static domain:**

```
Main Form:
https://unrotary-cutcha-bari.ngrok-free.dev/webhooks/ghl/form

Onboarding Form:
https://unrotary-cutcha-bari.ngrok-free.dev/webhooks/ghl/onboarding-form
```

**These URLs are stable and won't change between restarts!**

---

## 💡 Pro Tips

1. **Monitor webhooks in real-time:** http://localhost:4040
2. **All payloads are saved:** Check `webhook_test_captures/`
3. **Hot reload enabled:** Code changes auto-reload (no rebuild needed)
4. **OAuth setup:** Visit http://localhost:8000/oauth/authorize if using ClickUp OAuth

---

**Need Help?** Check logs first: `docker-compose logs -f`


