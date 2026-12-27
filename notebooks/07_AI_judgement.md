# M7 AI Judgment: Zippto Night Owl

Prepared by: Payal Gangwani

## 1. Where AI helped

- Writing pandas code to clean about 340,000 raw order rows: city names, test orders, duplicates and mixed UTC and IST timestamps.
- Writing SQL queries for the business questions and the experiment readout.
- Building the Streamlit dashboard and its "Ask the data" chat.

## 2. How I checked it

- I checked row counts and city names after cleaning: 335,647 rows and 4 cities.
- I ran database checks: 0 test orders, 0 duplicate rows and 0 missing IST timestamps.
- I compared night hours and dates with the definitions in questions.md.

## 3. One place AI was wrong

- **The error:** An AI assistant told me that removing duplicates by order_id was deleting refund rows. It said this before checking the result on my data.
- **How I checked it:** I changed the key to order_id and status, reran the cleaning and compared the row counts.
- **What I found:** The count stayed at 335,647, so no refund rows had been deleted. The claim was wrong.
- **What I learned:** I test an AI suggestion on my own data before I accept it.