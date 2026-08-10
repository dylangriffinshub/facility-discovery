# How to use Facility Discovery (for the client)

You do not need to install anything or write code. Facility Discovery runs as a
web app. Open the link, type a company, and get a list of that company's
facilities.

## 1. Open the app

Open the deployed app URL in any browser. (Your contractor will share the live
link; it looks like `https://something.streamlit.app`.)

## 2. Enter a company

One box at the top:

- **Company domain** — required. Type the company's website domain only, with no
  `https://` or `www.`. Example: `acme.com`.

That is the only input. The agent handles everything else.

## 3. Run it

Press the **Discover facilities** button (or it runs on submit). The agent then
works autonomously:


## 4. Read the results

The app shows three tabs:

**Official facilities** — the main list. Every row is a real, officially
supported facility (manufacturing plant, warehouse, distribution center, or
fulfillment center). Each row shows:

- Facility name
- Type (Plant / Warehouse / Distribution Center / Fulfillment Center)
- Address and city
- A **confidence** level (high / medium / low) for how sure the extraction is
- The **exact source URL** the information came from
- A short **evidence** snippet from that page

Use the type filter at the top to narrow the list (e.g. show only
distribution centers).

**Excluded** — facilities the tool deliberately left off the official list:
offices, retail stores, and R&D sites. Shown so you can confirm what was
filtered out.

**Source audit** — every web page the tool looked at, with a status of
confirmed, review, or failed, plus any reason a page failed. This is the
transparency trail: you can see exactly what was checked.

## 5. Download the list

Press **Download official facilities (CSV)** to save the list as a spreadsheet
(Excel / Google Sheets / Numbers). The CSV contains name, type, address, city,
region, confidence, status, source URL, and evidence for every official
facility — ready to share or load into a database.

## 6. Try another company

Change the domain and press **Discover facilities** again. The same tool works
for any company — there is no separate setup per client. To improve accuracy on
a specific account, run that account's real domains as test cases and the
contractor tunes the shared extraction rules.

## What it does and does not do

- **Does:** find manufacturing plants, warehouses, distribution centers, and
  fulfillment centers from a company's own web presence; keep the source URL
  and evidence for every row; label confidence; exclude offices/retail/R&D;
  stop after a set number of sources.
- **Does not:** claim perfect coverage of every location, or use unverified
  third-party sources. Accuracy of the listed facilities is prioritized over
  finding every possible site.
