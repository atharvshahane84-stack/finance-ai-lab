# FinLens AI

A local equity research dashboard built with Python, Streamlit, Plotly and SQLite. Follow a company from its annual statements through peer comparison, valuation and a PDF research brief.

**[Read the sample Sun Pharma research brief](docs/Sun-Pharma-FY26.pdf)** · [Sources and calculations](docs/methodology.md) · [Example input](data/statements.csv)

## The first case study

Why did Sun Pharma's profit rise while cash after capital expenditure fell? In FY26, sales rose 11.2% and profit attributable to owners rose 5.0%. Operating cash flow fell by ₹1,652.91 crore and cash capex rose by ₹1,480.79 crore. Together those movements explain the ₹3,133.70 crore decline in cash after capex. The FY26 cash flow statement identifies higher cash taxes and larger receivable outflows as areas to investigate.

Open **Overview** for the trend, **Financials** for the underlying figures and **Research desk** for the relevant source notes. Use **Peer comparison** to check Cipla over the same year. Both companies have ten years of headline data and two years of detailed statements. The calculations and annual report references are documented in [methodology.md](docs/methodology.md).

## Start on Windows

1. Extract the whole project. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with the Python launcher if needed.
2. Open the folder containing this README and double-click **Start FinLens.bat**. The first run needs internet access to install packages. A private environment is created under `%LOCALAPPDATA%\FinLensAI\venv`.
3. Keep the terminal open. If the browser does not open, use the local address displayed there, usually http://localhost:8501. Press Ctrl+C in that terminal when finished.

The launcher also tries Python 3.13. The tested environment was Python 3.12 on Linux. The standard interface, search, model and PDF export work without an AI account or API key.

### Manual installation

Run these commands in the project directory containing `app.py`. On Windows PowerShell use the following.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

On macOS or Linux use the following.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
```

## Explore the model

| Workspace | What to try |
| --- | --- |
| Overview | Switch between 3, 5 and 10 years. Review the cash chart and investigate the flagged items. |
| Financials | Compare statements, examine profitability, liquidity, activity, solvency and cash quality. Reconcile ROE using three-step DuPont. |
| Peer comparison | Select a common year and peer. Enter comparable historical rupee prices to calculate P/E, P/B, P/S and EV/EBITDA. There is no live market feed. |
| Valuation | Set the operating assumptions and calculate WACC. Review the five-year FCFF forecast, terminal value, scenarios, 5×5 sensitivity grid and equity bridge. |
| Research desk | Search financial results, source notes and uploaded documents. Save your own conclusions with supporting page numbers. |
| Reports | Download a PDF with peer data, model assumptions, risk checks and saved notes. Export computed financials and forecasts in CSV. |
| Data manager | Download a sample import template, preview new rows and save them locally. |

### Add another company

Download the template in **Data manager**. Replace the two example companies with your own annual rows. Use plain numbers in INR crore and crore shares. Year is the fiscal end year. Keep all headings. Only `rd` is optional. Capex is positive and cash flows are signed. Avoid currency symbols or thousands separators. Provide consecutive years for returns and growth.

Upload UTF-8 CSV or an XLSX workbook with values on its first sheet. Use up to 500 rows and 2 MB per import. The app checks the schema and selected balance sheet relationships. Confirm the preview before saving. Existing symbol-year pairs are updated. Bundled symbols are protected. Use a different ticker to experiment with them.

### Research with or without a model

**Evidence search** ranks passages by keyword matches. Text PDFs up to 600 pages or 25 MB, plain text and Markdown are supported. PDF numbers count from the first file page. Convert scanned pages with OCR first. The example notes summarize selected disclosures. Full copyrighted reports are not bundled. Financial statements enter through the structured template, separately from document search.

**Optional Ollama setup** uses the [local Ollama service](https://docs.ollama.com/quickstart) with a model that supports tools. For example, install Ollama, start it, then run the following once.

```bash
ollama pull qwen3:4b
```

Select **Ask Ollama** and enter the installed model name. The app sends the question and excerpts to `127.0.0.1:11434/api/chat`. The model can request one more round of read-only evidence searches. The app does not give it shell, file-writing or market access. Use a locally installed model and verify its configuration before using private data. Review every numbered citation. Save verified findings manually to include them in your report. If the service fails, local search still works.

## Storage and limitations

This is a single-user, local application. Keep it bound to loopback. It has no authentication or tenant separation. A public deployment would require isolation of notes, uploads, model access and database storage. GitHub stores the source code and cannot run this Python server through GitHub Pages.

- Imported rows and saved notes persist in `~/.finlens/workspace.sqlite3`. Set `FINLENS_HOME` to change the directory. Back it up before changing your data.
- Indexed documents, prices and valuation settings are session-only. Refreshing or restarting can clear them. Download your work first. The PDF uses Latin fonts. Use the UTF-8 notes download for other scripts.
- The DCF uses educational assumptions at fiscal year end. It does not account for every corporate action or security claim. A dash indicates a missing or undefined calculation. Always check original filings.
- If setup fails, check the Python version, network access and the first pip error. The manual commands create a fresh environment. If a port is occupied, append `--server.port 8502` to the run command.

## Code and tests

The app entry point is `app.py`. The `finlens` package separates data validation and SQLite storage, financial calculations, evidence retrieval, PDF creation and visual components. The sample source rows are in `data/`.

Run from the project directory with the same interpreter used for the app.

```bash
python -m unittest discover -s tests -v
```

Tests cover ratio reconciliation, DCF and terminal constraints, invalid imports, spreadsheet and database round trips, PDF extraction, navigation and a simulated Ollama tool call. No live model or market access is required.

## Add to an existing GitHub repository

Upload the extracted `finlens-ai` directory as a folder, including its subfolders. This keeps the repository's own README and ignore rules intact. Do not upload your virtual environment, database, personal reports or secrets. Link the project from the root README with the following Markdown.

```markdown
[FinLens AI — Equity research dashboard](./finlens-ai/)
```
