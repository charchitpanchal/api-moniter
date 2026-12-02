# GitHub App Setup Guide (Private Repository Integration)

Public GitHub repository discovery works out-of-the-box without any GitHub App credentials. To connect **private repositories** and enable **automatic webhook synchronization**, configure a minimal-permission read-only GitHub App.

---

## Step-by-Step Creation Instructions

1. **Navigate to GitHub Developer Settings**:
   - Official URL: [https://github.com/settings/apps/new](https://github.com/settings/apps/new)
   - (Or for an Organization: `https://github.com/organizations/<org>/settings/apps/new`)

2. **Basic Information**:
   - **GitHub App name**: `PulseAPI Monitor Discovery` (or your preferred unique name)
   - **Homepage URL**: `http://localhost:5173` (or your production domain)
   - **Callback URL**: `http://localhost:5173/api/integrations/github/callback` (or `http://localhost:8000/api/integrations/github/callback`)
   - **Setup URL** (optional): `http://localhost:5173/repositories`

3. **Webhook Configuration**:
   - **Active**: Checked (for production / tunneled local testing)
   - **Webhook URL**: `https://<your-domain>/api/integrations/github/webhook`
     - *Local development note*: Never expose your local server publicly without an authenticated tunnel (e.g., `ngrok` or Cloudflare Tunnel) and a strong `GITHUB_WEBHOOK_SECRET`.
   - **Webhook secret**: Generate a 32-byte random hex string (e.g. `openssl rand -hex 32`)

4. **Minimal Read-Only Repository Permissions**:
   - **Contents**: **Read-only**
   - **Metadata**: **Read-only** (mandatory)
   - **Deployments** (optional, for deployment tracking): **Read-only**
   - *Do NOT grant Write permissions to code, issues, pull requests, or admin settings.*

5. **Subscribe to Webhook Events**:
   - Check: `Push`
   - Check: `Repository`
   - Check: `Deployment`
   - Check: `Deployment status`

6. **Generate Private Key**:
   - After creating the App, scroll to **Private keys** -> **Generate a private key**.
   - Download the `.pem` file.

---

## Environment Configuration (`backend/.env`)

```env
GITHUB_APP_ID=123456
GITHUB_APP_SLUG=pulseapi-monitor-discovery
GITHUB_WEBHOOK_SECRET=your_generated_32_byte_hex_secret
GITHUB_APP_PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----\n...\n-----END RSA PRIVATE KEY-----"
```

*Never commit `backend/.env` or `.pem` files to Git.*
