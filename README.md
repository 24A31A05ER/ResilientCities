# 🏢 ResilientCities AI — Automated Seismic Permit Approval

An AI-powered building permit compliance system that automatically reviews structural designs for seismic resilience, aligned with **UN Sustainable Development Goal 11.5** (reducing deaths and economic losses from disasters).

Built with **Streamlit**, **IBM watsonx.ai (Granite)**, and **Plotly**.

---

## ✨ Features

- **Multi-step submission wizard** — capture location, material, floors, foundation, bracing, and damping systems
- **Automated rule-based compliance engine** — flags unreinforced masonry without base isolation, high-rises without dampers, and soft-story/no-bracing configurations
- **AI-generated compliance report** via IBM watsonx Granite model (with a no-API-key **Demo Mode**)
- **Visual analytics** — animated safety score gauge and a 5-dimension structural radar chart
- **Downloadable PDF permit certificate**
- **Follow-up Q&A chat** about the result
- **Session audit log** and **multi-building comparison table**
- **Multi-language output** (English, Spanish, Japanese, Arabic)

---

## 🗂️ Project Structure

```
ResilientCities/
├── app.py                  # Main Streamlit application
├── rag_knowledge.txt       # Knowledge base used for AI context
├── requirements.txt        # Python dependencies
└── .streamlit/
    └── config.toml         # Streamlit theme & server config
```

---

## ⚙️ Prerequisites

- Python 3.9+
- pip
- (Optional) An [IBM watsonx.ai](https://www.ibm.com/products/watsonx-ai) account, API key, and Project ID — only needed if you want **Live Mode**. **Demo Mode** works out of the box with no credentials.

---

## 🚀 Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/ResilientCities.git
cd ResilientCities
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv venv

# Activate it
# macOS/Linux:
source venv/bin/activate
# Windows:
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. (Optional) Configure IBM watsonx credentials for Live Mode

Open `app.py` and replace the placeholders:

```python
WATSONX_API_KEY = "YOUR_IBM_WATSONX_API_KEY"
PROJECT_ID = "YOUR_WATSONX_PROJECT_ID"
```

> 💡 **Better practice:** instead of hardcoding keys, use `st.secrets` (a `.streamlit/secrets.toml` file, already git-ignored) or environment variables, so you never commit real credentials.

If you skip this step, just leave **Demo Mode** toggled on in the sidebar — the app will use the built-in rule engine instead of calling the live model.

### 5. Run the app

```bash
streamlit run app.py
```

The app will open automatically at **http://localhost:8501**.

---

## 🧪 Usage

1. Fill in **Step 1**: seismic zone/city, structural material, and number of floors.
2. Fill in **Step 2**: foundation/isolation type, bracing system, and vibration control (dampers).
3. **Step 3**: review your summary and click **🚀 Run Compliance Audit**.
4. View the approval status, safety score, radar chart, and download a PDF certificate.
5. Ask follow-up questions in the chat, or submit more buildings to populate the comparison table.

---

## 🛠️ Tech Stack

| Layer            | Technology                          |
|-------------------|--------------------------------------|
| UI / App framework | [Streamlit](https://streamlit.io)   |
| AI Model           | IBM watsonx.ai — Granite-3-8B-Instruct |
| Charts             | Plotly                              |
| PDF generation     | fpdf2                               |
| Images             | Pillow                              |

---

## 🌍 Alignment with UN SDG 11.5

This tool supports SDG 11.5 by helping ensure new construction meets seismic resilience standards before approval — reducing the risk of casualties and economic loss from earthquakes in urban areas.

---

## 🙋 Contributing

Issues and pull requests are welcome! If you'd like to add new compliance rules, hazard types (flood, wind, fire), or additional languages, open an issue to discuss first.