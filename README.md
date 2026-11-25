<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./assets/banner-light.svg" />
  <img alt="Karthik Jr — Security Systems & AI Engineer" src="./assets/banner-dark.svg" width="840" />
</picture>

<br/>

[karthikjr.web.app](https://karthikjr.web.app/) &nbsp;·&nbsp;
[hackerone.com/karthikjr](https://hackerone.com/karthikjr) &nbsp;·&nbsp;
[linkedin.com/in/karthikjr48](https://www.linkedin.com/in/karthikjr48/) &nbsp;·&nbsp;
[x.com/karthikjr_11](https://x.com/karthikjr_11) &nbsp;·&nbsp;
[devpost](https://devpost.com/loyolaignatiuskarthik) &nbsp;·&nbsp;
`karthikjr11@outlook.com`

</div>

---

Security-driven software and AI systems engineer studying B.Sc. Computer Science at Loyola College, Chennai (2024–2027). Focus sits at the boundary between defensive telemetry (packet forensics, SIEM correlation, OWASP remediation) and production backend systems that enforce strict trust boundaries.

Currently building **AegisFlow** (zero-egress SOC automation on Atlassian Forge) and maintaining **Transaction-Autopilot**, alongside web security testing on HackerOne.

---

### Selected Systems

<table>
  <thead>
    <tr>
      <th width="26%">System</th>
      <th width="49%">Architecture &amp; Engineering</th>
      <th width="25%">Verification &amp; Stack</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>
        <strong><a href="https://github.com/Karthikjr48/transaction-autopilot">transaction-autopilot</a></strong><br/>
        <sub><a href="https://transaction-autopilot.onrender.com">Live</a> · <a href="https://devpost.com/software/transaction-autopilot">Devpost</a> · <a href="https://youtu.be/9OifuYrkzus">Video</a></sub>
      </td>
      <td>
        Autonomous PayPal Orders v2 checkout forensics, Customer Disputes API v1 rebuttal synthesis, and idempotent Resend payment recovery. Separates public merchant state from internal operator telemetry across dual ports (<code>3000</code> / <code>5000</code>) with HMAC-SHA256 webhook verification and zero-dollar financial scrubbing.
      </td>
      <td>
        <code>145/145</code> passing checks (OAuth, security, role isolation, privacy)<br/>
        <sub>React 19 · TypeScript · Express · Groq LPU</sub>
      </td>
    </tr>
    <tr>
      <td>
        <strong>AegisFlow</strong><br/>
        <sub>Codegeist 2026 Build · Private Dev</sub>
      </td>
      <td>
        Zero-egress SOC War Room running natively on Atlassian Forge. Correlates Jira incidents, Confluence runbooks, and Teamwork Graph responders using in-tenant Claude inference (<code>@forge/llm</code>), triggers background triage on issue creation, spawns containment subtasks, and exposes 6 tools over Atlassian MCP (<code>rovo:mcp</code> + <code>SKILL.md</code>).
      </td>
      <td>
        <code>Runs on Atlassian</code> eligible (zero external data egress)<br/>
        <sub>Atlassian Forge · Rovo · MCP · React</sub>
      </td>
    </tr>
    <tr>
      <td>
        <strong><a href="https://github.com/Karthikjr48/loyola-ai-assistant">loyola-ai-assistant</a></strong><br/>
        <sub><a href="https://chatbotloyola.pages.dev/">Live Deployment</a></sub>
      </td>
      <td>
        Dual-LLM institutional assistant for Loyola College featuring Groq LLaMA-3.1 and Gemini routing, offline JSON knowledge-base fallback for zero-downtime operation, and strict institutional response guardrails.
      </td>
      <td>
        Edge-deployed on Cloudflare Pages<br/>
        <sub>JavaScript · Groq · Gemini · Cloudflare</sub>
      </td>
    </tr>
    <tr>
      <td>
        <strong>Security Tooling &amp; Client Web</strong><br/>
        <sub><a href="https://karthikjr.web.app/cybersecurity.html">Security Overview</a> · <a href="https://github.com/Karthikjr48/foodo">foodo</a></sub>
      </td>
      <td>
        Asynchronous Python/FastAPI heuristic web scanner for reflected XSS, SQLi indicators, and missing security headers; plus hardened PHP 8 / MySQL PDO transactional architecture (<code>foodo</code>) and bespoke Shopify Liquid storefront engineering (Yalvista).
      </td>
      <td>
        Defensive &amp; full-stack delivery<br/>
        <sub>Python 3 · FastAPI · PHP 8 · MySQL · Liquid</sub>
      </td>
    </tr>
  </tbody>
</table>

---

### Live Telemetry

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/telemetry-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./assets/telemetry-light.svg" />
  <img alt="Live GitHub Repository and Language Telemetry" src="./assets/telemetry-dark.svg" width="840" />
</picture>

</div>

---

### Technical Matrix

| Domain | Tooling &amp; Standards |
|---|---|
| **Security &amp; Forensics** | Wireshark, tcpdump, Suricata / Snort, Splunk SIEM, MITRE ATT&amp;CK, NIST SP 800-61r2, OWASP Top 10, HackerOne |
| **AI &amp; Agent Protocols** | Atlassian Forge (`@forge/llm`, Rovo Agents), Model Context Protocol (`rovo:mcp`), `SKILL.md`, Groq LPU, Gemini API |
| **Backend &amp; Data** | TypeScript, JavaScript, Node.js, Express, Python 3, FastAPI, PHP 8, MySQL (PDO), PayPal Orders v2 &amp; Disputes API |
| **Frontend &amp; Infra** | React 19, Tailwind CSS, Shopify Liquid, Cloudflare Workers / Pages, Firebase Hosting, Render, GitHub Actions |

---

### Education &amp; Credentials

- **B.Sc. Computer Science** — Loyola College (Autonomous), Chennai (`2024 – 2027`)
- **AWS Academy Graduate** — Cloud Foundations (`2024`)
- **Deloitte Australia** — Cyber Job Simulation, Forage (`2024`)
- **HackerOne** — Security Researcher Profile ([`hackerone.com/karthikjr`](https://hackerone.com/karthikjr))

---

```sh
curl -s https://karthikjr.web.app/api/profile.json
```
