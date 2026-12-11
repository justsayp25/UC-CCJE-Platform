# Hosting

Plan: run the platform on the Dean's Windows PC and reach it from anywhere.

## Recommended: Cloudflare Tunnel + Cloudflare Access

- The PC makes an outbound connection to Cloudflare, so no router changes or public IP are needed. This works on school and home networks.
- Users open a normal HTTPS address, for example `ccje.<domain>`.
- Cloudflare Access sits in front and only lets approved email addresses reach the login page. This protects the platform before anyone sees it.
- Needs a domain name (about $10 to $15 a year). Cloudflare's free plan covers the tunnel and Access for small teams (up to 50 users, as far as I know; confirm current limits).

## Alternative: Tailscale

- A private network. Every user installs the app and signs in.
- Nothing is exposed to the public internet, which is the most private option.
- Harder for non-technical users, since each person and device needs the app.
- Good for the first few users (Dean, Debbie, Program Chairs) while testing.

## Not recommended

- Port forwarding or a public IP. Most home and school networks block it, and it exposes the PC directly.
- Free random tunnel links. The address changes each time.

## Making the Dean's PC a safe host

- Turn off sleep and hibernate. Set Windows to run the platform at startup as a service.
- Set Windows Update active hours so it does not restart during the day.
- Back up the database and uploaded files every night to an external drive or a second location.
- Use a UPS if power cuts are common. The PC is a single point of failure.
- Create a separate Windows user for the platform. Do not run it on the Dean's own account.
- Keep the AI on the same PC. Check the PC's RAM first (16 GB or more is a safe target) so local AI does not slow it down.
- Ask UC IT to approve it. They may need to allow the tunnel on the campus network.

## Move later

If the Dean's PC is too unreliable, the same setup moves to a spare PC from UC IT with no code changes.
