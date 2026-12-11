from flask import Flask, render_template_string, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from pymodbus.client.sync import ModbusTcpClient

app = Flask(__name__)
app.secret_key = "scada-project-secret-key"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=5)
app.config["SESSION_REFRESH_EACH_REQUEST"] = True

users = {
    "admin": {
        "password": generate_password_hash("Admin123!"),
        "role": "Administrator"
    },
    "operator": {
        "password": generate_password_hash("Operator123!"),
        "role": "Operator"
    }
}
intersections = {
    "Intersection 1": "RED",
    "Intersection 2": "GREEN",
    "Intersection 3": "YELLOW"
}

false_data_injection_active = False

import sqlite3

DATABASE = "scada_incidents.db"


def initialize_database():
    connection = sqlite3.connect(DATABASE)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_type TEXT NOT NULL,
            affected_component TEXT NOT NULL,
            original_value TEXT NOT NULL,
            manipulated_value TEXT NOT NULL,
            status TEXT NOT NULL,
            detected_at TEXT NOT NULL,
            acknowledged_by TEXT,
            acknowledged_at TEXT,
            resolved_by TEXT,
            resolved_at TEXT
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            role TEXT NOT NULL,
            action TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            details TEXT
        )
    """)

    connection.commit()
    connection.close()


def record_audit_event(username, role, action, details=""):
    connection = sqlite3.connect(DATABASE)

    connection.execute(
        """
        INSERT INTO audit_log
        (username, role, action, timestamp, details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            username,
            role,
            action,
            datetime.now().isoformat(timespec="seconds"),
            details
        )
    )

    connection.commit()
    connection.close()


initialize_database()

# Read-only connection to the OpenPLC Modbus TCP server.
PLC_HOST = "127.0.0.1"
PLC_PORT = 502


def read_plc_data():
    client = ModbusTcpClient(PLC_HOST, port=PLC_PORT, timeout=2)
    try:
        if not client.connect():
            raise ConnectionError("Could not connect to OpenPLC")

        coils = client.read_coils(800, 7, unit=1)
        registers = client.read_holding_registers(100, 2, unit=1)
        if coils.isError() or registers.isError():
            raise RuntimeError("Modbus read error")

        bits = coils.bits[:7]
        ns = "RED" if bits[0] else "YELLOW" if bits[1] else "GREEN" if bits[2] else "UNKNOWN"
        ew = "RED" if bits[3] else "YELLOW" if bits[4] else "GREEN" if bits[5] else "UNKNOWN"

        return {
            "connected": True, "north_south": ns, "east_west": ew,
            "manual": bool(bits[6]), "phase": registers.registers[0],
            "time_left": registers.registers[1]
        }
    except Exception as exc:
        return {
            "connected": False, "error": str(exc),
            "north_south": "UNKNOWN", "east_west": "UNKNOWN",
            "manual": False, "phase": "--", "time_left": "--"
        }
    finally:
        client.close()


HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>SCADA Traffic Monitoring</title>
    <meta charset="UTF-8">

    <style>
        body {
            margin: 0;
            font-family: Arial, sans-serif;
            background: #EAF3FA;
            color: #263445;
        }

        header {
            background: #17365D;
            padding: 20px 35px;
            border-bottom: 1px solid #d9dee5;
        }

        header h1 {
            margin: 0;
            font-size: 23px;
            color: #FFFFFF;
        }

        header p {
            margin: 7px 0 0;
            color: #D5E5f2;
            font-size: 14px;
        }

        .container {
            padding: 25px 35px;
        }

        .top-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: white;
            padding: 16px 20px;
            border: 1px solid #D5E5F2;
            border-radius: 5px;
            margin-bottom: 22px;
        }

        .online {
            color: #25834a;
            font-weight: bold;
        }

        .simulation {
            color: #9a6a13;
            font-size: 13px;
        }

        h2 {
            font-size: 18px;
            margin-bottom: 15px;
        }

        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 18px;
        }

        .card {
            background: white;
            border: 1px solid #dce1e7;
            border-radius: 5px;
            padding: 20px;
        }

        .card h3 {
            margin: 0 0 18px;
            font-size: 16px;
            color: #34465a;
        }

        .signal-area {
            display: flex;
            align-items: center;
            gap: 25px;
            justify-content: center;
            padding: 10px;
        }

        .traffic-light {
            background: #303b49;
            padding: 9px;
            border-radius: 8px;
        }

        .light {
            width: 25px;
            height: 25px;
            border-radius: 50%;
            background: #59616b;
            margin: 6px;
        }

        .red.active {
            background: #dc4545;
        }

        .yellow.active {
            background: #e3b333;
        }

        .green.active {
            background: #329b60;
        }

.red.active {
    box-shadow: 0 0 12px rgba(220, 69, 69, 0.55);
}

.yellow.active {
    box-shadow: 0 0 12px rgba(227, 179, 51, 0.55);
}

.green.active {
    box-shadow: 0 0 12px rgba(50, 155, 96, 0.55);
}

        .state {
            font-size: 17px;
            font-weight: bold;
        }

        .state.RED {
            color: #c83e3e;
        }

        .state.YELLOW {
            color: #ad801e;
        }

        .state.GREEN {
            color: #25834a;
        }

        .details {
            margin-top: 18px;
            padding-top: 12px;
            border-top: 1px solid #e5e8ed;
            font-size: 13px;
            color: #788595;
        }
        /* Network diagram */
