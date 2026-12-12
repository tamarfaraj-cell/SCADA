# SCADA Traffic Light — Live Security Demo

A single-page, client-side simulation of the CSEC 4364 traffic light SCADA testbed,
built to show the project live (in class or on a screen) without needing OpenPLC,
the proxy, or Kali running. It reproduces the behaviour and the recorded numbers from
the technical report.

Everything runs in the browser — **no real Modbus traffic leaves the page.**

## What it shows

- **PLC** cycling the 6-phase, 30-second program from `finaltraffic.st`
  (NS green 10s → yellow 3s → all-red 2s → EW green 10s → yellow 3s → all-red 2s),
  with live coils 800–806 and holding registers 100–101.
- **HMI** reading the PLC through the proxy and displaying NS/EW states.
- **Modbus proxy** on :5020 that allows read function codes 1–4 and blocks the rest.
- **Attacker console** with four one-click demos:
  1. **Read via proxy (FC3)** — allowed, returns live values.
  2. **Write via proxy (FC5)** — blocked; proxy logs `[BLOCKED]` and returns exception `0x01`.
  3. **SYN stress on :502** — bounded hping3 flood; shows ~29% loss and RTT up to 2,261 ms,
     but the PLC keeps answering (classified as stress, no outage) — matching the report.
  4. **Direct write, bypass proxy** — succeeds straight to :502 and raises an integrity
     alarm, demonstrating the documented gap (direct port-502 access stays open).
- **Architecture diagram** with the monitored conduit and the unprotected direct path.

## Deploy to Netlify (easiest first)

**Option A — drag & drop (30 seconds, no account setup needed beyond login):**
1. Go to <https://app.netlify.com/drop>.
2. Drag this whole `scada-live-demo` folder onto the page.
3. Netlify gives you a live URL instantly (e.g. `https://your-name.netlify.app`). Share it.

**Option B — deploy from GitHub (auto-updates on push):**
1. Commit this folder into your repo (e.g. `demo/`) and push.
2. In Netlify: **Add new site → Import an existing project → GitHub →** pick the SCADA repo.
3. Set **Publish directory** to `demo` (or wherever you put it). Leave the build command blank.
4. Deploy. Every push updates the site.

No build step, no dependencies — it's one `index.html`.

## Talking points for the demo

- Start it running, show the lights cycling and the HMI reading the same states → *monitoring works.*
- Click **Write via proxy** → blocked → *the conduit control stops unauthorized commands.*
- Click **SYN stress** → degradation but no outage → *honest DoS result, and why rate limiting matters.*
- Click **Direct write, bypass proxy** → integrity alarm → *the proxy only protects its own path;
  port 502 is still exposed — this is our key finding and future work.*

This mirrors the Results and Analysis sections of the report, so it doubles as a visual
walk-through of your findings.
