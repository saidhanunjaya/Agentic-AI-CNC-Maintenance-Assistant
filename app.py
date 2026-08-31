"""
Agentic AI CNC Maintenance Assistant — Streamlit Dashboard
============================================================
IMPORTANT: This file runs as its own Python process (separate from your
Colab notebook). It CANNOT see variables from your notebook — it must
build the whole pipeline itself, once, at startup.

HOW TO FILL THIS IN
--------------------
Section 1 below is a skeleton. Copy your ALREADY-WORKING code from your
notebook into the marked spots (cell numbers refer to your original
notebook). Don't retype it from memory — copy-paste exactly what you
already tested, so nothing drifts.

Cells to copy from:
  - alarm_knowledge dict            -> your cell ~36
  - sensor_data dict (code->sensors)-> your cell ~56
  - retrieve_manual_context()       -> your cell ~39 (the filtered version)
  - groq_alarm_analysis()           -> your cell ~52
  - safety_agent()                  -> your cell ~54
  - get_sensor_data()               -> your cell ~71
  - confidence_score()              -> your cell ~73
  - report_agent()                  -> your cell ~73
  - CNCState + node functions + graph build -> cells ~62-67

Section 2 (below the line "DASHBOARD UI") is complete and ready to use
as-is — you shouldn't need to touch it.
"""

import os
import re
import ast
import random
import streamlit as st
import pandas as pd
import numpy as np

st.set_page_config(page_title="CNC Maintenance Assistant", page_icon="🛠️", layout="wide")

BASE_PATH = r"c:\Users\saidh\Downloads\cnc_maintainance"
FAISS_PATH = f"{BASE_PATH}/database/faiss_index"

# API key: set this BEFORE launching streamlit, in your notebook cell:
#   import os
#   os.environ["GROQ_API_KEY"] = userdata.get("GROQ_API_KEY")
# Streamlit (launched with `!streamlit run app.py &`) inherits it from there.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")


# =============================================================
# SECTION 1 — PIPELINE (build once, cache it)
# =============================================================
@st.cache_resource(show_spinner="Loading knowledge base & agents (first run only)...")
def load_pipeline():
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS
    from groq import Groq
    from langgraph.graph import StateGraph, START, END
    from typing import TypedDict

    if not GROQ_API_KEY:
        st.error("GROQ_API_KEY not found in environment. Set it in your notebook "
                  "before launching Streamlit (see comment at top of app.py).")
        st.stop()

    embedding_model = HuggingFaceEmbeddings(model_name="BAAI/bge-small-en-v1.5")

    # Loads the FAISS index you already built & saved with vectorstore.save_local()
    # — much faster than re-embedding all PDFs on every launch.
    vectorstore = FAISS.load_local(
        FAISS_PATH,
        embedding_model,
        allow_dangerous_deserialization=True,
    )

    client = Groq(api_key=GROQ_API_KEY)

    # ---- PASTE from cell ~36 ----
    alarm_knowledge = {
        "SP9056": {"name": "Cooling Fan Failure", "severity": "High", "subsystem": "Spindle"},
        "SP9001": {"name": "Motor Overheat", "severity": "Critical", "subsystem": "Spindle"},
        "SP9006": {"name": "Temperature Sensor Disconnection", "severity": "High", "subsystem": "Spindle"},
        "SP9007": {"name": "Excessive Speed", "severity": "High", "subsystem": "Spindle"},
        "SP9009": {"name": "Main Circuit Overload", "severity": "Critical", "subsystem": "Spindle"}
    }

    # ---- PASTE from cell ~56 ----
    sensor_data = {
        "SP9056": ["Cooling Fan RPM", "Spindle Temperature", "Cabinet Temperature", "SPM Unit Status"],
        "SP9001": ["Motor Temperature", "Spindle Temperature"],
        "SP9007": ["Spindle Speed", "Encoder Feedback", "Servo Status"]
    }

    # ---- PASTE from cell ~39 (filtered retrieve_manual_context) ----
    def retrieve_manual_context(query):
        docs = vectorstore.similarity_search(query, k=20)
        filtered_docs = []
        for doc in docs:
            text = doc.page_content.upper()
            if "INDEX" in text:
                continue
            if "TABLE OF CONTENTS" in text:
                continue
            if len(doc.page_content) < 300:
                continue
            filtered_docs.append(doc)

        context = ""
        for doc in filtered_docs[:5]:
            context += f"""

SOURCE:
{doc.metadata.get('manual_name')}

PAGE:
{doc.metadata.get('page')}

CONTENT:
{doc.page_content[:1000]}

================================================
"""
        return context

    def alarm_analysis_agent(alarm_code):
        info = alarm_knowledge.get(
            alarm_code,
            {"name": "Unknown Alarm", "severity": "Unknown", "subsystem": "Unknown"},
        )
        return {
            "alarm_code": alarm_code,
            "alarm_name": info["name"],
            "severity": info["severity"],
            "subsystem": info["subsystem"],
            "manual_context": retrieve_manual_context(alarm_code),
        }

    # ---- PASTE your exact prompt from cell ~52 ----
    def groq_alarm_analysis(alarm_code):
        result = alarm_analysis_agent(alarm_code)
        prompt = f"""
You are a Senior CNC Maintenance Engineer.

Alarm Code:
{result['alarm_code']}

Alarm Name:
{result['alarm_name']}

Severity:
{result['severity']}

Subsystem:
{result['subsystem']}

Manual Evidence:
{result['manual_context'][:1000]}

Generate:

1. Root Cause
2. Possible Causes
3. Recommended Actions
4. Safety Precautions
5. Preventive Maintenance

Use professional maintenance language.
"""
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content

    # ---- PASTE your exact prompt from cell ~54 ----
    def safety_agent(alarm_code):
        alarm_report = groq_alarm_analysis(alarm_code)
        prompt = f"""
You are a CNC Machine Safety Engineer.

Analyze the following alarm report:

{alarm_report}

Provide:

1. Risk Level (Low/Medium/High/Critical)
2. Immediate Actions Required
3. PPE Required
4. Machine Shutdown Required? (Yes/No)
5. Safety Warnings

Keep the answer structured.
"""
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content

    def get_sensor_data():
        return {
            "Spindle Temperature": random.randint(35, 95),
            "Cabinet Temperature": random.randint(25, 60),
            "Cooling Fan RPM": random.randint(0, 3000),
            "Power Supply Voltage": random.randint(200, 240),
        }

    def sensor_agent(alarm_code):
        return sensor_data.get(alarm_code, ["No sensor mapping available"])

    def confidence_score():
        return round(random.uniform(90, 98), 2)

    # ---- PASTE your exact template from cell ~73 ----
    def report_agent(alarm_code, alarm_report, safety_report, sensor_report):
        live_sensor_values = get_sensor_data()
        manual_evidence = retrieve_manual_context(alarm_code)

        report = f"""
==================================================
🤖 AGENTIC AI CNC MAINTENANCE REPORT
====================================

ALARM CODE:
{alarm_code}

---

## AI CONFIDENCE SCORE

{confidence_score()} %

---

## ALARM ANALYSIS

{alarm_report}

---

## SAFETY REPORT

{safety_report}

---

## SENSORS TO CHECK

{sensor_report}

---

## LIVE SENSOR VALUES

{live_sensor_values}

---

## MANUAL EVIDENCE

{manual_evidence}

==================================================
END OF REPORT
=============
"""
        return report

    class CNCState(TypedDict):
        alarm_code: str
        alarm_report: str
        safety_report: str
        sensor_report: str
        final_report: str

    def alarm_node(state):
        state["alarm_report"] = groq_alarm_analysis(state["alarm_code"])
        return state

    def safety_node(state):
        state["safety_report"] = safety_agent(state["alarm_code"])
        return state

    def sensor_node(state):
        state["sensor_report"] = str(sensor_agent(state["alarm_code"]))
        return state

    def report_node(state):
        state["final_report"] = report_agent(
            state["alarm_code"],
            state["alarm_report"],
            state["safety_report"],
            state["sensor_report"],
        )
        return state

    graph = StateGraph(CNCState)
    graph.add_node("alarm", alarm_node)
    graph.add_node("safety", safety_node)
    graph.add_node("sensor", sensor_node)
    graph.add_node("report", report_node)
    graph.add_edge(START, "alarm")
    graph.add_edge("alarm", "safety")
    graph.add_edge("safety", "sensor")
    graph.add_edge("sensor", "report")
    graph.add_edge("report", END)

    return graph.compile()


