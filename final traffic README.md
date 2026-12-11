# Traffic Light PLC

This is the PLC program that runs the traffic lights. It runs on OpenPLC.

## How to load it
1. Start OpenPLC and open the web page at `http://localhost:8080`.
2. Log in with your own password (not the default one).
3. Go to **Programs**, upload `traffic_light.st`, and compile it.
4. Click **Start PLC**.

## Connect to it
- IP: `<PLC IP>`
- Port: `502`
- Unit ID: `1`

## What it reads and writes
OpenPLC maps the `%QX100.x` / `%QW100` variables in `finaltraffic.st` onto
these Modbus addresses (`%QX100.0` -> coil 800, `%QW100` -> holding register 100),
which is what the HMI reads:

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

Confirm with one mbpoll read in the lab:
`mbpoll -m tcp -a 1 -r 801 -c 6 -t 0 -1 -p 502 <PLC IP>` (coils 800-805, 0-based).

## Phases
0 = NS green, 1 = NS yellow, 2 = all red, 3 = EW green, 4 = EW yellow, 5 = all red.