.network-panel {
    background: white;
    border: 1px solid #D5E5F2;
    border-radius: 10px;
    padding: 22px;
    margin-top: 22px;

    /* Live monitoring panel */
.monitor-panel {
    background: white;
    border: 1px solid #D5E5F2;
    border-radius: 10px;
    padding: 22px;
    margin-top: 22px;
}

.monitor-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
}

.live-label {
    color: #25834a;
    font-size: 13px;
    font-weight: bold;
}

.chart-container {
    height: 190px;
    margin-top: 20px;
    position: relative;
}

#activityChart {
    width: 100%;
    height: 100%;
}

.monitor-note {
    color: #788595;
    font-size: 12px;
    margin-top: 10px;
}
}

.network-flow {
    display: flex;
    justify-content: space-around;
    align-items: center;
    flex-wrap: wrap;
    gap: 20px;
    padding: 25px 5px;
}

.network-node {
    background: #EAF3FA;
    border: 2px solid #B8D4EA;
    border-radius: 10px;
    padding: 18px;
    min-width: 110px;
    text-align: center;
    font-weight: bold;
    color: #17365D;
}

.network-node small {
    display: block;
    margin-top: 7px;
    font-weight: normal;
    color: #788595;
}

.connection {
    width: 55px;
    height: 4px;
    background: #B8D4EA;
    position: relative;
    overflow: hidden;
    border-radius: 5px;
}

.connection::after {
    content: "";
    position: absolute;
    width: 15px;
    height: 4px;
    background: #25834a;
    animation: data-flow 1.5s linear infinite;
}

@keyframes data-flow {
    from { left: -15px; }
    to { left: 55px; }
}

.network-indicator {
    display: inline-block;
    width: 9px;
    height: 9px;
    background: #25834a;
    border-radius: 50%;
    margin-right: 5px;
}

        .system-info {
            background: white;
            border: 1px solid #dce1e7;
            border-radius: 5px;
            margin-top: 22px;
            padding: 20px;
        }

        .system-info p {
            font-size: 14px;
            margin: 9px 0;
        }

        footer {
            text-align: center;
            color: #8994a1;
            font-size: 12px;
            padding: 25px;
        }
        .logout-link {
    display: inline-block;
    margin-top: 10px;
    padding: 8px 16px;
    background: white;
    color: #17365D;
    text-decoration: none;
    border-radius: 4px;
    font-size: 13px;
    font-weight: bold;
}

.logout-link:hover {
    background: #D5E5F2;
}

/* =====================================
   DARK INDUSTRIAL SCADA THEME
===================================== */

:root {
    --bg: #080f1c;
    --panel: #111d2e;
    --panel-light: #17263a;
    --border: #263950;
    --text: #e6edf7;
    --muted: #91a3b9;
    --blue: #36a3ff;
    --green: #35d39a;
    --red: #ff5263;
    --yellow: #ffc857;
}

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
}

header {
    background: #0d192a;
    padding: 22px 35px;
    border-bottom: 1px solid var(--border);
    box-shadow: 0 4px 20px rgba(0,0,0,0.25);
}

header h1 {
    margin: 0;
    font-size: 24px;
    color: #ffffff;
    letter-spacing: 0.4px;
}

header p {
    margin: 7px 0 0;
    color: var(--muted);
    font-size: 13px;
}

.container {
    padding: 28px 35px;
    max-width: 1600px;
    margin: auto;
}

.top-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
    background: var(--panel);
    padding: 18px 22px;
    border: 1px solid var(--border);
    border-radius: 12px;
    margin-bottom: 28px;
}

.online {
    color: var(--green);
    font-weight: bold;
}

.simulation {
    color: var(--yellow);
    font-size: 13px;
}

h2 {
    font-size: 19px;
    margin-bottom: 17px;
    color: #f1f6ff;
}

.grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 18px;
}

.card,
.network-panel,
.system-info {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 22px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.16);
    transition: border-color 0.2s, transform 0.2s;
}

.card:hover {
    border-color: #3975a8;
    transform: translateY(-3px);
}

.card h3 {
    margin: 0 0 18px;
    font-size: 16px;
    color: #dceaff;
}

.signal-area {
    display: flex;
    align-items: center;
    gap: 25px;
    justify-content: center;
    padding: 15px;
}

.traffic-light {
    background: #070c14;
    padding: 10px;
    border-radius: 12px;
    border: 1px solid #34445a;
    box-shadow: inset 0 0 12px rgba(0,0,0,0.8);
}

.light {
    width: 27px;
    height: 27px;
    border-radius: 50%;
    background: #303b49;
    margin: 7px;
    border: 2px solid #455265;
}

.red.active {
    background: var(--red);
    box-shadow: 0 0 16px rgba(255,82,99,0.7);
}

.yellow.active {
    background: var(--yellow);
    box-shadow: 0 0 16px rgba(255,200,87,0.7);
}

.green.active {
    background: var(--green);
    box-shadow: 0 0 16px rgba(53,211,154,0.7);
}

.light.active {
}

.state {
    font-size: 18px;
    font-weight: bold;
}

.state.RED { color: var(--red); }
.state.YELLOW { color: var(--yellow); }
.state.GREEN { color: var(--green); }

.details {
    margin-top: 18px;
    padding-top: 13px;
    border-top: 1px solid var(--border);
    font-size: 12px;
    color: var(--muted);
}

/* Network diagram */

.network-panel {
    margin-top: 24px;
}