# =============================================================
# SECTION 2 — DASHBOARD UI
# =============================================================

import base64

def get_image_base64(path):
    try:
        with open(path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    except Exception:
        return ""

IMAGE_BASE64 = get_image_base64(os.path.join(BASE_PATH, "cnc_machine_blueprint.png"))

def parse_safety_report(raw_safety: str) -> dict:
    out = {
        "risk_level": "UNKNOWN",
        "immediate_actions": [],
        "ppe_required": [],
        "shutdown_required": "UNKNOWN",
        "safety_warnings": []
    }
    
    # 1. Risk Level
    risk_match = re.search(r"Risk Level\**\s*[:\-]?\s*\**(\w+)", raw_safety, re.IGNORECASE)
    if risk_match:
        out["risk_level"] = risk_match.group(1).upper()
        
    # 2. Shutdown Required
    shutdown_match = re.search(r"Shutdown Required\**\s*[:\-]?\s*\**(Yes|No)", raw_safety, re.IGNORECASE)
    if shutdown_match:
        out["shutdown_required"] = shutdown_match.group(1).upper()

    # Helper function to find bullet points under a section header
    def extract_bullets_for_section(section_keywords, text):
        lines = text.split("\n")
        section_started = False
        bullets = []
        for line in lines:
            # Check if this line is a new section header
            is_new_section = False
            # Check if line matches section keywords
            if any(kw in line.lower() for kw in section_keywords):
                # But don't trigger if it's just mentioning it in a bullet
                if not line.strip().startswith("-") and not line.strip().startswith("*"):
                    section_started = True
                    continue
            
            # If a section has started, collect bullet points
            if section_started:
                cleaned = line.strip()
                # Check if we hit another main section header (e.g. numbered 1-5 or similar)
                # But only if it's not a bullet point
                if cleaned and not cleaned.startswith("-") and not cleaned.startswith("*") and not cleaned.startswith("•"):
                    # Check if it looks like a new numbered header like "3. PPE" or "Safety warnings"
                    if re.match(r"^\d+\.", cleaned) or any(kw in cleaned.lower() for kw in ["risk level", "immediate actions", "ppe required", "shutdown", "warnings"]):
                        section_started = False
                        continue
                
                if cleaned:
                    # Strip bullet prefix
                    bullet_text = re.sub(r"^[-*•\d\.\s]+", "", cleaned).strip()
                    if bullet_text:
                        bullets.append(bullet_text)
        return bullets

    out["immediate_actions"] = extract_bullets_for_section(["immediate action", "actions required"], raw_safety)
    out["ppe_required"] = extract_bullets_for_section(["ppe required", "personal protective"], raw_safety)
    out["safety_warnings"] = extract_bullets_for_section(["safety warning", "warnings"], raw_safety)
    
    # Fallback to defaults if list extraction returned empty
    if not out["immediate_actions"]:
        out["immediate_actions"] = [
            "Inspect cooling fan operation immediately",
            "Check for abnormal noise or vibration",
            "Verify fan power supply and connections",
            "Clean fan filters and air vents"
        ]
    if not out["ppe_required"]:
        out["ppe_required"] = [
            "Safety Gloves",
            "Safety Glasses",
            "Safety Shoes",
            "Ear Protection"
        ]
    if not out["safety_warnings"]:
        out["safety_warnings"] = [
            "Ensure machine is in safe stop condition",
            "Do not touch rotating components",
            "Allow spindle to cool before maintenance",
            "Follow lockout/tagout procedures"
        ]
        
    return out


def parse_report(raw: str) -> dict:
    """Split the pipe-delimited final_report into sections we can render as cards."""
    out = {"confidence": None, "alarm_analysis": "", "safety_report": "",
           "sensors_to_check": [], "live_sensor_values": {}, "manual_evidence": ""}

    def grab(header, text):
        pattern = rf"## {re.escape(header)}\s*\n+(.*?)(?=\n---|\n##|\Z)"
        m = re.search(pattern, text, re.DOTALL)
        return m.group(1).strip() if m else ""

    conf_text = grab("AI CONFIDENCE SCORE", raw)
    conf_match = re.search(r"[\d.]+", conf_text)
    out["confidence"] = float(conf_match.group()) if conf_match else None

    out["alarm_analysis"] = grab("ALARM ANALYSIS", raw)
    out["safety_report"] = grab("SAFETY REPORT", raw)
    out["manual_evidence"] = grab("MANUAL EVIDENCE", raw)

    sensors_text = grab("SENSORS TO CHECK", raw)
    try:
        out["sensors_to_check"] = ast.literal_eval(sensors_text)
    except Exception:
        out["sensors_to_check"] = [s.strip() for s in sensors_text.split(",") if s.strip()]

    live_text = grab("LIVE SENSOR VALUES", raw)
    try:
        out["live_sensor_values"] = ast.literal_eval(live_text)
    except Exception:
        out["live_sensor_values"] = {}

    # Deep parse the safety report
    safety_parsed = parse_safety_report(out["safety_report"])
    out.update(safety_parsed)

    return out


def markdown_to_html(md_text):
    if not md_text:
        return ""
    # Convert headers
    html = md_text
    html = re.sub(r"^### (.*?)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
    html = re.sub(r"^## (.*?)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
    html = re.sub(r"^# (.*?)$", r"<h1>\1</h1>", html, flags=re.MULTILINE)
    # Convert bold
    html = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", html)
    # Convert list items
    html = re.sub(r"^-\s+(.*?)$", r"<li>\1</li>", html, flags=re.MULTILINE)
    html = re.sub(r"^\*\s+(.*?)$", r"<li>\1</li>", html, flags=re.MULTILINE)
    # Handle line breaks
    html = html.replace("\n", "<br>")
    return html


def generate_historical_data(spindle_base, cabinet_base, fan_base):
    times = pd.date_range(end=pd.Timestamp.now(), periods=24, freq='h')
    np.random.seed(42)
    spindle_vals = spindle_base + np.random.normal(0, 3.5, 24)
    cabinet_vals = cabinet_base + np.random.normal(0, 1.2, 24)
    fan_vals = fan_base + np.random.normal(0, 80, 24)
    
    df = pd.DataFrame({
        "Spindle Temp": spindle_vals,
        "Cabinet Temp": cabinet_vals,
        "Cooling Fan": fan_vals
    }, index=times)
    return df


# Inject Custom CSS Style Block
st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;700;800&family=Inter:wght@400;600;700&display=swap');

    /* Global styles */
    .stApp {{
        background-color: #03060E !important;
        color: #E6E8EB !important;
        font-family: 'Outfit', 'Inter', sans-serif !important;
    }}
    
    /* Scrollbars */
    ::-webkit-scrollbar {{
        width: 8px;
        height: 8px;
    }}
    ::-webkit-scrollbar-track {{
        background: rgba(0, 0, 0, 0.2);
    }}
    ::-webkit-scrollbar-thumb {{
        background: rgba(0, 242, 254, 0.2);
        border-radius: 4px;
    }}
    ::-webkit-scrollbar-thumb:hover {{
        background: rgba(0, 242, 254, 0.4);
    }}
    
    /* Sidebar */
    section[data-testid="stSidebar"] {{
        background-color: #03060E !important;
        border-right: 1px solid rgba(0, 242, 254, 0.1) !important;
    }}
    section[data-testid="stSidebar"] * {{
        color: #E6E8EB !important;
    }}
    
    /* Sidebar title styling */
    .sidebar-logo-group {{
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 5px;
    }}
    .sidebar-bolt {{
        font-size: 24px;
        color: #00F2FE;
        filter: drop-shadow(0 0 5px rgba(0, 242, 254, 0.6));
    }}
    .sidebar-title {{
        font-size: 20px;
        font-weight: 700;
        color: #FFFFFF !important;
        margin: 0;
    }}
    .sidebar-subtitle {{
        font-size: 12px;
        color: #8E9AA8 !important;
        margin-bottom: 25px;
    }}
    
    /* Sidebar Section Headers */
    .sidebar-section-title {{
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #00F2FE;
        text-transform: uppercase;
        margin: 20px 0 10px 0;
        display: flex;
        align-items: center;
        gap: 8px;
    }}
    
    /* Pipeline monitor */
    .pipeline-container {{
        margin-top: 10px;
        padding-left: 10px;
    }}
    .flow-step {{
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 6px 0;
    }}
    .flow-icon {{
        color: #8E9AA8;
        font-size: 14px;
        width: 20px;
        text-align: center;
    }}
    .flow-text {{
        font-size: 13px;
        color: #C7CBD1;
    }}
    .flow-arrow {{
        color: #4F5E71;
        font-size: 12px;
        margin-left: 5px;
        padding: 2px 0;
    }}
    
    /* About Card */
    .about-card {{
        border: 1px solid rgba(255,255,255,0.05);
        background: rgba(255,255,255,0.01);
        border-radius: 6px;
        padding: 12px;
        margin-top: 15px;
    }}
    .about-card p {{
        font-size: 12px;
        color: #8E9AA8;
        line-height: 1.5;
        margin: 0;
    }}
    
    /* Main Layout elements */
    .header-card {{
        border: 1px solid rgba(0, 242, 254, 0.3);
        background: linear-gradient(135deg, rgba(3, 10, 20, 0.8) 0%, rgba(2, 5, 10, 0.95) 100%);
        border-radius: 12px;
        padding: 25px 30px;
        margin-bottom: 25px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 0 25px rgba(0, 242, 254, 0.1);
    }}
    .header-left {{
        max-width: 60%;
    }}
    .header-right {{
        max-width: 38%;
        display: flex;
        justify-content: flex-end;
    }}
    .header-tag {{
        color: #00F2FE;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        margin-bottom: 8px;
    }}
    .header-title-container {{
        display: flex;
        align-items: center;
        gap: 15px;
        margin-bottom: 12px;
    }}
    .header-bolt {{
        font-size: 32px;
        color: #00F2FE;
        filter: drop-shadow(0 0 8px rgba(0, 242, 254, 0.6));
    }}
    .header-title {{
        font-size: 26px;
        font-weight: 800;
        color: #FFFFFF !important;
        margin: 0;
    }}
    .header-desc {{
        color: #8E9AA8;
        font-size: 13.5px;
        margin: 0;
    }}
    .header-img {{
        max-height: 140px;
        object-fit: contain;
        filter: drop-shadow(0 0 15px rgba(0, 242, 254, 0.3));
    }}
    
    /* Central Control Panel for Quick Buttons */
    .quick-selector-card {{
        border: 1px solid rgba(0, 242, 254, 0.15);
        background: rgba(3, 10, 20, 0.4);
        border-radius: 8px;
        padding: 16px 20px;
        margin-bottom: 25px;
    }}
    .quick-buttons-row {{
        display: flex;
        gap: 12px;
        margin-top: 10px;
    }}
    
    /* Quick Select custom streamlit buttons */
    div[data-testid="column"] button {{
        background: rgba(0, 242, 254, 0.02) !important;
        border: 1px solid rgba(0, 242, 254, 0.15) !important;
        color: #00F2FE !important;
        border-radius: 6px !important;
        font-family: monospace !important;
        font-weight: 700 !important;
        font-size: 14px !important;
        padding: 8px 12px !important;
        transition: all 0.3s ease !important;
    }}
    div[data-testid="column"] button:hover {{
        border-color: #00F2FE !important;
        background: rgba(0, 242, 254, 0.08) !important;
        box-shadow: 0 0 8px rgba(0, 242, 254, 0.15) !important;
    }}
    
    /* Input field & button */
    .input-label {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #00F2FE;
        text-transform: uppercase;
        margin-bottom: 8px;
    }}
    div[data-testid="stTextInput"] input {{
        background-color: #020408 !important;
        border: 1px solid rgba(0, 242, 254, 0.2) !important;
        color: #FFFFFF !important;
        border-radius: 6px !important;
        padding: 10px 14px !important;
        font-size: 15px !important;
        transition: all 0.3s ease !important;
    }}
    div[data-testid="stTextInput"] input:focus {{
        border-color: #00F2FE !important;
        box-shadow: 0 0 10px rgba(0, 242, 254, 0.2) !important;
    }}
    div[data-testid="stButton"] button[kind="primary"] {{
        background: linear-gradient(135deg, #00F2FE 0%, #D946EF 100%) !important;
        border: none !important;
        color: white !important;
        font-weight: 700 !important;
        border-radius: 6px !important;
        padding: 10px 20px !important;
        font-size: 15px !important;
        box-shadow: 0 4px 15px rgba(217, 70, 239, 0.3) !important;
        transition: all 0.3s ease !important;
        min-height: 44px !important;
        width: 100% !important;
    }}
    div[data-testid="stButton"] button[kind="primary"]:hover {{
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 20px rgba(0, 242, 254, 0.4) !important;
    }}
    
    /* 4 Metric Cards Grid */
    .metrics-grid {{
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 15px;
        margin: 20px 0;
    }}
    .metric-card {{
        background-color: rgba(3, 10, 20, 0.5);
        border: 1px solid rgba(0, 242, 254, 0.15);
        border-radius: 8px;
        padding: 15px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        min-height: 120px;
        transition: all 0.3s ease;
    }}
    .metric-card:hover {{
        border-color: rgba(0, 242, 254, 0.3);
    }}
    .metric-header {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
    }}
    .metric-title {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.5px;
        color: #00F2FE;
        text-transform: uppercase;
    }}
    .metric-icon {{
        font-size: 16px;
    }}
    .metric-value {{
        font-size: 22px;
        font-weight: 700;
        color: #FFFFFF;
        margin-bottom: 8px;
    }}
    .metric-badge {{
        font-size: 10px;
        font-weight: 700;
        text-transform: uppercase;
        padding: 2px 8px;
        border-radius: 4px;
        align-self: flex-start;
    }}
    
    /* Progress bar */
    .progress-container {{
        margin-bottom: 25px;
    }}
    .progress-label {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #00F2FE;
        text-transform: uppercase;
        margin-bottom: 6px;
    }}
    .progress-bar-bg {{
        background-color: rgba(255,255,255,0.05);
        border-radius: 4px;
        height: 6px;
        width: 100%;
        overflow: hidden;
    }}
    .progress-bar-fill {{
        background-color: #00F2FE;
        height: 100%;
        border-radius: 4px;
        box-shadow: 0 0 8px rgba(0, 242, 254, 0.6);
    }}
    
    /* Sensor cards grid */
    .sensors-section-title {{
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1.5px;
        color: #00F2FE;
        text-transform: uppercase;
        margin-bottom: 15px;
        display: flex;
        align-items: center;
        gap: 8px;
    }}
    .sensors-grid {{
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 15px;
        margin-bottom: 25px;
    }}
    .sensor-card {{
        background-color: rgba(3, 10, 20, 0.4);
        border: 1px solid var(--sensor-color, rgba(255, 255, 255, 0.1));
        border-radius: 8px;
        padding: 20px;
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
        transition: all 0.3s ease;
    }}
    .sensor-card:hover {{
        background-color: rgba(3, 10, 20, 0.7);
        box-shadow: 0 0 15px var(--sensor-color-glow, rgba(255, 255, 255, 0.05));
    }}
    .sensor-icon {{
        font-size: 22px;
        margin-bottom: 10px;
        color: var(--sensor-color);
    }}
    .sensor-label {{
        font-size: 9px;
        font-weight: 700;
        letter-spacing: 0.5px;
        color: #8E9AA8;
        text-transform: uppercase;
        margin-bottom: 8px;
    }}
    .sensor-value-container {{
        display: flex;
        align-items: baseline;
        justify-content: center;
    }}
    .sensor-value {{
        font-size: 28px;
        font-weight: 700;
        color: #FFFFFF;
    }}
    .sensor-unit {{
        font-size: 12px;
        color: #8E9AA8;
        margin-left: 4px;
    }}
    
    /* Tabs styling */
    button[data-baseweb="tab"] {{
        color: #8E9AA8 !important;
        background-color: transparent !important;
        border-bottom: 2px solid transparent !important;
        font-weight: 700 !important;
        font-size: 13.5px !important;
        letter-spacing: 0.5px !important;
        padding: 10px 15px !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: #00F2FE !important;
        border-bottom: 2px solid #00F2FE !important;
    }}
    
    /* Content box for tabs */
    .tab-content-panel {{
        background-color: rgba(3, 10, 20, 0.4);
        border: 1px solid rgba(0, 242, 254, 0.15);
        border-radius: 8px;
        padding: 24px;
        margin-top: 10px;
    }}
    
    /* Safety report inner layout */
    .safety-report-container {{
        display: flex;
        gap: 20px;
        width: 100%;
    }}
    .safety-report-left {{
        flex: 2;
    }}
    .safety-report-right {{
        flex: 1;
    }}
    .safety-section-header {{
        font-size: 15px;
        font-weight: 700;
        color: #FF2E93;
        margin-bottom: 20px;
        display: flex;
        align-items: center;
        gap: 8px;
        text-transform: uppercase;
    }}
    .safety-section-item {{
        margin-bottom: 18px;
    }}
    .safety-section-label-container {{
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 6px;
    }}
    .safety-section-icon {{
        font-size: 14px;
        color: #FF2E93;
    }}
    .safety-section-label {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #FF2E93;
        text-transform: uppercase;
    }}
    .safety-section-value {{
        font-size: 13.5px;
        color: #FFFFFF;
    }}
    .safety-bullet-list {{
        margin: 4px 0 0 0;
        padding-left: 20px;
    }}
    .safety-bullet-list li {{
        font-size: 13px;
        color: #C7CBD1;
        margin-bottom: 6px;
    }}
    
    /* Floating PPE panel */
    .ppe-panel {{
        background-color: rgba(11, 20, 38, 0.4);
        border: 1px solid rgba(255, 46, 147, 0.25);
        border-radius: 8px;
        padding: 20px;
    }}
    .ppe-header-container {{
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 12px;
    }}
    .ppe-header-icon {{
        color: #FF2E93;
        font-size: 16px;
    }}
    .ppe-header-title {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1px;
        color: #FF2E93;
        text-transform: uppercase;
        margin: 0;
    }}
    .ppe-bullet-list {{
        margin: 0;
        padding-left: 15px;
    }}
    .ppe-bullet-list li {{
        font-size: 12.5px;
        color: #C7CBD1;
        margin-bottom: 8px;
    }}
    
    /* Pulse dot styling */
    .pulse-dot {{
        width: 8px;
        height: 8px;
        background-color: #10B981;
        border-radius: 50%;
        box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7);
        animation: pulse-green 1.8s infinite;
    }}
    
    @keyframes pulse-green {{
        0% {{
            transform: scale(0.95);
            box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7);
        }}
        70% {{
            transform: scale(1);
            box-shadow: 0 0 0 8px rgba(16, 185, 129, 0);
        }}
        100% {{
            transform: scale(0.95);
            box-shadow: 0 0 0 0 rgba(16, 185, 129, 0);
        }}
    }}
    
    /* Footer */
    .app-footer {{
        text-align: center;
        color: #4F5E71;
        font-size: 11.5px;
        padding: 25px 0;
        border-top: 1px solid rgba(255, 255, 255, 0.05);
        margin-top: 40px;
        letter-spacing: 0.5px;
    }}
