# SCADA Traffic Light Security Project

A small simulated traffic-light control system used to test ICS/SCADA security.
A PLC runs the signal logic, a SCADA HMI shows the lights, and a Modbus proxy
between them blocks unauthorized commands.

## Components

| File | What it is |
|------|------------|
| `finaltraffic.st` | PLC program (OpenPLC, Structured Text). One intersection, 6-phase 30s cycle. |
| `app.py` | SCADA HMI (Flask, HTTPS, login with roles, audit log). Reads the PLC through the proxy. |
| `modbus_firewall.py` | Modbus proxy. Forwards reads (function codes 1-4) and blocks everything else. |
| `generate_cert.py` | Creates the HTTPS certificate for the HMI. |
| `templates/login.html` | HMI login page. |

## Modbus map

- Coils **800-806** — NS/EW light states + manual mode
- Holding registers **100-101** — current phase and time left

## Run it

```bash
pip install -r requirements.txt     # needs pymodbus 2.x
python generate_cert.py             # make the HTTPS cert
python modbus_firewall.py           # start the proxy (port 5020 -> PLC 502)
python app.py                       # start the HMI (https://localhost:5000)
```

Load `finaltraffic.st` into OpenPLC and start the PLC first.
Default logins are `admin` / `operator` (set real passwords via the
`SCADA_ADMIN_PASSWORD` and `SCADA_OPERATOR_PASSWORD` environment variables).

## Live demo

A browser simulation of the whole testbed (PLC, HMI, proxy, attacker console)
is live here:

**https://traffic-light-simulator-scada.netlify.app/**

Nothing real runs - it mirrors the recorded lab results.

## Security tests

1. **Normal read** through the proxy works.
2. **Unauthorized write** (function code 5) is blocked - proxy returns exception `0x01`.
3. **SYN flood** (DoS) on port 502 causes slowdown but no outage.
4. **Direct access** to port 502 bypasses the proxy - a known gap.

Full write-up is in the technical report.