.network-flow {
    display: flex;
    justify-content: space-around;
    align-items: center;
    flex-wrap: wrap;
    gap: 20px;
    padding: 25px 5px;
}

.network-node {
    background: #172a40;
    border: 1px solid #315577;
    border-radius: 10px;
    padding: 20px;
    min-width: 125px;
    text-align: center;
    font-weight: bold;
    color: #65baff;
}

.network-node small {
    display: block;
    margin-top: 7px;
    font-weight: normal;
    color: var(--muted);
}

.connection {
    width: 55px;
    height: 3px;
    background: #315577;
    position: relative;
    overflow: hidden;
    border-radius: 5px;
}

.connection::after {
    content: "";
    position: absolute;
    width: 15px;
    height: 3px;
    background: var(--green);
    animation: data-flow 1.5s linear infinite;
}

@keyframes data-flow {
    from { left: -15px; }
    to { left: 55px; }
}

.network-indicator {
    display: inline-block;
    width: 9px;
    height: 9px;
    background: var(--green);
    border-radius: 50%;
    margin-right: 5px;
}

/* System information */

.system-info {
    margin-top: 24px;
}

.system-info p {
    font-size: 14px;
    margin: 12px 0;
    color: var(--muted);
}

.system-info b {
    color: var(--text);
}

/* Buttons and links */

button {
    background: #176fc1;
    color: white;
    border: 1px solid #328fdf;
    padding: 11px 18px;
    border-radius: 7px;
    font-size: 13px;
    font-weight: bold;
    cursor: pointer;
    transition: 0.2s;
}

button:hover {
    background: #2588df;
    transform: translateY(-1px);
}

.logout-link {
    display: inline-block;
    margin-top: 10px;
    margin-right: 7px;
    padding: 9px 16px;
    background: #172a40;
    color: #dceaff;
    text-decoration: none;
    border: 1px solid #315577;
    border-radius: 6px;
    font-size: 13px;
    font-weight: bold;
}

.logout-link:hover {
    background: #244362;
}

footer {
    text-align: center;
    color: #647990;
    font-size: 12px;
    padding: 28px;
    border-top: 1px solid var(--border);
    margin-top: 25px;
}

/* Attack and integrity alerts */

.container form {
    margin-bottom: 15px;
}

.container > div[style*="background: #ffe0e0"] {
    background: #351923 !important;
    color: #ff8490 !important;
    border: 1px solid #a63b4c !important;
    border-radius: 9px !important;
    padding: 16px !important;
}

.container > p[style*="color: green"] {
    color: var(--green) !important;
}

.container > p[style*="color: red"] {
    color: var(--red) !important;
}

/* Responsive layout */

@media (max-width: 700px) {
    header {
        padding: 20px;
    }

    .container {
        padding: 20px 15px;
    }

    .top-bar {
        align-items: flex-start;
        flex-direction: column;
    }

    .network-flow {
        flex-direction: column;
    }

    .connection {
        transform: rotate(90deg);
    }
}

