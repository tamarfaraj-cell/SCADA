(* Traffic light controller, Student 1
   Structured Text for OpenPLC

   Phases (30 s cycle):
     0 NS green 10 s | 1 NS yellow 3 s | 2 all red 2 s
     3 EW green 10 s | 4 EW yellow 3 s | 5 all red 2 s

   Modbus contract:
     Coils:  0 NS_Red, 1 NS_Yellow, 2 NS_Green, 3 EW_Red, 4 EW_Yellow, 5 EW_Green, 6 Manual
     Holding registers: 0 Phase, 1 Time_Left
*)

PROGRAM traffic_light
VAR
  stage : INT := 0;
  pt : TIME := T#10S;
  timer : TON;
  advance : BOOL := FALSE;
END_VAR

VAR
  NS_Red AT %QX100.0 : BOOL;
  NS_Yellow AT %QX100.1 : BOOL;
  NS_Green AT %QX100.2 : BOOL;
  EW_Red AT %QX100.3 : BOOL;
  EW_Yellow AT %QX100.4 : BOOL;
  EW_Green AT %QX100.5 : BOOL;
  Manual AT %QX100.6 : BOOL;
  Phase AT %QW100 : INT;
  Time_Left AT %QW101 : INT;
END_VAR

(* Duration of the current stage *)
IF stage = 0 OR stage = 3 THEN
  pt := T#10S;
ELSIF stage = 1 OR stage = 4 THEN
  pt := T#3S;
ELSE
  pt := T#2S;
END_IF;

(* Timer runs unless manual mode is on; it restarts for one scan after each change *)
timer(IN := NOT Manual AND NOT advance, PT := pt);

IF timer.Q AND NOT advance THEN
  stage := (stage + 1) MOD 6;
  advance := TRUE;
ELSE
  advance := FALSE;
END_IF;

(* Light outputs *)
NS_Red    := NOT (stage = 0 OR stage = 1);
NS_Yellow := (stage = 1);
NS_Green  := (stage = 0);
EW_Red    := NOT (stage = 3 OR stage = 4);
EW_Yellow := (stage = 4);
EW_Green  := (stage = 3);

(* Status registers *)
Phase     := stage;
Time_Left := TIME_TO_INT(pt) - TIME_TO_INT(timer.ET);

END_PROGRAM

CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0 (INTERVAL := T#50ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : traffic_light;
  END_RESOURCE
END_CONFIGURATION
