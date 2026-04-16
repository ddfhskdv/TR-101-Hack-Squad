# 🧠 SmartIssue AI — Smart Context-Aware Issue Classification & Prediction System

A production-quality hackathon project that classifies IT support issues using NLP + system metrics,
predicts severity, identifies root causes, and recommends solutions — all in a modern real-time dashboard.

---

## 🚀 Quick Start

```bash
# 1. Navigate to project folder
cd SmartConnect

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
streamlit run app.py
```

The app opens at **http://localhost:8501**

---

## 📁 Project Structure

```
SmartConnect/
├── app.py              # Streamlit UI — full dashboard
├── model.py            # ML classifiers + root cause engine
├── data_processing.py  # TF-IDF + feature fusion pipeline
├── sample_data.py      # Synthetic dataset generator
├── requirements.txt
└── README.md
```

---

## ⚙️ How It Works

### 1. Data Layer (`sample_data.py`)
- Generates 400 synthetic IT issue records across 4 categories
- Each record has: complaint text, CPU%, memory%, error count, issue type, severity
- Severity is computed from a weighted score of system metrics

### 2. Feature Engineering (`data_processing.py`)
- **TF-IDF** (100 features, bigrams) extracts semantic meaning from complaint text
- **StandardScaler** normalizes CPU, memory, error count
- **Feature fusion**: sparse TF-IDF matrix + dense metric features → unified input

### 3. ML Models (`model.py`)
- Two **Random Forest** classifiers (100 trees each):
  - `type_model` → predicts Issue Type (Network / Login / Server / Performance)
  - `severity_model` → predicts Severity (Low / Medium / High / Critical)
- **Rule-based knowledge base** maps (type, severity) → root cause + solutions
- Returns confidence scores for all classes

### 4. Dashboard UI (`app.py`)
- **Live prediction panel** with animated result cards
- **Confidence breakdown** bar charts (Plotly)
- **Issue distribution** donut chart
- **Severity breakdown** bar chart
- **Top 3 Critical Issues** panel with pulse animation
- **Recent Issues Log** — styled HTML table
- **Repeat detection** — warns if same complaint submitted before

---

## 🎯 Demo Talking Points

1. **Dual-model architecture** — separate classifiers for type and severity allow independent optimization
2. **Feature fusion** — combining NLP (text semantics) with system metrics gives far better accuracy than either alone
3. **Zero cold-start** — model trains on synthetic data at startup; no external data needed
4. **Real-time repeat detection** — identifies recurring issues that need escalation
5. **Rule-based explainability** — every prediction comes with a human-readable root cause and actionable steps
6. **Production-ready UI** — dark theme, animations, color-coded severity, live dashboard charts

---

## 🧪 Sample Test Cases

| Complaint | CPU | Memory | Errors | Expected |
|-----------|-----|--------|--------|----------|
| Server keeps crashing | 88 | 92 | 14 | Server / Critical |
| Cannot login to account | 15 | 25 | 2 | Login / Low |
| WiFi disconnecting | 40 | 35 | 3 | Network / Medium |
| App extremely slow | 95 | 90 | 12 | Performance / Critical |
