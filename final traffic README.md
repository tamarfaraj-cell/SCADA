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
| Address | Name | Who uses it |
|---|---|---|
| Coil 0 | NS Red | PLC writes |
| Coil 1 | NS Yellow | PLC writes |
| Coil 2 | NS Green | PLC writes |
| Coil 3 | EW Red | PLC writes |
| Coil 4 | EW Yellow | PLC writes |
| Coil 5 | EW Green | PLC writes |
| Coil 6 | Manual mode | SCADA writes |
| Holding register 0 | Phase (0 to 5) | SCADA reads |
| Holding register 1 | Time left (seconds) | SCADA reads |

## Phases
0 = NS green, 1 = NS yellow, 2 = all red, 3 = EW green, 4 = EW yellow, 5 = all red.