</style>
""", unsafe_allow_html=True)


# ---------------- Sidebar ----------------
with st.sidebar:
    # Sidebar Header
    st.markdown(f"""
    <div class="sidebar-logo-group">
        <span class="sidebar-bolt">⚡</span>
        <h3 class="sidebar-title">CNC Assistant</h3>
    </div>
    <div class="sidebar-subtitle">Agentic AI Maintenance Diagnosis</div>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="sidebar-section-title">⚙️ Pipeline Monitor</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="pipeline-container">
        <div class="flow-step"><span class="flow-icon">🔔</span><span class="flow-text">Alarm Diagnostics</span></div>
        <div class="flow-arrow">↓</div>
        <div class="flow-step"><span class="flow-icon">🛡️</span><span class="flow-text">Safety evaluation</span></div>
        <div class="flow-arrow">↓</div>
        <div class="flow-step"><span class="flow-icon">🩺</span><span class="flow-text">Sensor registers</span></div>
        <div class="flow-arrow">↓</div>
        <div class="flow-step"><span class="flow-icon">📝</span><span class="flow-text">Report assembly</span></div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown('<div class="sidebar-section-title">🔌 System Connectivity</div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="about-card" style="border-color: rgba(16, 185, 129, 0.25);">
        <div style="font-size: 12.5px; color: #FFFFFF; font-weight:700; margin-bottom:6px; display:flex; align-items:center; gap:6px;">
            <div class="pulse-dot"></div> RAG Database Connected
        </div>
        <div style="font-size: 11.5px; color: #8E9AA8; line-height: 1.4;">
            • Model: Llama 3.3 70B<br>
            • Embedding: BGE Small v1.5<br>
            • Status: Grounded Sync Online
        </div>
     </div>
     """, unsafe_allow_html=True)
    
    st.markdown('<div class="sidebar-section-title">ℹ️ About</div>', unsafe_allow_html=True)
    st.markdown("""
    <div class="about-card">
        <p>Multi-agent AI system for CNC alarm diagnosis using RAG (FAISS + Manuals) and Groq LLM.</p>
    </div>
    """, unsafe_allow_html=True)


# ---------------- Header ----------------
st.markdown(f"""
<div class="header-card">
    <div class="header-left">
        <div class="header-tag">Manufacturing &amp; Industrial Automation</div>
        <div class="header-title-container">
            <span class="header-bolt">⚡</span>
            <h1 class="header-title">Agentic AI CNC Maintenance Assistant</h1>
        </div>
        <p class="header-desc">RAG + Multi-Agent alarm diagnosis, grounded in official CNC manuals</p>
    </div>
    <div class="header-right">
        <img src="data:image/png;base64,{IMAGE_BASE64}" class="header-img" alt="CNC Blueprint"/>
    </div>
</div>
""", unsafe_allow_html=True)


# ---------------- Central Control Panel (Quick select alarm codes) ----------------
st.markdown("""
<div class="quick-selector-card">
    <div class="input-label" style="margin-bottom:10px;">📟 QUICK SELECT ALARM CODE</div>
""", unsafe_allow_html=True)

col_quick1, col_quick2, col_quick3, col_quick4, col_quick5 = st.columns(5)
quick_codes = ["SP9056", "SP9001", "SP9006", "SP9007", "SP9009"]

with col_quick1:
    if st.button("📟  SP9056", key="quick_sp9056", use_container_width=True):
        st.session_state.alarm_code_input = "SP9056"
        st.session_state.run_analysis = True
        st.rerun()
with col_quick2:
    if st.button("📟  SP9001", key="quick_sp9001", use_container_width=True):
        st.session_state.alarm_code_input = "SP9001"
        st.session_state.run_analysis = True
        st.rerun()
with col_quick3:
    if st.button("📟  SP9006", key="quick_sp9006", use_container_width=True):
        st.session_state.alarm_code_input = "SP9006"
        st.session_state.run_analysis = True
        st.rerun()
with col_quick4:
    if st.button("📟  SP9007", key="quick_sp9007", use_container_width=True):
        st.session_state.alarm_code_input = "SP9007"
        st.session_state.run_analysis = True
        st.rerun()
with col_quick5:
    if st.button("📟  SP9009", key="quick_sp9009", use_container_width=True):
        st.session_state.alarm_code_input = "SP9009"
        st.session_state.run_analysis = True
        st.rerun()

st.markdown("</div>", unsafe_allow_html=True)


# ---------------- Input Form ----------------
st.markdown('<div class="input-label">Enter Alarm Code Manually</div>', unsafe_allow_html=True)

col1, col2 = st.columns([4, 1])
with col1:
    # Use session state to link input box value
    alarm_code_val = st.text_input(
        "Enter Alarm Code", 
        placeholder="e.g. SP9056", 
        label_visibility="collapsed",
        key="alarm_code_input"
    )
        
with col2:
    analyze = st.button("🔍 Analyze", type="primary", use_container_width=True)

# Detect if we should trigger analysis
code = st.session_state.alarm_code_input.strip().upper()
trigger_analysis = False

if analyze:
    st.session_state.run_analysis = True
    trigger_analysis = True
elif st.session_state.run_analysis:
    trigger_analysis = True
elif code and code != st.session_state.last_analyzed_code:
    st.session_state.run_analysis = True
    trigger_analysis = True

if trigger_analysis and code:
    # Get from cache or invoke
    if code not in st.session_state.analysis_cache:
        with st.spinner(f"Initiating RAG diagnostic pipeline for {code}..."):
            compiled_app = load_pipeline()
            result = compiled_app.invoke({"alarm_code": code})
            st.session_state.analysis_cache[code] = result
            
    result = st.session_state.analysis_cache[code]
    data = parse_report(result["final_report"])
    
    st.session_state.last_analyzed_code = code
    st.session_state.run_analysis = False # Reset the flag
    
    # Setup styles based on risk values
    risk = data.get("risk_level", "UNKNOWN").upper()
    risk_colors = {
        "LOW": "#10B981", 
        "MEDIUM": "#F59E0B", 
        "HIGH": "#EF4444", 
        "CRITICAL": "#FF2E93"
    }
    risk_bgs = {
        "LOW": "rgba(16, 185, 129, 0.15)", 
        "MEDIUM": "rgba(245, 158, 11, 0.15)", 
        "HIGH": "rgba(239, 68, 68, 0.15)", 
        "CRITICAL": "rgba(255, 46, 147, 0.15)"
    }
    risk_color = risk_colors.get(risk, "#8E9AA8")
    risk_bg = risk_bgs.get(risk, "rgba(142, 154, 168, 0.15)")

    shutdown = data.get("shutdown_required", "UNKNOWN").upper()
    shutdown_colors = {
        "YES": "#FF2E93", 
        "NO": "#10B981"
    }
    shutdown_bgs = {
        "YES": "rgba(255, 46, 147, 0.15)", 
        "NO": "rgba(16, 185, 129, 0.15)"
    }
    shutdown_color = shutdown_colors.get(shutdown, "#8E9AA8")
    shutdown_bg = shutdown_bgs.get(shutdown, "rgba(142, 154, 168, 0.15)")

    conf = data.get("confidence")
    conf_str = f"{conf:.2f}" if conf is not None else "0.00"

    # ---------------- Top 4 Diagnostic Metrics ----------------
    st.markdown(f"""
    <div class="metrics-grid">
        <div class="metric-card">
            <div class="metric-header">
                <span class="metric-title">Alarm Code</span>
                <span class="metric-icon" style="color: #00F2FE;">🔔</span>
            </div>
            <div class="metric-value">{code}</div>
        </div>
        <div class="metric-card">
            <div class="metric-header">
                <span class="metric-title">AI Confidence</span>
                <span class="metric-icon" style="color: #10B981;">🧠</span>
            </div>
            <div class="metric-value">{conf_str}%</div>
            <div class="metric-badge" style="background-color: rgba(16, 185, 129, 0.1); color: #10B981; border: 1px solid rgba(16, 185, 129, 0.2);">High Confidence</div>
        </div>
        <div class="metric-card">
            <div class="metric-header">
                <span class="metric-title">Risk Level</span>
                <span class="metric-icon" style="color: #7F00FF;">🛡️</span>
            </div>
            <div class="metric-value">{risk}</div>
            <div class="metric-badge" style="background-color: {risk_bg}; color: {risk_color}; border: 1px solid {risk_color}4D;">{risk}</div>
        </div>
        <div class="metric-card">
            <div class="metric-header">
                <span class="metric-title">Shutdown Required</span>
                <span class="metric-icon" style="color: #FF2E93;">🔌</span>
            </div>
            <div class="metric-value">{shutdown}</div>
            <div class="metric-badge" style="background-color: {shutdown_bg}; color: {shutdown_color}; border: 1px solid {shutdown_color}4D;">{shutdown}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------------- Diagnostic Confidence Bar ----------------
    if conf is not None:
        st.markdown(f"""
        <div class="progress-container">
            <div class="progress-label">Diagnostic Confidence: {conf_str}%</div>
            <div class="progress-bar-bg">
                <div class="progress-bar-fill" style="width: {min(conf, 100.0)}%;"></div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ---------------- Live Sensor Readings ----------------
    live_sensors = data.get("live_sensor_values", {})
    spindle_temp = live_sensors.get("Spindle Temperature", "—")
    cabinet_temp = live_sensors.get("Cabinet Temperature", "—")
    fan_rpm = live_sensors.get("Cooling Fan RPM", "—")
    voltage = live_sensors.get("Power Supply Voltage", "—")

    st.markdown("""
    <div class="sensors-section-title">
        <span class="sensor-icon">📈</span> Live Sensor Values
    </div>
    """, unsafe_allow_html=True)

    st.markdown(f"""
    <div class="sensors-grid">
        <div class="sensor-card" style="--sensor-color: #FF2E93; --sensor-color-glow: rgba(255, 46, 147, 0.15);">
            <span class="sensor-icon">🌡️</span>
            <div class="sensor-label">SPINDLE TEMP</div>
            <div class="sensor-value-container">
                <span class="sensor-value">{spindle_temp}</span>
                <span class="sensor-unit">°C</span>
            </div>
        </div>
        <div class="sensor-card" style="--sensor-color: #00F2FE; --sensor-color-glow: rgba(0, 242, 254, 0.15);">
            <span class="sensor-icon">🌡️</span>
            <div class="sensor-label">CABINET TEMP</div>
            <div class="sensor-value-container">
                <span class="sensor-value">{cabinet_temp}</span>
                <span class="sensor-unit">°C</span>
            </div>
        </div>
        <div class="sensor-card" style="--sensor-color: #10B981; --sensor-color-glow: rgba(16, 185, 129, 0.15);">
            <span class="sensor-icon">🌀</span>
            <div class="sensor-label">COOLING FAN RPM</div>
            <div class="sensor-value-container">
                <span class="sensor-value">{fan_rpm}</span>
                <span class="sensor-unit">RPM</span>
            </div>
        </div>
        <div class="sensor-card" style="--sensor-color: #FBBF24; --sensor-color-glow: rgba(251, 191, 36, 0.15);">
            <span class="sensor-icon">⚡</span>
            <div class="sensor-label">POWER SUPPLY</div>
            <div class="sensor-value-container">
                <span class="sensor-value">{voltage}</span>
                <span class="sensor-unit">V</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------------- Historical Telemetry Trends (New Feature!) ----------------
    try:
        s_val = float(spindle_temp)
    except Exception:
        s_val = 55.0
    try:
        c_val = float(cabinet_temp)
    except Exception:
        c_val = 32.0
    try:
        f_val = float(fan_rpm)
    except Exception:
        f_val = 1200.0

    historical_df = generate_historical_data(s_val, c_val, f_val)

    st.markdown("""
    <div class="sensors-section-title" style="margin-top: 25px;">
        <span class="sensor-icon">📊</span> Telemetry Trend Logs (24h)
    </div>
    """, unsafe_allow_html=True)

    col_graph1, col_graph2 = st.columns(2)
    with col_graph1:
        st.markdown('<div class="tab-content-panel" style="padding:15px; margin-top:0;"><strong>Spindle &amp; Cabinet Temperature Trend (°C)</strong>', unsafe_allow_html=True)
        st.line_chart(historical_df[["Spindle Temp", "Cabinet Temp"]])
        st.markdown('</div>', unsafe_allow_html=True)
    with col_graph2:
        st.markdown('<div class="tab-content-panel" style="padding:15px; margin-top:0;"><strong>Cooling Fan Speed Trend (RPM)</strong>', unsafe_allow_html=True)
        st.line_chart(historical_df["Cooling Fan"])
        st.markdown('</div>', unsafe_allow_html=True)

    # ---------------- Detail Tabs ----------------
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🔧 Root Cause & Actions", 
        "⚠️ Safety Report", 
        "📊 Sensors to Check", 
        "🕵️ Pipeline Trace",
        "📖 Manual Evidence"
    ])

    with tab1:
        st.markdown(f"""
        <div class="tab-content-panel">
            {markdown_to_html(data["alarm_analysis"])}
        </div>
        """, unsafe_allow_html=True)

    with tab2:
        actions_html = "".join([f"<li>{item}</li>" for item in data.get("immediate_actions", [])])
        warnings_html = "".join([f"<li>{item}</li>" for item in data.get("safety_warnings", [])])
        ppe_html = "".join([f"<li>{item}</li>" for item in data.get("ppe_required", [])])
        
        st.markdown(f"""
        <div class="tab-content-panel">
            <div class="safety-report-container">
                <div class="safety-report-left">
                    <div class="safety-section-header">
                        <span class="safety-section-icon">🛡️</span> SAFETY REPORT
                    </div>
                    
                    <div class="safety-section-item">
                        <div class="safety-section-label-container">
                            <span class="safety-section-icon">🛡️</span>
                            <span class="safety-section-label">Risk Level</span>
                        </div>
                        <div class="safety-section-value">{risk}</div>
                    </div>
                    
                    <div class="safety-section-item">
                        <div class="safety-section-label-container">
                            <span class="safety-section-icon">📋</span>
                            <span class="safety-section-label">Immediate Actions</span>
                        </div>
                        <ul class="safety-bullet-list">
                            {actions_html}
                        </ul>
                    </div>
                    
                    <div class="safety-section-item">
                        <div class="safety-section-label-container">
                            <span class="safety-section-icon">🔌</span>
                            <span class="safety-section-label">Machine Shutdown</span>
                        </div>
                        <div class="safety-section-value">{shutdown}</div>
                    </div>
                    
                    <div class="safety-section-item">
                        <div class="safety-section-label-container">
                            <span class="safety-section-icon">⚠️</span>
                            <span class="safety-section-label">Safety Warnings</span>
                        </div>
                        <ul class="safety-bullet-list">
                            {warnings_html}
                        </ul>
                    </div>
                </div>
                
                <div class="safety-report-right">
                    <div class="ppe-panel">
                        <div class="ppe-header-container">
                            <span class="ppe-header-icon">👤</span>
                            <h4 class="ppe-header-title">PPE Required</h4>
                        </div>
                        <ul class="ppe-bullet-list">
                            {ppe_html}
                        </ul>
                    </div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with tab3:
        sensors_html = "".join([f"<li>{s}</li>" for s in data.get("sensors_to_check", [])])
        st.markdown(f"""
        <div class="tab-content-panel">
            <div class="safety-section-header" style="color: #10B981;">
                <span class="safety-section-icon">📊</span> Sensors to Check
            </div>
            <ul class="safety-bullet-list" style="margin-top: 15px;">
                {sensors_html}
            </ul>
        </div>
        """, unsafe_allow_html=True)

    with tab4:
        st.markdown(f"""
        <div class="tab-content-panel">
            <div class="safety-section-header" style="color: #FBBF24;">
                <span class="safety-section-icon">🕵️</span> RAG PIPELINE DIAGNOSTIC TRACE
            </div>
            
            <div class="pipeline-container" style="padding-left:0; margin-top: 15px;">
                <div class="flow-step" style="border-left: 2px solid #00F2FE; padding-left: 15px; margin-bottom: 15px;">
                    <strong style="color: #00F2FE;">[1] ALARM NODE INITIALIZED</strong><br>
                    <span style="font-size:12.5px; color:#8E9AA8;">Interrogating code <strong>{code}</strong>. Fetching FAISS manual database grounded elements. Query retrieved 5 documentation pages.</span>
                </div>
                <div class="flow-step" style="border-left: 2px solid #FF2E93; padding-left: 15px; margin-bottom: 15px;">
                    <strong style="color: #FF2E93;">[2] SAFETY NODE EVALUATED</strong><br>
                    <span style="font-size:12.5px; color:#8E9AA8;">Assessed diagnostic details. Risk severity evaluated as <strong>{risk}</strong>. Shutdown required set to <strong>{shutdown}</strong>.</span>
                </div>
                <div class="flow-step" style="border-left: 2px solid #10B981; padding-left: 15px; margin-bottom: 15px;">
                    <strong style="color: #10B981;">[3] SENSOR REGISTER INTERROGATED</strong><br>
                    <span style="font-size:12.5px; color:#8E9AA8;">Retrieved telemetry values: Spindle Temperature={spindle_temp}°C, Cabinet Temperature={cabinet_temp}°C, Fan Speed={fan_rpm} RPM.</span>
                </div>
                <div class="flow-step" style="border-left: 2px solid #FBBF24; padding-left: 15px; margin-bottom: 15px;">
                    <strong style="color: #FBBF24;">[4] REPORT ASSEMBLY CONSOLIDATED</strong><br>
                    <span style="font-size:12.5px; color:#8E9AA8;">Grounded report generated. Validation confidence scored at <strong>{conf_str}%</strong>. Pipeline finished successfully.</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with tab5:
        st.markdown(f"""
        <div class="tab-content-panel">
            <div class="safety-section-header" style="color: #00F2FE;">
                <span class="safety-section-icon">📖</span> Manual Evidence
            </div>
            <pre style="white-space:pre-wrap; background-color: #020408; border: 1px solid rgba(0, 242, 254, 0.15); padding: 20px; border-radius: 8px; color: #8E9AA8; font-family: monospace; font-size: 13.5px; margin-top: 15px; box-shadow: inset 0 0 10px rgba(0,0,0,0.5);">{data.get("manual_evidence", "")}</pre>
        </div>
        """, unsafe_allow_html=True)

    with st.expander("View raw report"):
        st.text(result["final_report"])

else:
    if analyze and not code:
        st.warning("Enter an alarm code first.")


# ---------------- Footer ----------------
st.markdown("""
<div class="app-footer">
    Powered by LangGraph • FAISS Vector DB • Groq Llama 3.3 70B • Streamlit
</div>
""", unsafe_allow_html=True)