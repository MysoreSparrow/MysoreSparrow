# Hosting plan

The app is a stateful Python server (SQLite, long-running process, local models). Serverless static
hosts such as Netlify cannot run it. Recommended order:

1. **Laptop at home**, reached through a Cloudflare Tunnel on a subdomain of the family domain,
   with Cloudflare Access (login) in front. Data and models stay at home. HTTPS makes the iPad
   microphone work. Free tier is enough.
2. **Optional landing page** on the domain root (static, any host).
3. **Cloud server** (small VPS or container with a persistent disk) only if the laptop being on is
   a problem. Local models are impractical there without a GPU; it would need a cloud model, which
   is a separate privacy decision.

Preconditions for any exposure: login in front of the app, HTTPS, child-profile review, backups.
