# Deployment

**Status: not deployed yet.** The Docker image was built and tested on a local machine. Follow
these steps to put it online. The same container serves the API and the frontend.

## Free option: Aiven (MySQL) and Render (application)

1. Push the repository to GitHub.
2. Create a free MySQL service at https://aiven.io. Copy the connection address and download the
   CA certificate (`ca.pem`).
3. On https://render.com choose **New > Web Service**, select the repository and the **Docker** runtime.
4. Add `ca.pem` as a **Secret File** (Render places it in `/etc/secrets/ca.pem`), set the health check
   path to `/api/health` and add these environment variables:

   | Name | Value |
   | --- | --- |
   | `DATABASE_URL` | `mysql://USER:PASSWORD@HOST:PORT/defaultdb?ssl_ca=/etc/secrets/ca.pem` (replace `?ssl-mode=REQUIRED` at the end) |
   | `JWT_SECRET` | output of `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `DEMO_PASSWORD` | a password for the demo accounts |
   | `FORWARDED_ALLOW_IPS` | `*` (Render's proxy tells the app the real client address) |

5. Migrations run every time the container starts. Load the demo data from your own computer
   (inside `backend/`, with the same environment variables):

   ```bash
   python -m app.cli seed
   ```

6. Create your own administrator:

   ```bash
   python -m app.cli create-admin --email you@example.com --name "Your Name"
   ```

Check the current limits of the free plans before you start: free services usually sleep when
nobody uses them, and the first request after that is slow.

## Check the deployment

```bash
curl https://YOUR-APP.onrender.com/api/health
```

Expected: `{"status":"ok","database":"ok"}`. Then sign in with a demo account,
sign in as supervisor, choose **Watch** and **Play the example video**.
