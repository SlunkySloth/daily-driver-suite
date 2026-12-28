# Recomp Planner

Offline-first body-recomposition meal optimizer engineered for an **induction stove**, **air fryer**, **~1,957 kcal / ≥100g protein** daily target, and a **Wed/Sun chicken rotation** (with +250 kcal carb refuels on 10K training days).

## Features

- **Instant Offline Optimizer (PWA):** Runs a bounded convex macro optimizer + discrete 5g kitchen-rounding polish in `<1ms` right in the browser with `localStorage` persistence and an installable PWA service worker.
- **Companion SciPy HiGHS CLI (`python_solver/`):** Exact `scipy.optimize.linprog` solver for scripting from the terminal (`recomp-lp --day wednesday --weekly-groceries`).
- **Real Kitchen Constraints:** Filter by Induction / Air Fryer / No-Cook, nudge any item ±10g and lock it to watch remaining portions automatically rebalance, or skip an out-of-stock staple.
- **7-Day Grocery List & INR Budget:** Aggregates Mon–Sun quantities and exports a Markdown shopping checklist.
- **Adherence & Running Log:** Tracks daily macro hits, morning bodyweight SVG trendline, and 5K/10K running volume.

## Quickstart

### Web PWA
```bash
cd recomp-planner
npm install
npm run dev
```

### Python SciPy LP CLI
```bash
cd recomp-planner/python_solver
pip install -e .
recomp-lp --day wednesday
recomp-lp --day tuesday --run-day
recomp-lp --weekly-groceries
```

## Android APK (Capacitor)

Download the latest prebuilt `recomp-planner-v0.1.0.apk` from the repository's **GitHub Releases** (or the `Build Recomp Planner Android APK` workflow artifact), open it on your Android phone, and allow **Install unknown apps** for your browser/files app.

To rebuild the APK locally (requires Java 21 + Android SDK 35):
```bash
cd recomp-planner
npm install
npm run android:apk
# Output: android/app/build/outputs/apk/debug/app-debug.apk
```

## Tests
```bash
npm test
npm run build
```
