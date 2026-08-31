from pathlib import Path

readme = r"""# 🤖 Agentic AI CNC Maintenance Assistant

An **Agentic AI-powered CNC Maintenance Assistant** that analyzes CNC machine alarms, retrieves relevant information from a machine maintenance manual, evaluates safety requirements, and generates a structured maintenance report.

The system combines **Retrieval-Augmented Generation (RAG)** with a **LangGraph multi-agent workflow**, a **FastAPI backend**, and a **React/Vite frontend**.

---

## 🚀 Overview

CNC machines generate alarms, sensor readings, and maintenance events that require quick and accurate analysis.

This project provides an AI-assisted maintenance workflow that can:

- 🔧 Analyze CNC alarm codes
- 📚 Retrieve relevant information from the CNC maintenance manual
- 🤖 Generate AI-based root-cause analysis
- 🛡️ Perform safety assessment
- 🌡️ Display machine sensor information
- 📊 Generate a structured maintenance report
- 🧠 Use multiple agents orchestrated with LangGraph
- ⚡ Expose the AI pipeline through FastAPI
- 💻 Provide a React-based dashboard

---

## 🏗️ System Architecture

```text
                    ┌─────────────────────────┐
                    │     React Frontend      │
                    │       Vite + React      │
                    └────────────┬────────────┘
                                 │
                                 │ REST API
                                 ▼
                    ┌─────────────────────────┐
                    │      FastAPI Server     │
                    └────────────┬────────────┘
                                 │
                                 ▼
                    ┌─────────────────────────┐
                    │    LangGraph Workflow   │
                    └────────────┬────────────┘
                                 │
              ┌──────────────────┼──────────────────┐
              │                  │                  │
              ▼                  ▼                  ▼
       Alarm Analysis       Safety Agent       Sensor Agent
              │                  │                  │
              └──────────────────┼──────────────────┘
                                 ▼
                       ┌───────────────────┐
                       │    Report Agent   │
                       └─────────┬─────────┘
                                 │
                                 ▼
                    ┌─────────────────────────┐
                    │   Structured Report     │
                    └─────────────────────────┘
```
