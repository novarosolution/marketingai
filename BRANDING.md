# White-label branding & custom domains

## Agency branding (Settings → Branding)

Founders configure:

- Product name, support email
- Logo (dark UI + light), favicon
- Primary & accent colors (applied via CSS variables app-wide)
- Email sender name & verified from-address
- Optional portal custom domain

Stored on `teams.agencyBranding`. Audit logged on save.

## Per-client portal branding

Each client can override in `portalSettings.branding` (or via setup wizard logo):

- Client logo & colors on `/portal/*`, `/p/[slug]`, `/book/[slug]`, `/r/[token]`
- Falls back to agency branding when client fields are empty

Resolution order: client portal settings → brand profile logo asset → agency defaults.

## Custom domain (portal & public pages)

### Agency-wide domain

1. Set **Portal custom domain** in Settings → Branding (e.g. `portal.youragency.com`)
2. Add DNS records shown in the UI:
   - **CNAME** `portal.youragency.com` → your app host (same as `FRONTEND_ORIGIN` hostname)
   - **TXT** `_novaro-verify.portal.youragency.com` → `novaro-portal-verify=1`
3. Check **Domain verified** after DNS propagates
4. Middleware rewrites requests on that host to portal routes

### Per-client domain

Set on client `portalSettings.customDomain` + `customDomainVerified` (via client PATCH).

| Record | Purpose |
|--------|---------|
| CNAME to app host | Route traffic to Novaro frontend |
| TXT verify | Confirm ownership |

Default domain (`FRONTEND_ORIGIN`) continues to work if no custom domain is set.

## Email sender identity

Configure verified domain with your ESP (Resend/SendGrid/Brevo), then set:

- `EMAIL_FROM` in `.env` (fallback)
- **From name** + **From address** in Settings → Branding

Outbound invoices, estimates, and campaigns use the effective sender.

## Branded PDFs & emails

Reports, invoices, and system emails include:

- Client/agency logo & accent color
- Product name + support email in footer
