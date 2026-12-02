# Dashboard Project Plan
## 1. Goal
What decision or question will this dashboard help with?
> Example: "Track CO₂ emissions by country and spot which are rising fastest."
## 2. Audience
Who will use it, and how technical are they?
> Example: Team members, non-technical, viewing weekly.
## 3. Key questions (3–5 max)
1. What is the overall total / trend?
2. Which categories are biggest?
3. How has it changed over time?
4. What happens if X changes by Y%?
## 4. Data source
- Source: (URL / API / CSV)
- Licence: (is it free to use and republish?)
- Size: (rows / MB)
- Refresh frequency: (daily / weekly / monthly)
## 5. KPIs (headline numbers)
- KPI 1: Total of ___
- KPI 2: Average of ___
- KPI 3: Change vs ___
## 6. Views / charts
| Question | Chart | Interaction |
|---|---|---|
| Biggest categories | Bar | Click a bar to drill down |
| Trend | Line | Date / range filter |
| Relationships | Scatter | Choose axes, colour |
| Scenarios | KPI cards | What-if slider |
## 7. Success criteria
- Loads in < 5 seconds
- Updates automatically without manual work
- A non-technical user can answer Q1–Q4 alone
## 8. Risks
- Source changes format → add data checks
- File too large → filter / aggregate in the fetch script
- Sensitive data → keep repo private or don't publish
