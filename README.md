# inverter-predictive-ai ⚡

> **Predictive maintenance demo for solar inverters: which unit needs service, why, and when**
> DC-link Capacitor Aging · IGBT Thermal Trends · Fan Bearing Health · Insulation Monitoring

---

## 🌐 Live Demo

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://inverter-predictive-ai-hcopvamifmfhgdxawjq4n8.streamlit.app/)

> Try it now — no installation required. See which of 20 synthetic inverters need service, which part is failing, and when the next ones will follow.

---

## 🎯 What This Is

A predictive-maintenance concept for solar inverters and Power Conversion Systems (PCS): four weighted health scores (capacitor ageing, IGBT thermal stress, fan bearing health, insulation resistance) combine into a fleet-wide priority view, so a field team can see which units need attention before they fail — not after.

Built for the Indian solar + BESS market context; directly applicable to 50kW–500kW inverter fleets across Rajasthan, Gujarat, Maharashtra, Karnataka, and Tamil Nadu.

This repo is the **Streamlit Cloud deployment** (`streamlit_app.py`) — a single, self-contained app with synthetic fleet data and scoring logic built in, so the live demo above needs no setup. See "How the live demo actually works" below for the exact, honest architecture.

---

## 📸 Screenshots

### Fleet Health Dashboard
![Fleet Dashboard](screenshots/fleet_dashboard.png)

### Health of Every Part, and Health by Age
![Alert Breakdown](screenshots/alert_breakdown.png)

### One Unit: a Year of History and the Forecast
![Unit Drilldown](screenshots/unit_drilldown.png)

---

## ⚡ The Business Case

| Metric | Value | Status |
|---|---|---|
| Average unplanned failure cost | ₹2–5 lakh per incident | Industry reference figure, not measured in this repo |
| Detection lead time | 2–4 weeks before failure | Illustrative target for this kind of scoring approach |
| False positive rate, root-cause accuracy | Not yet measured | This deployment hasn't been benchmarked against real failure data — see "Honest framing" below |

---

## 🏗️ How the live demo actually works

```
20 synthetic inverters at 5 sites, 365 days of history (fixed random seed)
        ↓
Each part wears for its own reasons: heat and load (capacitor, IGBT),
dust (fan), humidity (insulation), plus age and random variation
        ↓
4 weighted health-scoring functions, pure NumPy (no trained ML model in this deployment):
  • Capacitor ageing   — weighted from ESR, capacitance loss, ripple current, temperature
  • IGBT thermal       — weighted from junction temp, switching losses, thermal resistance, Vce
  • Fan health          — weighted from RPM, vibration, current, bearing temperature
  • Insulation          — weighted from IR value, leakage current, polarization index
        ↓
Overall health = 0.7 × weighted average + 0.3 × weakest component
        ↓
Priority bucket: P0 (<30, critical) → P1 (<50) → P2 (<70) → P3 (<85) → P4 (≥85, OK)
        ↓
Trend forecast: a straight line through the last 60 days shows when a unit
reaches the service limit (health 50)
        ↓
Streamlit dashboard: action list, part heatmap, unit history, your own readings
```

**Forecast check:** predicting today's health from data that ends 60 days ago gives an average error of 0.9 points. Assuming that nothing changes gives 2.7 points. The simulated wear is smooth, so this test is easier than real life.

**Honest framing:** the four health scores are hand-weighted formulas, not models trained on labelled failure data. The fleet is synthetic, and the site conditions and part lifetimes are illustrative assumptions. The results show that the method works as designed, not that it predicts real failures. The next step with real data is to check the scores against service records, then train a model and compare it with these rules.

---

## 📦 What's in this repo

```
inverter-predictive-ai/
├── streamlit_app.py              # The entire live app — synthetic fleet generator,
│                                  # the 4 health-scoring functions, and the dashboard UI
├── tests/                        # pytest
├── pytest.ini
├── requirements.txt
├── requirements_hf.txt
├── screenshots/
│   ├── fleet_dashboard.png
│   ├── alert_breakdown.png
│   └── unit_drilldown.png
└── README.md
```

A fuller design (a FastAPI REST endpoint, an n8n alert workflow, trained models per failure mode, a separate ingestion pipeline) exists as an earlier concept, but this public repo is deliberately just the single-file Streamlit Cloud app above — that's what's actually running behind the live demo link.

---

## ⚙️ Tech Stack (this deployment)

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Scoring | Hand-weighted formulas in NumPy (no trained ML model) |
| Forecast | Linear trend, compared with a no-change baseline |
| Tests | pytest: scoring, forecast, and every page of the app |
| Data | Synthetic fleet telemetry (20 units, fixed random seed) |
| Dashboard | Streamlit + Altair + Pandas |

---

## 🚀 Quick Start (run it yourself)

```bash
git clone https://github.com/PRATdoppelEK/inverter-predictive-ai.git
cd inverter-predictive-ai
pip install -r requirements.txt

streamlit run streamlit_app.py      # → http://localhost:8501
```

No separate data-generation or pipeline step — the synthetic fleet is generated inline in `streamlit_app.py` on load.

---

## 📊 Monitored Signals (what each health score weighs)

### DC-link Capacitor
ESR, capacitance loss, ripple current, temperature — ESR and capacitance loss carry the most weight.

### IGBT Module
Junction temperature, switching losses, thermal resistance, Vce(on) — junction temperature carries the most weight.

### Cooling Fan
RPM drop, vibration, current draw, bearing temperature — RPM and vibration carry the most weight.

### Insulation
Insulation resistance, leakage current, polarization index — IR value carries the most weight.

Each signal maps to a 0–100 sub-score through a weighted formula (see `streamlit_app.py`); the four sub-scores combine into the unit's overall health and P0–P4 priority.

---

## 🔔 Alert Priority System

| Priority | Health score | Meaning | Recommended Response |
|---|---|---|---|
| 🔴 P0 | < 30 | Immediate shutdown risk | Same day — stop unit |
| 🟠 P1 | 30–49 | Service within 48 hours | Dispatch field engineer |
| 🟡 P2 | 50–69 | Schedule within 2 weeks | Plan maintenance |
| 🔵 P3 | 70–84 | Monitor closely | Next service visit |
| ✅ P4 | ≥ 85 | All systems nominal | Continue monitoring |

---

## 🔒 Privacy

- Runs entirely on synthetic, generated-on-load data — nothing confidential
- No external API calls from this deployment

---

## 📅 Build Status

| Component | Status |
|---|---|
| Synthetic fleet generator (20 units) | ✅ Done |
| Capacitor ageing score | ✅ Done |
| IGBT thermal score | ✅ Done |
| Fan health score | ✅ Done |
| Insulation score | ✅ Done |
| Overall health + P0–P4 priority | ✅ Done |
| One-year history with separate wear per part | ✅ Done |
| Trend forecast with baseline check | ✅ Done |
| Automated tests | ✅ Done |
| Streamlit fleet dashboard | ✅ Done |
| Live Streamlit Cloud deployment | ✅ Done |
| FastAPI REST endpoint, n8n alerting, trained ML models | Design only — not in this deployment |

---

## 👤 Author

**Prateek Gaur** — ML Engineer & Energy Engineering M.Sc. (TU Berlin), Munich
GitHub: [@PRATdoppelEK](https://github.com/PRATdoppelEK)
Email: prateekgaur@gmx.de

---

## 📄 License

© 2026 Prateek Gaur. All rights reserved.

This repository is public so that employers and clients can view my work. Please ask before copying or reusing any part of it.
