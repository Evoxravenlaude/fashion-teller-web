# Going live: database, Paystack, Google, email

The code for all four is in the project. What is left is your accounts and their keys, which only you should handle.
Do the steps in order. Each ends with something you can see working. Type keys only into the Vercel dashboard: never
into a chat, a file in this project, or GitHub.

You need: the GitHub repo and Vercel account you already use, a Paystack account, a Google account, and for email a
domain you own.

## 1. The backend

1. Push this project to GitHub. The site updates by itself and stays in demo mode until step 6.
2. In Vercel choose **Add New → Project** and pick the **same repository** again.
3. Set **Root Directory** to `backend`. Name the project, for example `fashion-teller-api`.
4. Under **Environment Variables** add:

   | Name | Value |
   |---|---|
   | `DJANGO_SECRET_KEY` | A long random text. On a Mac, run `openssl rand -base64 48` in Terminal and paste the result. |
   | `SITE_URL` | `https://fashion-teller-web.vercel.app` (or your own domain, once the site is on it) |
   | `ADMIN_EMAILS` | The Gmail address you will run Fashion Teller from |

5. **Deploy**, then open the address Vercel gives you.

**You should see** `"database": false`. That is right: there is none yet.

## 2. The database (Supabase)

1. At supabase.com make a project. Region: **Central EU (Frankfurt)**, the same as the backend. Keep the database
   password it shows you somewhere safe.
2. Press **Connect** at the top of the project and copy the **Transaction pooler** string (port 6543). Put your
   database password in place of `[YOUR-PASSWORD]`.
3. In the backend project on Vercel add it as `DATABASE_URL`, for **Production only**. Preview deployments would
   otherwise change the live tables.
4. Add `CRON_SECRET`: another long random text, made the same way as `DJANGO_SECRET_KEY`.
5. **Deployments → ⋯ → Redeploy**. The tables are made during the deploy.

**You should see** `"ok": true, "database": true` at the backend's address.

**Keeping it awake.** A free Supabase project pauses after a week without database activity, and the site stops until
someone restores it. The backend touches the database once a day by itself: Vercel runs it, and you can see it under
**Settings → Cron Jobs** in the backend project. Admin → Connections shows when it last ran. For a backup that also emails
you when the database does not answer, set up `.github/workflows/heartbeat.yml`; the instructions are at the top of that
file. Once there is real money on the site, Supabase Pro ($25 a month) adds daily backups and never pauses.

The client can see his customers and tailors in Supabase's **Table Editor** (`core_user`). Give him his own login
there with read-only access rather than yours, or wait for Admin → Contacts.

Neon works the same way (Vercel → Storage → Neon); it does not pause, and the heartbeat does no harm there.

After any change to environment variables, redeploy: Vercel only reads them during a deploy.

## 3. Paystack

Start with test keys.

1. In Paystack open **Settings → API Keys & Webhooks** and copy the **Test Secret Key** (`sk_test_…`).
2. In the backend project add it as `PAYSTACK_SECRET_KEY`. The public key is not needed anywhere.
3. Back in Paystack set **Test Webhook URL** to `https://<your backend address>/api/v1/webhooks/paystack/`, with the last
   slash. This is how a bank transfer that arrives late is matched to its order.
4. Redeploy.

**You should see** `"payments": "test"`.

## 4. Google sign-in

1. Open console.cloud.google.com, make a project, then **Google Auth Platform**. Fill in the app name and your email.
   Audience: **External**.
2. **Clients → Create client → Web application**. Under **Authorised JavaScript origins** add
   `https://fashion-teller-web.vercel.app`, with no slash at the end. Leave redirect URIs empty.
3. Copy the **Client ID** (it ends in `.apps.googleusercontent.com`) into the backend as `GOOGLE_CLIENT_ID`. Leave the
   client secret where it is: it is not used.
4. **Audience → Publish app**. Until you do, only the test users you list can sign in.
5. Redeploy.

**You should see** `"google": true`.

## 5. Email

Customers can only be emailed from a domain you own: a `vercel.app` address cannot send email. Without a domain, skip this
step for now. Google sign-in still works, but nobody gets password resets or order updates.

1. In Resend open **Domains → Add Domain** and put the records it shows on your domain. Wait for **Verified**.
2. **API Keys → Create**, with sending access only.
3. In the backend add `RESEND_API_KEY`, and `DEFAULT_FROM_EMAIL` as `Fashion Teller <hello@yourdomain.com>`.
4. Redeploy.

**You should see** `"email": "resend"`. Brevo works too: set `BREVO_API_KEY` instead.

## 6. Switch the site over

In `assets/js/config.js` change one line, and push:

    apiBaseUrl: 'https://<your backend address>',

The demo designers, tailors and orders disappear, because they were never real. Discover starts empty, and a request for
quotes reaches only tailors you have verified. Have two or three tailors apply first, and verify them under
Admin → Tailors.

## 7. Check it

1. Sign in with Google using the address in `ADMIN_EMAILS`. You land in Admin.
2. Open **Connections** and press the button on each card. Each one really calls the service and shows its answer.
3. From another account, place an order and pay with one of the test options in Paystack's window. Then cancel it and
   check that the refund appears in Paystack.

## 8. Real money

1. Paystack has to approve your business before it gives you live keys.
2. Vercel's free plan is for non-commercial use. Move to **Pro** before you charge customers.
3. Start with a clean database, so test orders and test bank details do not mix with real ones: make a new one as in step
   2, and disconnect the old one.
4. Replace `PAYSTACK_SECRET_KEY` with the **Live Secret Key** (`sk_live_…`), set the **Live Webhook URL** to the same
   address as before, and redeploy.
5. To pay tailors automatically, switch off "Confirm transfers before sending" in Paystack and keep money in your
   Paystack balance. Refunds come out of that balance too. To pay by hand instead, set `PAYSTACK_TRANSFERS=0`.
6. Make one small real payment yourself and refund it.

## If something is wrong

| You see | Do this |
|---|---|
| `Bad Request (400)` on your own domain | Add the backend's domain to `ALLOWED_HOSTS` |
| The site says "No connection to Fashion Teller" | `SITE_URL` must match the site's address exactly. For more than one address, list them in `CORS_ORIGINS`, separated by commas |
| Google says the origin is not allowed | Add the exact site address to the client's JavaScript origins. It can take a few minutes |
| A payment worked but the order did not start | Check the webhook address in Paystack. Admin → Connections says whether Paystack has ever called |
| The site stops and Supabase says the project is paused | Restore it in the Supabase dashboard. Then check Settings → Cron Jobs in the backend project on Vercel, and the heartbeat workflow on GitHub |
| "Refund due" in Admin → Payments | The reason is beside it, usually too little in the Paystack balance. Press **Send refund** |

Other hosts work as well: `backend/Dockerfile` runs anywhere, and `backend/.env.example` lists every setting.
