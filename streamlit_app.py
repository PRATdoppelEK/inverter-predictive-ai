"""
Inverter Predictive AI: Streamlit demo
Self-contained app (numpy, pandas, altair and streamlit only)

Demonstrates:
    - Health scoring for DC-link capacitor, IGBT module, fan and insulation
    - One year of synthetic sensor history for a 20-unit fleet, where each
      part wears for its own reasons (age, heat, load, dust, humidity)
    - A trend forecast, checked against a "nothing changes" baseline

All data is synthetic. The scores are hand-weighted formulas, not trained models.

Author: Prateek Gaur
Project: inverter-predictive-ai
"""

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Inverter Predictive AI",
    page_icon="⚡",
    layout="wide",
)

st.markdown("""
<style>
    .alert-p0, .alert-p1, .alert-p2, .alert-ok {
        color:#1f2937; padding:10px 14px; border-radius:4px; margin:4px 0; }
    .alert-p0 { background:#fee2e2; border-left:4px solid #dc2626; }
    .alert-p1 { background:#ffedd5; border-left:4px solid #ea580c; }
    .alert-p2 { background:#fef9c3; border-left:4px solid #ca8a04; }
    .alert-ok { background:#dcfce7; border-left:4px solid #16a34a; }
</style>
""", unsafe_allow_html=True)

# ── Health scoring functions ──────────────────────────────────────────────────

def capacitor_health(esr_mohm, cap_uf, ripple_a, temp_c, nominal_cap=1000):
    esr_s   = max(0, 100 - 90 * max(0, esr_mohm - 5) / 15)
    cap_loss= max(0, (nominal_cap - cap_uf) / nominal_cap * 100)
    cap_s   = max(0, 100 - 90 * max(0, cap_loss - 5) / 20)
    rip_s   = max(0, 100 - 90 * max(0, ripple_a - 8) / 10)
    tmp_s   = max(0, 100 - 95 * max(0, temp_c - 45) / 30)
    score   = 0.40*esr_s + 0.30*cap_s + 0.20*rip_s + 0.10*tmp_s
    return round(np.clip(score, 0, 100), 1)

def igbt_health(tj_c, sw_loss_w, rth_jc, vce_v):
    tj_s  = max(0, 100 - 95 * max(0, tj_c - 100) / 50)
    sw_s  = max(0, 100 - 95 * max(0, sw_loss_w - 120) / 160)
    rth_s = max(0, 100 - 95 * max(0, rth_jc - 0.15) / 0.17)
    vce_s = max(0, 100 - 90 * max(0, vce_v - 1.8) / 0.7)
    score = 0.35*tj_s + 0.30*sw_s + 0.25*rth_s + 0.10*vce_s
    return round(np.clip(score, 0, 100), 1)

def fan_health(rpm, vibration, current, bearing_temp, nominal_rpm=2800):
    rpm_s  = max(0, 100 - 95 * max(0, nominal_rpm - rpm) / 600)
    vib_s  = max(0, 100 - 95 * max(0, vibration - 2.0) / 5.1)
    cur_s  = max(0, 100 - 90 * max(0, current - 1.2) / 0.7)
    btmp_s = max(0, 100 - 95 * max(0, bearing_temp - 40) / 40)
    score  = 0.35*rpm_s + 0.35*vib_s + 0.20*cur_s + 0.10*btmp_s
    return round(np.clip(score, 0, 100), 1)

def insulation_health(ir_mohm, leakage_ma, pi):
    ir_s   = max(0, 100 - 95 * max(0, 100 - ir_mohm) / 90)
    leak_s = max(0, 100 - 95 * max(0, leakage_ma - 2) / 28)
    pi_s   = max(0, 100 - 95 * max(0, 4.0 - pi) / 3.0)
    score  = 0.45*ir_s + 0.35*leak_s + 0.20*pi_s
    return round(np.clip(score, 0, 100), 1)

def overall_health(cap_h, igbt_h, fan_h, ins_h):
    weighted = 0.30*cap_h + 0.35*igbt_h + 0.20*fan_h + 0.15*ins_h
    minimum  = min(cap_h, igbt_h, fan_h, ins_h)
    return round(0.7*weighted + 0.3*minimum, 1)

