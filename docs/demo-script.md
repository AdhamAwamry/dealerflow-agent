# CarService Agent — Demo Video Script (about 3 minutes)

A short screen recording for the portfolio. Speak slowly; short sentences are fine.
You can record on Windows for free with **Xbox Game Bar** (`Win + G` → Capture → Record)
or the **Snipping Tool** (video mode). Upload as *unlisted* on YouTube or directly on LinkedIn,
then add the link to the top of the README.

## Before you record

1. Open a terminal in the project folder and activate the environment: `.\.venv\Scripts\Activate.ps1`
2. Start the approval page: `streamlit run src/approval_app.py` (opens on http://localhost:8501)
3. In a second terminal, start the dashboard: `streamlit run src/dashboard_app.py` (next port, e.g. 8502)
4. On the approval page, click **↺ Reset demo data** in the sidebar, so all 30 messages are waiting.
5. Open the GitHub page in a third browser tab.
6. Close other windows and notifications. Zoom the browser to 110–125% so text is readable.

## Scenes

| # | Time | Show on screen | Say |
|---|---|---|---|
| 1 | 0:00–0:20 | GitHub README, top table | "Hi, I'm Adham. This is CarService Agent, a portfolio project. Car dealerships in Egypt get many WhatsApp and Facebook messages. Staff answer by hand, so replies are slow and leads get lost. I built an AI agent that helps." |
| 2 | 0:20–0:40 | Scroll to the use case diagram, then open `docs/business-analysis.md` briefly | "I started with a business analysis: the AS-IS and TO-BE process, use cases, requirements and KPIs. The code links back to these requirement IDs." |
| 3 | 0:40–1:15 | Approval page, role **Sales Representative**. Point at message **M02** (Franco: "3ayez a3mel test drive lel Jeep Compass yom el sabt…") | "This customer wrote in Franco: he wants a test drive of the Jeep Compass on Saturday morning. The agent understood the request, found a free slot on Saturday at 10, held it for 2 hours, and drafted a reply in Egyptian Arabic. Nothing is sent without a person." |
| 4 | 1:15–1:35 | Edit one word of the M02 reply, click **Approve & send**, show the green message | "I can edit the reply and approve it. Now the booking is confirmed, and the original draft is kept in the log." |
| 5 | 1:35–1:50 | Scroll to **M08** (C-Class, Saturday at 12) | "Here the C-Class is fully booked on Saturday, so the agent suggests the two nearest free times instead." |
| 6 | 1:50–2:05 | Switch the role to **Customer Service** | "Complaints go to customer service with high priority, before anything else." |
| 7 | 2:05–2:35 | Dashboard: KPI scorecard, then the slots chart | "This is the manager's dashboard, built on the KPIs from my analysis. All requests are saved as leads, there are zero double-bookings because the database blocks them, and here are the slots for the next two weeks." |
| 8 | 2:35–2:55 | Dashboard: accuracy per intent with the 90% target line | "I also measured accuracy honestly, on 40 new messages the system had never seen. The rule-based brain gets 60%, below my 90% target. It misses words it doesn't know, like 'بكام'. That's why I built a second brain using the Claude API, which can be switched on with one setting." |
| 9 | 2:55–3:10 | Back to the GitHub README | "Everything is on GitHub with 89 automatic tests. Thanks for watching." |

## Tips

- Practise once without recording. It's fine to cut mistakes afterwards (Clipchamp on Windows is free).
- Don't show the `.env` file or any API key on screen.
- If something looks different from the script, just describe what you see; honesty looks better than a perfect take.