/* Mini-intersection signal lamps and vehicle controls */
.signal-housing {
    background: #111820;
    padding: 5px;
    border: 2px solid #64748b;
    border-radius: 8px;
    width: 27px;
}
.signal-bulb {
    width: 13px;
    height: 13px;
    border-radius: 50%;
    margin: 2px 0;
    background: #454b50;
}
.signal-bulb.active.red { background: #ff4757; }
.signal-bulb.active.yellow { background: #ffc857; }
.signal-bulb.active.green { background: #35d39a; }
.signal-pole {
    width: 5px;
    height: 22px;
    background: #64748b;
    margin: auto;
}
.mini-car {
    position: absolute;
    z-index: 5;
    animation-play-state: paused;
}
.mini-car.go {
    animation-play-state: running;
}

/* =====================================
   ANIMATED TRAFFIC INTERSECTION
===================================== */

.road-panel {
    background: #111d2e;
    border: 1px solid #263950;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 24px;
    overflow: hidden;
}

.road-scene {
    position: relative;
    width: 100%;
    height: 390px;
    background: #101c2b;
    border-radius: 10px;
    overflow: hidden;
}

.road {
    position: absolute;
    background: #303b49;
}

.horizontal-road {
    width: 100%;
    height: 145px;
    top: 50%;
    transform: translateY(-50%);
}

.vertical-road {
    width: 145px;
    height: 100%;
    left: 50%;
    transform: translateX(-50%);
}

.lane {
    position: absolute;
    z-index: 2;
    border-color: #d2b96b;
    opacity: 0.75;
}

.horizontal-lane {
    top: 50%;
    left: 0;
    width: 100%;
    border-top: 2px dashed #d2b96b;
}

.vertical-lane {
    left: 50%;
    top: 0;
    height: 100%;
    border-left: 2px dashed #d2b96b;
}

.stop-line {
    position: absolute;
    z-index: 3;
    background: #e8edf5;
}

.stop-top, .stop-bottom {
    width: 65px;
    height: 4px;
    left: calc(50% + 77px);
}

.stop-top {
    top: calc(50% - 88px);
}

.stop-bottom {
    top: calc(50% + 84px);
}

.stop-left, .stop-right {
    height: 65px;
    width: 4px;
    top: calc(50% + 77px);
}

.stop-left {
    left: calc(50% - 88px);
}

.stop-right {
    left: calc(50% + 84px);
}

.car {
    position: absolute;
    z-index: 5;
    font-size: 27px;
    filter: drop-shadow(0 3px 3px rgba(0,0,0,0.6));
}

.car-one {
    top: calc(50% - 62px);
    left: -45px;
    animation: drive-right 9s linear infinite;
}

.car-two {
    top: calc(50% + 25px);
    right: -45px;
    transform: scaleX(-1);
    animation: drive-left 11s linear infinite;
}

.car-three {
    left: calc(50% - 62px);
    top: -45px;
    transform: rotate(90deg);
    animation: drive-down 10s linear infinite;
}

.car-four {
    left: calc(50% + 25px);
    bottom: -45px;
    transform: rotate(-90deg);
    animation: drive-up 12s linear infinite;
}

@keyframes drive-right {
    from { left: -45px; }
    to { left: calc(100% + 45px); }
}

@keyframes drive-left {
    from { right: -45px; }
    to { right: calc(100% + 45px); }
}

@keyframes drive-down {
    from { top: -45px; }
    to { top: calc(100% + 45px); }
}

@keyframes drive-up {
    from { bottom: -45px; }
    to { bottom: calc(100% + 45px); }
}

.road-label {
    position: absolute;
    z-index: 4;
    top: 15px;
    left: 15px;
    color: #91a3b9;
    font-size: 11px;
    letter-spacing: 2px;
    font-weight: bold;
}

.road-caption {
    color: #91a3b9;
    font-size: 12px;
    margin: 13px 0 0;
}

@media (max-width: 600px) {
    .road-scene {
        height: 300px;
    }

    .horizontal-road {
        height: 115px;
    }

    .vertical-road {
        width: 115px;
    }
}

    </style>
</head>

<body>

<header>
    <h1>Traffic Light Monitoring System</h1>
    <p>SCADA Human-Machine Interface (HMI)</p>

{% if session.get("role") == "Administrator" %}
    <a href="/admin" class="logout-link">Admin Panel</a>
{% endif %}

<a href="/incidents" class="logout-link">Incident Management</a>
<a href="/logout" class="logout-link">Logout</a>
</header>

<div class="container">

{% if session.get("role") == "Administrator" %}
<form action="/toggle-attack" method="POST">
    <button type="submit">
        {% if attack_active %}
            Stop FDI Demonstration
        {% else %}
            Start FDI Demonstration
        {% endif %}
    </button>
</form>
{% endif %}

{% if attack_active %}
<div style="background: #ffe0e0; color: #b00020; padding: 15px; border: 1px solid #b00020; border-radius: 5px; margin-bottom: 20px; font-weight: bold;">
    WARNING: Simulated False Data Injection — HMI display data is being manipulated!
</div>
{% endif %}

{% if data_integrity_ok %}
    <p style="color: green; font-weight: bold;">
        Data Integrity: VERIFIED
    </p>
{% else %}
    <p style="color: red; font-weight: bold;">
        Data Integrity: FAILED - Possible Data Manipulation!
    </p>
{% endif %}

    <div class="top-bar">
        <div>
            System Status: <span class="online">ONLINE</span>
        </div>
        <div class="simulation">
            PLC Connection: {{ "CONNECTED" if plc_data.connected else "DISCONNECTED" }}
        </div>
    </div>



<h2>Traffic Intersection Overview</h2>

<div style="
    position:relative;
    width:100%;
    height:390px;
    background:#315d43;
    border-radius:12px;
    margin-bottom:24px;
    overflow:hidden;
">

    <!-- LANDSCAPED CORNERS -->
    <div style="position:absolute;top:0;left:0;width:calc(50% - 72.5px);height:calc(50% - 72.5px);background:#315d43;"></div>
    <div style="position:absolute;top:0;right:0;width:calc(50% - 72.5px);height:calc(50% - 72.5px);background:#315d43;"></div>
    <div style="position:absolute;bottom:0;left:0;width:calc(50% - 72.5px);height:calc(50% - 72.5px);background:#315d43;"></div>
    <div style="position:absolute;bottom:0;right:0;width:calc(50% - 72.5px);height:calc(50% - 72.5px);background:#315d43;"></div>

    <!-- SIDEWALKS -->
    <div style="position:absolute;top:calc(50% - 80px);left:0;width:100%;height:7px;background:#aab2ba;z-index:1;"></div>
    <div style="position:absolute;top:calc(50% + 73px);left:0;width:100%;height:7px;background:#aab2ba;z-index:1;"></div>
    <div style="position:absolute;left:calc(50% - 80px);top:0;width:7px;height:100%;background:#aab2ba;z-index:1;"></div>
    <div style="position:absolute;left:calc(50% + 73px);top:0;width:7px;height:100%;background:#aab2ba;z-index:1;"></div>

    <!-- ROADS -->
    <div style="position:absolute;top:50%;left:0;width:100%;height:145px;transform:translateY(-50%);background:#252b34;z-index:2;"></div>
    <div style="position:absolute;left:50%;top:0;width:145px;height:100%;transform:translateX(-50%);background:#252b34;z-index:2;"></div>

    <!-- YELLOW LANE MARKINGS -->
    <div style="position:absolute;top:calc(50% - 2px);left:0;width:calc(50% - 72.5px);border-top:3px dashed #e5c65a;z-index:3;"></div>
    <div style="position:absolute;top:calc(50% - 2px);left:calc(50% + 72.5px);width:calc(50% - 72.5px);border-top:3px dashed #e5c65a;z-index:3;"></div>
    <div style="position:absolute;left:calc(50% - 2px);top:0;height:calc(50% - 72.5px);border-left:3px dashed #e5c65a;z-index:3;"></div>
    <div style="position:absolute;left:calc(50% - 2px);top:calc(50% + 72.5px);height:calc(50% - 72.5px);border-left:3px dashed #e5c65a;z-index:3;"></div>

    <!-- STOP LINES -->
    <div style="position:absolute;top:calc(50% - 68px);left:calc(50% - 125px);width:48px;height:5px;background:white;z-index:4;"></div>
    <div style="position:absolute;top:calc(50% + 63px);left:calc(50% + 77px);width:48px;height:5px;background:white;z-index:4;"></div>
    <div style="position:absolute;left:calc(50% - 68px);top:calc(50% - 125px);height:48px;width:5px;background:white;z-index:4;"></div>
    <div style="position:absolute;left:calc(50% + 63px);top:calc(50% + 77px);height:48px;width:5px;background:white;z-index:4;"></div>

    <!-- PEDESTRIAN CROSSINGS -->
    <div style="position:absolute;z-index:4;width:100px;height:22px;top:calc(50% - 112px);left:calc(50% - 50px);background:repeating-linear-gradient(90deg,#fff 0 8px,transparent 8px 15px);"></div>

    <div style="position:absolute;z-index:4;width:100px;height:22px;top:calc(50% + 90px);left:calc(50% - 50px);background:repeating-linear-gradient(90deg,#fff 0 8px,transparent 8px 15px);"></div>

    <div style="position:absolute;z-index:4;width:100px;height:22px;top:calc(50% - 11px);left:calc(50% - 162px);transform:rotate(90deg);background:repeating-linear-gradient(90deg,#fff 0 8px,transparent 8px 15px);"></div>

    <div style="position:absolute;z-index:4;width:100px;height:22px;top:calc(50% - 11px);left:calc(50% + 62px);transform:rotate(90deg);background:repeating-linear-gradient(90deg,#fff 0 8px,transparent 8px 15px);"></div>

<!-- TRAFFIC SIGNAL POLES: colors follow the live PLC states -->
<div class="mini-signal" data-direction="north_south" style="position:absolute;z-index:6;top:18px;left:calc(50% - 112px);">
    <div class="signal-housing">
        <div class="signal-bulb red" data-signal-light="RED"></div>
        <div class="signal-bulb yellow" data-signal-light="YELLOW"></div>
        <div class="signal-bulb green" data-signal-light="GREEN"></div>
    </div>
    <div class="signal-pole"></div>
</div>

<div class="mini-signal" data-direction="east_west" style="position:absolute;z-index:6;top:18px;left:calc(50% + 85px);">
    <div class="signal-housing">
        <div class="signal-bulb red" data-signal-light="RED"></div>
        <div class="signal-bulb yellow" data-signal-light="YELLOW"></div>
        <div class="signal-bulb green" data-signal-light="GREEN"></div>
    </div>
    <div class="signal-pole"></div>
</div>

<div class="mini-signal" data-direction="east_west" style="position:absolute;z-index:6;bottom:18px;left:calc(50% - 112px);">
    <div class="signal-housing">
        <div class="signal-bulb red" data-signal-light="RED"></div>
        <div class="signal-bulb yellow" data-signal-light="YELLOW"></div>
        <div class="signal-bulb green" data-signal-light="GREEN"></div>
    </div>
    <div class="signal-pole"></div>
</div>

<div class="mini-signal" data-direction="north_south" style="position:absolute;z-index:6;bottom:18px;left:calc(50% + 85px);">
    <div class="signal-housing">
        <div class="signal-bulb red" data-signal-light="RED"></div>
        <div class="signal-bulb yellow" data-signal-light="YELLOW"></div>
        <div class="signal-bulb green" data-signal-light="GREEN"></div>
    </div>
    <div class="signal-pole"></div>
</div>

<!-- Cars move only when their direction has a green PLC signal -->
<div class="mini-car" data-direction="east_west" style="top:calc(50% - 55px);left:-45px;font-size:36px;transform:scaleX(-1);animation:drive-right 9s linear infinite;">🚗</div>
<div class="mini-car" data-direction="east_west" style="top:calc(50% + 12px);right:-45px;font-size:36px;animation:drive-left 11s linear infinite;">🚙</div>
<div class="mini-car" data-direction="north_south" style="left:calc(50% - 55px);top:-45px;font-size:36px;animation:drive-down 10s linear infinite;">🚕</div>
<div class="mini-car" data-direction="north_south" style="left:calc(50% + 12px);bottom:-45px;font-size:36px;animation:drive-up 12s linear infinite;">🚘</div>
    <!-- LABEL -->
    <div style="position:absolute;z-index:6;top:12px;left:15px;color:white;font-size:11px;font-weight:bold;letter-spacing:2px;">
        INTERSECTION 01
    </div>

</div>


    <div class="grid">

        {% for name, state in intersections.items() %}

        <div class="card" data-direction="{{ 'north_south' if name == 'North-South' else 'east_west' }}">
            <h3>{{ name }} Direction</h3>
            <div class="signal-area">
                <div class="traffic-light">
                    <div class="light red {{ 'active' if state == 'RED' else '' }}" data-light="red"></div>
                    <div class="light yellow {{ 'active' if state == 'YELLOW' else '' }}" data-light="yellow"></div>
                    <div class="light green {{ 'active' if state == 'GREEN' else '' }}" data-light="green"></div>
                </div>
                <div>
                    <div style="font-size:12px; color:#788595;">CURRENT STATE</div>
                    <div class="state {{ state }}" data-state>{{ state }}</div>
                </div>
            </div>
            <div class="details">Live PLC output via Modbus TCP</div>
        </div>

        {% endfor %}

    </div>
<div class="network-panel">
    <h2>Network Communication</h2>

    <p>
        <span class="network-indicator"></span>
        Communication Simulation Active
    </p>

    <div class="network-flow">

        <div class="network-node">
            HMI
            <small>SCADA Dashboard</small>
        </div>

        <div class="connection"></div>

        <div class="network-node">
            PLC
            <small>OpenPLC</small>
        </div>

        <div class="connection"></div>

        <div class="network-node">
            Traffic Lights
            <small>3 Intersections</small>
        </div>

    </div>
</div>
    <div class="system-info">
        <h2>System Information</h2>
        <p><b>Communication:</b> Modbus TCP</p>
        <p><b>Operating Mode:</b> Monitoring</p>
        <p><b>Last Page Update:</b> {{ update_time }}</p>
        <p><b>Data Source:</b> {{ "Live OpenPLC values" if plc_data.connected else "PLC unavailable" }}</p>
        <p><b>PLC Phase:</b> <span id="plc-phase">{{ plc_data.phase }}</span></p>
        <p><b>Time Remaining:</b> <span id="plc-time">{{ plc_data.time_left }}</span> seconds</p>
        <p><b>Operating Mode:</b> <span id="plc-mode">{{ "Manual" if plc_data.manual else "Automatic" }}</span></p>
    </div>

</div>

<footer>
    SCADA Traffic Monitoring System | HMI Module
</footer>

<script>
async function updatePLCStatus() {
    try {
        const response = await fetch("/api/plc", {cache: "no-store"});
        if (!response.ok) return;
        const data = await response.json();

        document.querySelectorAll(".card[data-direction]").forEach(card => {
            const state = data[card.dataset.direction];
            if (!state) return;
            const label = card.querySelector("[data-state]");
            label.textContent = state;
            label.className = "state " + state;
            card.querySelectorAll("[data-light]").forEach(light => {
                light.classList.toggle("active", light.dataset.light.toUpperCase() === state);
            });
        });

        // Update the four miniature traffic signals from the same live PLC states.
        document.querySelectorAll(".mini-signal[data-direction]").forEach(signal => {
            const state = data[signal.dataset.direction];
            signal.querySelectorAll("[data-signal-light]").forEach(bulb => {
                bulb.classList.toggle("active", bulb.dataset.signalLight === state);
            });
        });

        // Cars for a direction run only while that direction has a green signal.
        document.querySelectorAll(".mini-car[data-direction]").forEach(car => {
            const state = data[car.dataset.direction];
            car.classList.toggle("go", state === "GREEN");
        });

        document.getElementById("plc-phase").textContent = data.phase;
        document.getElementById("plc-time").textContent = data.time_left;
        document.getElementById("plc-mode").textContent = data.manual ? "Manual" : "Automatic";
    } catch (error) {
        console.error("PLC update failed:", error);
    }
}
updatePLCStatus();
setInterval(updatePLCStatus, 1000);
</script>

<script>
    let idleTimer;

    function resetIdleTimer() {
        clearTimeout(idleTimer);

        idleTimer = setTimeout(function() {
            window.location.href = "/logout";
        }, 5 * 60 * 1000);
    }

    document.addEventListener("mousemove", resetIdleTimer);
    document.addEventListener("keydown", resetIdleTimer);
    document.addEventListener("click", resetIdleTimer);
    document.addEventListener("scroll", resetIdleTimer);

    resetIdleTimer();
</script>
</body>
</html>
"""


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        user = users.get(username)

        if user and check_password_hash(user["password"], password):
            session.clear()
            session.permanent = True
            session["username"] = username
            session["role"] = user["role"]

            return redirect(url_for("dashboard"))
        else:
            error = "Invalid username or password"

    return render_template("login.html", error=error)


@app.route("/")
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))

    plc_data = read_plc_data()
    display_intersections = {
        "North-South": plc_data["north_south"],
        "East-West": plc_data["east_west"]
    }

    if false_data_injection_active:
        display_intersections["North-South"] = "GREEN"

    data_integrity_ok = not false_data_injection_active
    update_time = datetime.now().strftime("%H:%M:%S")

    return render_template_string(
        HTML,
        intersections=display_intersections,
        update_time=update_time,
        data_integrity_ok=data_integrity_ok,
        attack_active=false_data_injection_active,
        plc_data=plc_data
    )


@app.route("/api/plc")
def plc_status():
    if "username" not in session:
        return {"error": "Authentication required"}, 401
    data = read_plc_data()
    data["fdi_active"] = false_data_injection_active
    if false_data_injection_active and data.get("connected"):
        # Demonstration only: alter the value returned to the HMI browser.
        # The real OpenPLC outputs are never written or changed.
        data["north_south"] = "GREEN"
    return data


@app.route("/toggle-attack", methods=["POST"])
def toggle_attack():
    global false_data_injection_active

    if "username" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "Administrator":
        return "Access Denied: Administrator privileges required.", 403

    username = session["username"]
    role = session["role"]

    if not false_data_injection_active:
        plc_data = read_plc_data()
        original_value = plc_data.get("north_south", "UNKNOWN")
        false_data_injection_active = True

        connection = sqlite3.connect(DATABASE)
        connection.execute(
            """
            INSERT INTO incidents (
                incident_type, affected_component, original_value,
                manipulated_value, status, detected_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "Simulated False Data Injection",
                "North-South HMI display",
                original_value,
                "GREEN",
                "ACTIVE",
                datetime.now().isoformat(timespec="seconds")
            )
        )
        connection.commit()
        connection.close()

        record_audit_event(
            username, role, "FDI_DEMO_ACTIVATED",
            f"HMI-side display simulation: North-South shown as GREEN; PLC value was {original_value}"
        )
    else:
        false_data_injection_active = False
        record_audit_event(
            username, role, "FDI_DEMO_DEACTIVATED",
            "HMI-side False Data Injection demonstration stopped; PLC was not modified"
        )

    return redirect(url_for("dashboard"))


@app.route("/admin")
def admin():
    if "username" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "Administrator":
        return "Access Denied: Administrator privileges required.", 403

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>SCADA Admin Panel</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                background: #EAF3FA;
                color: #263445;
                margin: 0;
            }

            header {
                background: #17365D;
                color: white;
                padding: 25px 35px;
            }

            .container {
                padding: 30px 35px;
            }

            .card {
                background: white;
                padding: 22px;
                margin-bottom: 20px;
                border: 1px solid #D5E5F2;
                border-radius: 6px;
            }

            table {
                width: 100%;
                border-collapse: collapse;
            }

            th, td {
                padding: 13px;
                text-align: left;
                border-bottom: 1px solid #ddd;
            }

            th {
                background: #EAF3FA;
            }

            a {
                display: inline-block;
                background: #17365D;
                color: white;
                padding: 10px 16px;
                text-decoration: none;
                border-radius: 4px;
            }

            .status {
                color: #25834a;
                font-weight: bold;
            }
        </style>
    </head>

    <body>

        <header>
            <h1>SCADA Administration Panel</h1>
            <p>System and User Management</p>
        </header>

        <div class="container">

            <div class="card">
                <h2>Administrator Information</h2>
                <p>Username: {{ session.get("username") }}</p>
                <p>Role: Administrator</p>
            </div>

            <div class="card">
                <h2>Registered User Accounts</h2>

                <table>
                    <tr>
                        <th>Username</th>
                        <th>Role</th>
                    </tr>

                    {% for username, details in users.items() %}
                    <tr>
                        <td>{{ username }}</td>
                        <td>{{ details["role"] }}</td>
                    </tr>
                    {% endfor %}
                </table>
            </div>

            <div class="card">
                <h2>Security Overview</h2>
                <p>HTTPS: <span class="status">Enabled</span></p>
                <p>Session Timeout: 5 minutes</p>
                <p>Role-Based Access Control: <span class="status">Enabled</span></p>
                <p>Password Hashing: <span class="status">Enabled</span></p>
            </div>

            <a href="/">Return to Dashboard</a>

        </div>

    </body>
    </html>
    """, users=users)



@app.route("/incidents")
def incident_management():
    if "username" not in session:
        return redirect(url_for("login"))

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    incidents = connection.execute(
        "SELECT * FROM incidents ORDER BY id DESC"
    ).fetchall()
    connection.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
      <title>SCADA Incident Management</title>
      <meta charset="UTF-8">
      <style>
        :root { --bg:#080f1c; --panel:#111d2e; --border:#263950;
                --text:#e6edf7; --muted:#91a3b9; --blue:#36a3ff;
                --green:#35d39a; --yellow:#ffc857; --red:#ff5263; }
        * { box-sizing:border-box; }
        body { margin:0; font-family:Arial,sans-serif; background:var(--bg); color:var(--text); }
        header { background:#0d192a; padding:22px 35px; border-bottom:1px solid var(--border); }
        header h1 { margin:0; font-size:23px; }
        header p { color:var(--muted); margin:7px 0 0; font-size:13px; }
        .container { max-width:1500px; margin:auto; padding:28px 35px; }
        .panel { background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:20px; margin-bottom:18px; overflow-x:auto; }
        .muted { color:var(--muted); font-size:13px; }
        table { width:100%; border-collapse:collapse; min-width:900px; }
        th,td { padding:13px 11px; text-align:left; border-bottom:1px solid var(--border); font-size:13px; vertical-align:top; }
        th { color:#9fcdf2; background:#17263a; }
        button,.link { display:inline-block; border:1px solid #328fdf; border-radius:6px; padding:9px 13px; background:#176fc1; color:white; font-weight:bold; cursor:pointer; text-decoration:none; font-size:12px; }
        button:hover,.link:hover { background:#2588df; }
        .secondary { background:#172a40; border-color:#315577; }
        .status { font-weight:bold; }
        .ACTIVE { color:var(--red); } .ACKNOWLEDGED { color:var(--yellow); } .RESOLVED { color:var(--green); }
        .actions { display:flex; gap:7px; flex-wrap:wrap; }
        footer { text-align:center; color:#647990; padding:25px; font-size:12px; }
        @media(max-width:700px) { .container { padding:18px 12px; } header { padding:20px; } }
      </style>
    </head>
    <body>
      <header>
        <h1>SCADA Incident Management</h1>
        <p>Security event tracking, acknowledgement, investigation and recovery</p>
      </header>
      <div class="container">
        <div class="panel">
          <h2>Incident Register</h2>
          <p class="muted">Signed in as {{ session.get("username") }} — {{ session.get("role") }}.
          Operators can acknowledge incidents. Administrators can resolve incidents after investigation.</p>
          <a class="link secondary" href="/">Return to Dashboard</a>
        </div>
        <div class="panel">
          <table>
            <thead><tr>
              <th>ID</th><th>Incident</th><th>Affected component</th>
              <th>Original value</th><th>Displayed manipulated value</th>
              <th>Status</th><th>Detected</th><th>Acknowledgement</th>
              <th>Resolution</th><th>Actions</th>
            </tr></thead>
            <tbody>
            {% for item in incidents %}
              <tr>
                <td>#{{ item['id'] }}</td>
                <td>{{ item['incident_type'] }}</td>
                <td>{{ item['affected_component'] }}</td>
                <td>{{ item['original_value'] }}</td>
                <td>{{ item['manipulated_value'] }}</td>
                <td class="status {{ item['status'] }}">{{ item['status'] }}</td>
                <td>{{ item['detected_at'] }}</td>
                <td>
                  {% if item['acknowledged_by'] %}
                    {{ item['acknowledged_by'] }}<br><span class="muted">{{ item['acknowledged_at'] }}</span>
                  {% else %}—{% endif %}
                </td>
                <td>
                  {% if item['resolved_by'] %}
                    {{ item['resolved_by'] }}<br><span class="muted">{{ item['resolved_at'] }}</span>
                  {% else %}—{% endif %}
                </td>
                <td><div class="actions">
                  {% if session.get("role") in ["Operator", "Administrator"] and item['status'] == "ACTIVE" %}
                    <form method="POST" action="/incidents/{{ item['id'] }}/acknowledge">
                      <button type="submit">Acknowledge</button>
                    </form>
                  {% endif %}
                  {% if session.get("role") == "Administrator" and item['status'] in ["ACTIVE", "ACKNOWLEDGED"] %}
                    <form method="POST" action="/incidents/{{ item['id'] }}/resolve"
                      onsubmit="return confirm('Confirm this incident has been investigated and can be marked resolved?');">
                      <button type="submit">Resolve</button>
                    </form>
                  {% endif %}
                </div></td>
              </tr>
            {% else %}
              <tr><td colspan="10">No incidents have been recorded.</td></tr>
            {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
      <footer>SCADA Traffic Monitoring System | Security Incident Register</footer>
    </body>
    </html>
    """, incidents=incidents)