def get_priority(health):
    if health < 30:  return "P0", "🔴 CRITICAL"
    if health < 50:  return "P1", "🟠 HIGH"
    if health < 70:  return "P2", "🟡 WARNING"
    if health < 85:  return "P3", "🔵 MONITOR"
    return "P4", "✅ OK"

# ── Synthetic fleet ───────────────────────────────────────────────────────────

DAYS = 365
ACTION_LIMIT = 50          # below this a unit is P1 or P0
PARTS = {"cap": "Capacitor", "igbt": "IGBT", "fan": "Fan", "ins": "Insulation"}
MODES = {
    "cap": "Capacitor ageing",
    "igbt": "Thermal fatigue",
    "fan": "Fan bearing wear",
    "ins": "Insulation breakdown",
}
ACTIONS = {
    "cap": "Measure ESR on site, order a DC-link capacitor bank",
    "igbt": "Check heatsink and thermal paste, plan a module swap",
    "fan": "Replace the fan, clean the air filters",
    "ins": "Check for moisture, repeat the insulation test",
}
# Illustrative site conditions; 1.0 = average
SITES = {
    "Rajasthan":   {"heat": 1.25, "dust": 1.45, "humidity": 0.70},
    "Gujarat":     {"heat": 1.15, "dust": 1.15, "humidity": 1.10},
    "Maharashtra": {"heat": 1.00, "dust": 0.95, "humidity": 1.15},
    "Karnataka":   {"heat": 0.90, "dust": 0.85, "humidity": 0.95},
    "Tamil Nadu":  {"heat": 1.05, "dust": 0.80, "humidity": 1.45},
}


def part_scores(wear):
    """Turn the wear of each part (0 = new, 1 = worn out) into readings and score them."""
    c, i, f, n = (float(np.clip(wear[p], 0, 1)) for p in PARTS)
    return {
        "cap":  capacitor_health(5 + 20*c, 1000 - 250*c, 8 + 12*c, 45 + 30*c),
        "igbt": igbt_health(95 + 55*i, 120 + 160*i, 0.15 + 0.17*i, 1.8 + 0.7*i),
        "fan":  fan_health(2800 - 600*f, 1.5 + 5.5*f, 1.2 + 0.7*f, 35 + 45*f),
        "ins":  insulation_health(100 - 90*n, 2 + 48*n, 4.0 - 3.0*n),
    }


@st.cache_data
def generate_history():
    """One year of daily health scores for 20 units, one row per unit and day."""
    rng = np.random.default_rng(42)
    models = ["PCS-50kW", "PCS-100kW", "PCS-250kW", "PCS-500kW"]
    rows = []
    for u in range(20):
        site = list(SITES)[u % len(SITES)]
        env = SITES[site]
        model = str(rng.choice(models))
        age = rng.uniform(1.5, 11.0)            # years in service
        load = rng.uniform(0.7, 1.3)
        fan_age = min(age, rng.uniform(0.4, 5.0))   # fans are replaced more often
        luck = dict(zip(PARTS, rng.lognormal(0.0, 0.35, 4)))
        # wear today: years in service / typical life, sped up by the site and the load
        today = {
            "cap":  age / 17 * env["heat"] * load * luck["cap"],
            "igbt": age / 17 * env["heat"]**0.5 * load**2 * luck["igbt"],
            "fan":  fan_age / 7 * env["dust"] * luck["fan"],
            "ins":  age / 26 * env["humidity"]**1.5 * luck["ins"],
        }
        years = {"cap": age, "igbt": age, "fan": fan_age, "ins": age}
        noise = dict.fromkeys(PARTS, 0.0)
        for d in range(DAYS):
            back = (DAYS - 1 - d) / 365
            wear = {}
            for p in PARTS:
                noise[p] = 0.8 * noise[p] + rng.normal(0, 0.006)
                if years[p] > back:
                    level = min(today[p], 0.97) * ((years[p] - back) / years[p]) ** 1.8
                else:
                    level = 0.75      # the old fan, before it was replaced
                wear[p] = level + noise[p]
            s = part_scores(wear)
            rows.append({
                "unit_id": f"INV-{u+1:03d}", "model": model, "site": site,
                "age_years": round(age, 1), "day": d - DAYS + 1, **s,
                "health": overall_health(*s.values()),
            })
    return pd.DataFrame(rows)


