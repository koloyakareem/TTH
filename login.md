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
If the target is a known training lab (like DVWA, PortSwigger, or a local IP), you may use the standard default credentials (e.g., `admin:password`) without asking, as long as it is explicitly a local lab environment.