@app.route("/incidents/<int:incident_id>/acknowledge", methods=["POST"])
def acknowledge_incident(incident_id):
    if "username" not in session:
        return redirect(url_for("login"))

    if session.get("role") not in ("Operator", "Administrator"):
        return "Access Denied", 403

    connection = sqlite3.connect(DATABASE)
    row = connection.execute(
        "SELECT status FROM incidents WHERE id = ?", (incident_id,)
    ).fetchone()

    if row is None:
        connection.close()
        return "Incident not found", 404

    if row[0] == "ACTIVE":
        now = datetime.now().isoformat(timespec="seconds")
        connection.execute(
            """UPDATE incidents SET status='ACKNOWLEDGED',
               acknowledged_by=?, acknowledged_at=? WHERE id=?""",
            (session["username"], now, incident_id)
        )
        connection.commit()
        record_audit_event(
            session["username"], session["role"], "INCIDENT_ACKNOWLEDGED",
            f"Incident #{incident_id} acknowledged"
        )

    connection.close()
    return redirect(url_for("incident_management"))


@app.route("/incidents/<int:incident_id>/resolve", methods=["POST"])
def resolve_incident(incident_id):
    if "username" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "Administrator":
        return "Access Denied: Administrator privileges required.", 403

    connection = sqlite3.connect(DATABASE)
    row = connection.execute(
        "SELECT status FROM incidents WHERE id = ?", (incident_id,)
    ).fetchone()

    if row is None:
        connection.close()
        return "Incident not found", 404

    if row[0] in ("ACTIVE", "ACKNOWLEDGED"):
        now = datetime.now().isoformat(timespec="seconds")
        connection.execute(
            """UPDATE incidents SET status='RESOLVED',
               resolved_by=?, resolved_at=? WHERE id=?""",
            (session["username"], now, incident_id)
        )
        connection.commit()
        record_audit_event(
            session["username"], session["role"], "INCIDENT_RESOLVED",
            f"Incident #{incident_id} investigated and marked resolved by administrator"
        )

    connection.close()
    return redirect(url_for("incident_management"))


@app.route("/logout")
def logout():
    session.clear()

    return redirect(url_for("login"))


@app.route("/test-incidents")
def test_incidents():
    if "username" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "Administrator":
        return "Access Denied", 403

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    incidents = connection.execute(
        "SELECT * FROM incidents ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return render_template_string("""
        <h1>Recorded Security Incidents</h1>
        {% for incident in incidents %}
            <hr>
            <p>Incident ID: {{ incident['id'] }}</p>
            <p>Type: {{ incident['incident_type'] }}</p>
            <p>Component: {{ incident['affected_component'] }}</p>
            <p>Original: {{ incident['original_value'] }}</p>
            <p>Manipulated: {{ incident['manipulated_value'] }}</p>
            <p>Status: {{ incident['status'] }}</p>
            <p>Detected: {{ incident['detected_at'] }}</p>
        {% else %}
            <p>No incidents recorded.</p>
        {% endfor %}
        <a href="/">Return to Dashboard</a>
    """, incidents=incidents)


if __name__ == "__main__":
    app.run(
        debug=True,
        ssl_context=(
            "certificates/server-cert.pem",
            "certificates/server-key.pem"
        )
    )
