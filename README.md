# DealerFlow AI 🚗🤖

An AI agent that helps a car dealership answer customer messages faster: it understands what the customer wants, checks available slots, drafts a reply, and saves every lead. A human approves replies before they are sent.

> Portfolio project by Adham, built with **Claude Code**. 🚧 Work in progress.

## Why
Dealership staff answer WhatsApp and Facebook messages by hand. Replies are slow, leads get lost, and managers have no clear numbers. See the full analysis in [docs/business-analysis.md](docs/business-analysis.md).

## Use case diagram
![Use Case Diagram](docs/diagrams/use-case.svg)

## Project structure
```
dealerflow-ai/
├── data/          fake customer messages + slots (test data only)
├── docs/          business analysis and diagrams
├── src/           the agent's Python code
├── tests/         accuracy and code checks
├── .env.example   template for settings (copy to .env)
└── requirements.txt
```

## Getting started (Windows)
```powershell
git clone https://github.com/AdhamAwamry/dealerflow-agent.git
cd dealerflow-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

## Status
- [x] Project setup (folders, virtual environment, Git)
- [x] Business analysis (AS-IS / TO-BE, use cases, requirements, KPIs)
- [ ] Agent (mock mode)
- [ ] Claude API integration
- [ ] Human approval step
- [ ] KPI dashboard
