# Deploy the MVP from a phone (Render + Runpod)

What you get: the app at an `https://...onrender.com` address, behind the household password, with
lessons built by the Runpod model. Cost: about 7 dollars a month for the Render instance plus
0.25 dollars a month for the 1 GB disk (prices from render.com/pricing, 1 Jan 2027: check them),
plus Runpod use (cents per lesson, the volume about 2.70 a month).

The child profile never uses the cloud model. Everyone who knows the household password can open
every profile (a parent lock is a later step).

## 1. Runpod: a key only for this app (5 minutes)
1. console.runpod.io/user/credentials, Create API Key, name `bhaashekali-app`, type Restricted.
2. Give it Serverless access only (read and write). If the app later says "key rejected", edit the
   key and allow the endpoint `bhaashekali-llm`, or as a last resort make it All.
3. Copy the key once. You will paste it into Render in step 2. Do not paste it into chat.
4. Delete the two older keys you pasted into chat (`rpa_4VB9...` and `rpa_1QYW...`).

## 2. Render (10 minutes)
1. Sign up at render.com with your GitHub account. Allow access to the repository
   `MysoreSparrow/MysoreSparrow` when asked.
2. New, Blueprint, choose that repository and the branch that holds `render.yaml`.
3. Render shows two secret fields. Type your household password (10 or more characters) into
   `BHK_AUTH_PASSWORD` and paste the Runpod key into `BHK_RUNPOD_API_KEY`.
4. Confirm the paid plan and press Apply. The first build takes a few minutes.
5. Open the address Render shows. Sign in with the household password.

## 3. First use
- The three placeholder profiles and one demo lesson are created on first start.
- Library: add French text, confirm it, Build a lesson. The first build after a quiet period takes
  2 to 5 minutes while the model wakes up. Then open "Lessons waiting for approval", show the
  answers, and approve.

## Everyday
- Change the password: edit `BHK_AUTH_PASSWORD` in Render, Environment. Everyone is signed out.
- Update the app: Render redeploys when the branch changes (or press Manual Deploy).
- Stop paying: Settings, Suspend Service. The disk keeps the data and is still billed.
- Backups: Render keeps daily snapshots of paid disks for a few days. A copy you control is a
  later step.

## Voice (after the MVP is live)
Get a Gemini key (aistudio.google.com/apikey, Create API key, copy it). In Render, Environment, add
`BHK_GEMINI_API_KEY` and set `BHK_ENABLED_REMOTE_PROVIDERS` to `["runpod","gemini"]`,
`BHK_MODELS__TTS_PROVIDER=gemini`, `BHK_MODELS__TTS_VOICE=Kore`, `BHK_MODELS__STT_PROVIDER=gemini`,
`BHK_MODELS__STT_MODEL=gemini-2.5-flash`. Adults then get Listen and Speak on the Learn screen; the
child profile never does. The browser asks for the microphone, which works because the site is https.

## Known limits of this MVP
- One password for the whole household; no parent lock on the child profile yet.
- Voice is checked against a fake Gemini only until a real key is tried.
- Tests are written after the MVP.
