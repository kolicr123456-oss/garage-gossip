"""Recurring cast. Edit colours, voices and proportions here.
Units are relative to the car's width (1.0)."""

CAST = {
    "rusty": dict(
        model="'03 COROLLA", name="RUSTY", plate="300K MI", voice="am_michael*0.7+am_fenrir*0.3", pitch=0.0, speed=1.0,
        color=(0.86, 0.78, 0.60), tag=(0.80, 0.55, 0.25),
        body_h=0.34, lift=0.07, cabin_h=0.30, cabin_wb=0.84, cabin_wt=0.62,
        wheel_w=0.17, wheel_h=0.14, eye_rx=0.105, eye_ry=0.085, mouth_w=0.38,
        extras=["rust", "dent"],
    ),
    "volt": dict(
        model="TESLA MODEL 3", name="VOLT", plate="NO GAS", voice="am_puck", pitch=0.5, speed=1.08,
        color=(0.93, 0.95, 0.97), tag=(0.15, 0.75, 0.95),
        body_h=0.30, lift=0.06, cabin_h=0.30, cabin_wb=0.86, cabin_wt=0.56,
        wheel_w=0.15, wheel_h=0.13, eye_rx=0.12, eye_ry=0.06, mouth_w=0.46,
        extras=["lightbar"],
    ),
    "dave": dict(
        model="LIFTED RAM", name="BIG DAVE", plate="LIFTED", voice="am_fenrir*0.6+am_onyx*0.4", pitch=-1.5, speed=1.0,
        color=(0.15, 0.17, 0.20), tag=(0.95, 0.35, 0.20),
        body_h=0.40, lift=0.24, cabin_h=0.30, cabin_wb=0.84, cabin_wt=0.72,
        wheel_w=0.22, wheel_h=0.30, eye_rx=0.10, eye_ry=0.08, mouth_w=0.52,
        extras=["roofbar", "bullbar"],
    ),
    "brenda": dict(
        model="HONDA ODYSSEY", name="BRENDA", plate="MOMVAN", voice="af_bella*0.6+af_heart*0.4", pitch=0.0, speed=1.05,
        color=(0.52, 0.62, 0.72), tag=(0.75, 0.45, 0.85),
        body_h=0.36, lift=0.08, cabin_h=0.40, cabin_wb=0.90, cabin_wt=0.78,
        wheel_w=0.16, wheel_h=0.14, eye_rx=0.10, eye_ry=0.085, mouth_w=0.40,
        extras=["roofrack", "babysign"],
    ),
    "turbo": dict(
        model="SUBARU WRX", name="TURBO", plate="2FAST", voice="am_puck*0.5+am_liam*0.5", pitch=2.0, speed=1.05,
        color=(0.98, 0.78, 0.10), tag=(0.98, 0.78, 0.10),
        body_h=0.24, lift=0.015, cabin_h=0.22, cabin_wb=0.74, cabin_wt=0.50,
        wheel_w=0.17, wheel_h=0.12, eye_rx=0.12, eye_ry=0.065, mouth_w=0.50,
        extras=["spoiler", "stripes", "splitter"],
    ),
    "al": dict(
        model="NISSAN ALTIMA", name="AL", plate="NO BLNKR", voice="am_echo*0.6+am_adam*0.4", pitch=1.0, speed=1.12,
        color=(0.50, 0.53, 0.58), tag=(0.85, 0.15, 0.20),
        body_h=0.28, lift=0.05, cabin_h=0.27, cabin_wb=0.82, cabin_wt=0.54,
        wheel_w=0.16, wheel_h=0.13, eye_rx=0.115, eye_ry=0.06, mouth_w=0.44,
        extras=["tint", "donut", "dent"],
    ),
    # off-screen voices (caption tag only, not drawn)
    "ai": dict(name="CAR AI", plate="", voice="bf_emma", pitch=0.5, speed=1.0,
               tag=(0.20, 0.70, 0.90), offscreen=True),
    "joe": dict(name="MECHANIC JOE", plate="", voice="am_michael*0.5+am_eric*0.5", pitch=-2.0, speed=1.0,
                tag=(0.35, 0.38, 0.42), offscreen=True),
}
