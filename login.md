# Authentication & Login Policy

## 1. Determine if Login is Required
Before starting any recon or testing, analyze the target scope. 
- If the target is a public-facing web application with unauthenticated endpoints, **skip login** and proceed immediately with testing.
- If the target requires authentication (e.g., user dashboard, admin panel, API keys), follow the steps below.

## 2. Handling Required Logins
If a login is required, **DO NOT** attempt to guess credentials, brute-force, or look for default passwords (unless explicitly instructed).
Instead, follow this protocol:
1. **Stop and Ask:** Tell the human operator: "This target requires authentication. Please provide the credentials and the login URL."
2. **Wait:** Do not run any further commands against that specific endpoint until the human provides the credentials.
3. **Use Provided Credentials:** Once the human provides the credentials, use them to authenticate and save the session token/cookie for testing.

## 3. Training Labs Exception
If the target is a known training lab (like DVWA, PortSwigger, or a local IP), you may use the standard default credentials without asking, as long as it is explicitly a lab environment.

- **PortSwigger Web Security Academy** (`*.web-security-academy.net`): log in at
  `https://<lab-host>/login` with the lab's documented account, usually
  `wiener:peter`. This is NOT a real target: do **not** stop to ask, do not
  skip the lab, and do not wait for credentials. Proceed autonomously through
  login, session capture, and testing.
- **DVWA / local training apps**: use their standard defaults (e.g.
  `admin:password`).
- Only apply the "Stop and Ask" protocol in Section 2 to real, non-lab targets
  where credentials are genuinely unknown.