def forecast(health, days_ahead, window=60):
    """Straight line through the last `window` days, extended `days_ahead`."""
    y = np.asarray(health, dtype=float)[-window:]
    slope, start = np.polyfit(np.arange(len(y)), y, 1)
    return float(np.clip(start + slope * (len(y) - 1 + days_ahead), 0, 100))


def days_to_limit(health, limit=ACTION_LIMIT, horizon=365):
    """Days until the trend reaches the limit; 0 = already there, None = not within a year."""
    if np.mean(np.asarray(health, dtype=float)[-7:]) < limit:
        return 0
    for d in range(1, horizon + 1):
        if forecast(health, d) < limit:
            return d
    return None


@st.cache_data
def fleet_today():
    """The current state of every unit, worst first."""
    units = []
    for unit_id, h in generate_history().groupby("unit_id"):
        now = h.iloc[-1]
        weakest = min(PARTS, key=lambda p: now[p])
        pri, label = get_priority(now["health"])
        left = days_to_limit(h["health"])
        units.append({
            "unit_id": unit_id, "model": now["model"], "site": now["site"],
            "age_years": now["age_years"], "health": now["health"],
            "change_90d": round(h["health"].iloc[-7:].mean() - h["health"].iloc[-97:-90].mean(), 1),
            "priority": pri, "label": label, "weakest": weakest,
            "failure_mode": MODES[weakest] if now["health"] < 70 else "None",
            "action": ACTIONS[weakest] if now["health"] < 70 else "Next normal service",
            "days_left": left, **{p: now[p] for p in PARTS},
        })
    return pd.DataFrame(units).sort_values("health").reset_index(drop=True)


@st.cache_data
def check_forecast(days_ahead=60):
    """Forecast today's health from data that ends `days_ahead` days ago."""
    rows = []
    for unit_id, h in generate_history().groupby("unit_id"):
        known = h["health"].iloc[:-days_ahead]
        actual = h["health"].iloc[-7:].mean()
        rows.append({
            "unit_id": unit_id, "actual": actual,
            "trend": forecast(known, days_ahead),
            "no_change": known.iloc[-7:].mean(),
        })
    r = pd.DataFrame(rows)
    return {
        "trend": float((r["trend"] - r["actual"]).abs().mean()),
        "no_change": float((r["no_change"] - r["actual"]).abs().mean()),
        "table": r,
    }


history = generate_history()
fleet_df = fleet_today()

PRIORITY_COLOURS = alt.Scale(
    domain=["P0", "P1", "P2", "P3", "P4"],
    range=["#dc2626", "#ea580c", "#ca8a04", "#3b82f6", "#16a34a"],
)


def days_text(days):
    return "now" if days == 0 else "in over a year" if days is None or np.isnan(days) else f"in about {int(days)} days"


def action_card(r):
    css = {"P0": "alert-p0", "P1": "alert-p1"}.get(r["priority"], "alert-p2")
    limit = "" if r["days_left"] == 0 else f' Reaches the service limit {days_text(r["days_left"])}.'
    st.markdown(
        f'<div class="{css}"><strong>{r["unit_id"]}</strong> · {r["site"]} · '
        f'{r["label"]} · health {r["health"]:.0f}%<br>'
        f'<strong>{r["failure_mode"]}</strong>: {r["action"]}.{limit}</div>',
        unsafe_allow_html=True,
    )


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## ⚡ Inverter Predictive AI")
    st.caption("Demo with synthetic data")
    page = st.radio("Page", ["Fleet", "Unit history", "Try your own readings", "How it works"])
    st.markdown("---")
    st.markdown("[Author: Prateek Gaur](https://github.com/PRATdoppelEK)")

# ── Page: Fleet ───────────────────────────────────────────────────────────────

