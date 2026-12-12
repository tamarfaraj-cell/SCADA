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

OpenPLC maps the `%QX100.x` / `%QW100` variables in `finaltraffic.st` onto these
Modbus addresses (`%QX100.0` -> coil 800, `%QW100` -> holding register 100), which
is what the HMI reads:

| Address | Variable | Name | Who uses it |
|---|---|---|---|
| Coil 800 | `%QX100.0` | NS Red | PLC writes |
| Coil 801 | `%QX100.1` | NS Yellow | PLC writes |
| Coil 802 | `%QX100.2` | NS Green | PLC writes |
| Coil 803 | `%QX100.3` | EW Red | PLC writes |
| Coil 804 | `%QX100.4` | EW Yellow | PLC writes |
| Coil 805 | `%QX100.5` | EW Green | PLC writes |
| Coil 806 | `%QX100.6` | Manual mode | SCADA writes |
| Holding register 100 | `%QW100` | Phase (0 to 5) | SCADA reads |
| Holding register 101 | `%QW101` | Time left (seconds) | SCADA reads |

**Phases:** 0 = NS green, 1 = NS yellow, 2 = all red, 3 = EW green, 4 = EW yellow, 5 = all red.

Verify with one mbpoll read in the lab:
`mbpoll -m tcp -a 1 -r 801 -c 6 -t 0 -1 -p 502 <PLC IP>` (coils 800-805, 0-based).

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

## Security tests

1. **Normal read** through the proxy works.
2. **Unauthorized write** (function code 5) is blocked - proxy returns exception `0x01`.
3. **SYN flood** (DoS) on port 502 causes slowdown but no outage.
4. **Direct access** to port 502 bypasses the proxy - a known gap.

Full write-up is in the technical report.