if page == "Fleet":
    st.markdown("# Which inverters need attention first?")
    st.caption("20 synthetic solar inverters at five sites in India, scored from one year of simulated sensor data.")

    sites = st.multiselect("Sites", list(SITES), placeholder="All sites")
    view = fleet_df[fleet_df["site"].isin(sites)] if sites else fleet_df

    urgent = view[view["priority"].isin(["P0", "P1"])]
    soon = view[(view["days_left"] > 0) & (view["days_left"] <= 180)]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Units", len(view))
    c2.metric("Need service now", len(urgent), help="Priority P0 or P1: health below 50")
    c3.metric("Next 6 months", len(soon), help="Trend reaches health 50 within 180 days")
    c4.metric("Average health", f"{view['health'].mean():.0f}%")

    st.markdown("### Action list")
    if urgent.empty:
        st.success("No unit at these sites needs service now.")
    for _, r in urgent.iterrows():
        action_card(r)
    planned = view[view["priority"] == "P2"]
    if not planned.empty:
        with st.expander(f"Plan ahead: {len(planned)} more units"):
            for _, r in planned.iterrows():
                action_card(r)

    st.markdown("### Which part is the problem?")
    st.caption("Health of each part, worst unit at the top. Red means worn.")
    parts = view.melt(id_vars="unit_id", value_vars=list(PARTS), var_name="part", value_name="score")
    parts["part"] = parts["part"].map(PARTS)
    base = alt.Chart(parts).encode(
        x=alt.X("part:N", title=None, sort=list(PARTS.values()),
                axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("unit_id:N", title=None, sort=list(view["unit_id"])),
    )
    cells = base.mark_rect().encode(
        color=alt.Color("score:Q", title="Health %",
                        scale=alt.Scale(domain=[0, 50, 100], range=["#b91c1c", "#fde68a", "#15803d"])),
        tooltip=["unit_id", "part", alt.Tooltip("score:Q", format=".0f")],
    )
    numbers = base.mark_text(fontSize=12).encode(
        text=alt.Text("score:Q", format=".0f"),
        color=alt.condition("datum.score < 25 || datum.score > 80", alt.value("white"), alt.value("#1f2937")),
    )
    st.altair_chart((cells + numbers).properties(height=max(120, 26 * len(view))))

    st.markdown("### Health by age")
    st.caption("Older units are usually worse, but heat, load, dust and humidity matter too.")
    st.altair_chart(alt.Chart(view).mark_circle(size=160, opacity=0.9).encode(
        x=alt.X("age_years:Q", title="Years in service"),
        y=alt.Y("health:Q", title="Overall health %", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("priority:N", title="Priority", scale=PRIORITY_COLOURS),
        tooltip=["unit_id", "site", "model", "health", "failure_mode"],
    ).properties(height=320))

    with st.expander("All units as a table"):
        table = view[["unit_id", "site", "model", "age_years", "health", "change_90d",
                      "priority", "failure_mode", *PARTS]]
        st.dataframe(table, hide_index=True, column_config={
            "unit_id": "Unit", "site": "Site", "model": "Model", "age_years": "Age (years)",
            "health": st.column_config.ProgressColumn("Health %", min_value=0, max_value=100, format="%.0f"),
            "change_90d": "Change in 90 days", "priority": "Priority", "failure_mode": "Likely fault",
            **PARTS,
        })

# ── Page: Unit history ────────────────────────────────────────────────────────

elif page == "Unit history":
    st.markdown("# How did this unit get here?")
    # open with a unit that is still running but will reach the limit soon
    due = fleet_df[fleet_df["days_left"] > 0]["days_left"]
    unit = st.selectbox("Unit (worst first)", fleet_df["unit_id"],
                        index=int(due.idxmin()) if len(due) else 0)
    now = fleet_df.set_index("unit_id").loc[unit]
    h = history[history["unit_id"] == unit]

    st.caption(f"{now['model']} · {now['site']} · {now['age_years']} years in service")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Health today", f"{now['health']:.0f}%", f"{now['change_90d']:+.0f} points in 90 days")
    c2.metric("Priority", now["priority"])
    c3.metric("Weakest part", PARTS[now["weakest"]])
    c4.metric("Service limit", days_text(now["days_left"]).removeprefix("in ").replace("about ", "").replace("now", "Reached").replace("over a", "Over a"),
              help="When the trend of the last 60 days reaches health 50")

    st.markdown("### Overall health and forecast")
    ahead = np.arange(0, 121, 5)
    future = pd.DataFrame({"day": ahead, "health": [forecast(h["health"], int(d)) for d in ahead]})
    x = alt.X("day:Q", title="Days from today", scale=alt.Scale(nice=False))
    y = alt.Y("health:Q", title="Overall health %", scale=alt.Scale(domain=[0, 100]))
    past_line = alt.Chart(h).mark_line(color="#2563eb").encode(x=x, y=y)
    next_line = alt.Chart(future).mark_line(color="#2563eb", strokeDash=[6, 5]).encode(x=x, y=y)
    limit = alt.Chart(pd.DataFrame({"y": [ACTION_LIMIT]})).mark_rule(color="#dc2626").encode(y="y:Q")
    st.altair_chart((past_line + next_line + limit).properties(height=320))
    st.caption("Solid: last year. Dashed: trend of the last 60 days, extended. Red line: service limit.")

    st.markdown("### Health of each part")
    parts = h.melt(id_vars="day", value_vars=list(PARTS), var_name="part", value_name="score")
    parts["part"] = parts["part"].map(PARTS)
    st.altair_chart(alt.Chart(parts).mark_line().encode(
        x=x, y=alt.Y("score:Q", title="Health %", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("part:N", title=None, sort=list(PARTS.values()), scale=alt.Scale(
            domain=list(PARTS.values()), range=["#7c3aed", "#ea580c", "#0891b2", "#4d7c0f"])),
    ).properties(height=320))
    if now["health"] < 70:
        st.info(f"Suggested next step: {now['action']}.")

# ── Page: Try your own readings ───────────────────────────────────────────────

elif page == "Try your own readings":
    st.markdown("# Try your own readings")
    st.markdown("Move the sliders to see how each reading changes the health scores and the priority.")
    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### ⚡ DC-link Capacitor")
        esr     = st.slider("ESR (mΩ)",            5.0,  25.0,  8.5,  0.1)
        cap_uf  = st.slider("Capacitance (μF)",   750.0,1000.0,980.0, 5.0)
        ripple  = st.slider("Ripple Current (A)",   5.0,  20.0,  9.5,  0.1)
        cap_temp= st.slider("Capacitor Temp (°C)", 30.0,  80.0, 48.0,  0.5)

        st.markdown("### 💨 Cooling Fan")
        rpm       = st.slider("Fan RPM",          2100.0, 2900.0, 2750.0, 10.0)
        vibration = st.slider("Vibration (mm/s)",    0.5,    9.0,    1.8,  0.1)
        fan_curr  = st.slider("Fan Current (A)",     0.8,    2.0,    1.25, 0.05)
        bear_temp = st.slider("Bearing Temp (°C)",  25.0,   90.0,   42.0,  0.5)

    with col2:
        st.markdown("### 🔥 IGBT Module")
        tj      = st.slider("Junction Temp (°C)",   60.0, 155.0, 105.0,  0.5)
        sw_loss = st.slider("Switching Loss (W)",   80.0, 300.0, 142.0,  1.0)
        rth     = st.slider("Rth_jc (K/W)",         0.13,   0.36,   0.162, 0.001)
        vce     = st.slider("Vce_on (V)",            1.6,    2.6,    1.85,  0.01)

        st.markdown("### 🛡️ Insulation")
        ir_val  = st.slider("IR Value (MΩ)",         5.0,  110.0,  88.0,  1.0)
        leakage = st.slider("Leakage Current (mA)",  1.0,   50.0,   3.5,  0.1)
        pi_val  = st.slider("Polarization Index",    0.5,    4.5,   3.5,  0.1)

    # Calculate scores
    cap_h  = capacitor_health(esr, cap_uf, ripple, cap_temp)
    igbt_h = igbt_health(tj, sw_loss, rth, vce)
    fan_h  = fan_health(rpm, vibration, fan_curr, bear_temp)
    ins_h  = insulation_health(ir_val, leakage, pi_val)
    ov_h   = overall_health(cap_h, igbt_h, fan_h, ins_h)
    pri, label = get_priority(ov_h)

    st.markdown("---")
    st.markdown("### 📊 Assessment Results")

    c1,c2,c3,c4,c5 = st.columns(5)
    with c1: st.metric("Overall Health",  f"{ov_h}%")
    with c2: st.metric("⚡ Capacitor",    f"{cap_h}%")
    with c3: st.metric("🔥 IGBT",         f"{igbt_h}%")
    with c4: st.metric("💨 Fan",          f"{fan_h}%")
    with c5: st.metric("🛡️ Insulation",   f"{ins_h}%")

    css = ("alert-p0" if pri=="P0" else "alert-p1" if pri=="P1"
           else "alert-p2" if pri=="P2" else "alert-ok")
    st.markdown(
        f'<div class="{css}"><strong>{label}</strong> — '
        f'overall health {ov_h}%</div>',
        unsafe_allow_html=True
    )

    # Component bar chart
    comp_df = pd.DataFrame({
        "Component": ["Capacitor","IGBT","Fan","Insulation"],
        "Health (%)": [cap_h, igbt_h, fan_h, ins_h],
    }).set_index("Component")
    st.bar_chart(comp_df, color="#2563eb")

    # Recommendations
    st.markdown("### 📋 Recommendations")
    recs = []
    if esr > 12:    recs.append(f"⚠️ ESR = {esr}mΩ — capacitor aging, plan replacement")
    if tj > 125:    recs.append(f"🔥 Tj = {tj}°C — reduce switching frequency or improve heatsink")
    if vibration>4.5: recs.append(f"💨 Vibration = {vibration} mm/s — bearing wear, schedule replacement")
    if ir_val < 50: recs.append(f"🛡️ IR = {ir_val}MΩ — insulation degraded, inspect for moisture")
    if rth > 0.25:  recs.append(f"🔥 Rth_jc = {rth} K/W — thermal paste degraded, inspect mounting")
    if not recs:    recs.append("✅ All parameters within normal range — continue standard monitoring")
    for rec in recs:
        st.markdown(f"• {rec}")

# ── Page: How it works ────────────────────────────────────────────────────────

elif page == "How it works":
    st.markdown("# How it works")
    result = check_forecast()
    st.markdown("""
1. **Simulated wear.** Each part ages for its own reasons: heat and load for capacitor and
   IGBT, dust for the fan, humidity for the insulation.
2. **Health scores.** Readings such as ESR, junction temperature, vibration and insulation
   resistance become a score from 0 to 100, using hand-weighted formulas.
3. **Overall health** = 70% weighted average + 30% weakest part, so one bad part is not hidden.
4. **Forecast.** A straight line through the last 60 days shows when a unit reaches the service limit.
""")

    st.markdown("### Is the forecast better than guessing?")
    st.markdown("Test: predict today's health using only data that ends 60 days ago.")
    c1, c2 = st.columns(2)
    c1.metric("Average error, trend forecast", f"{result['trend']:.1f} points")
    c2.metric("Average error, \"nothing changes\"", f"{result['no_change']:.1f} points")

    st.markdown("### Limits of this demo")
    st.markdown("""
- All data is synthetic. Good results here do not prove that real failures are predicted.
- Wear is simulated as a smooth curve, which makes the forecast test easier than real life.
- The scores are engineering rules, not a trained machine-learning model.
- Site conditions and part lifetimes are illustrative assumptions, not measurements.
- Next step with real data: check the scores against service records, then train a model
  and compare it with these rules.
""")

    st.markdown("### Priorities")
    st.markdown("""
| Priority | Health | Response |
|---|---|---|
| 🔴 P0 | below 30 | Same day, stop the unit |
| 🟠 P1 | 30 to 49 | Service within 48 hours |
| 🟡 P2 | 50 to 69 | Plan within 2 weeks |
| 🔵 P3 | 70 to 84 | Check at next visit |
| ✅ P4 | 85 and above | Normal monitoring |
""")

st.markdown("---")
st.caption("inverter-predictive-ai · Prateek Gaur · Synthetic data")
