# Laundromat sales tracker

Tap an item, enter the quantity, save. Each sale is a new row in Google Sheets.

## 1. Try it on your computer (about 10 minutes)
1. Install Python 3.11 or newer from python.org.
2. In a terminal, inside this folder:

       pip install -r requirements.txt
       streamlit run app.py

With no credentials it runs in demo mode and writes to `demo_sales.csv`.

## 2. Connect Google Sheets (about 20 minutes, no credit card)
1. Create a blank Google Sheet. Copy the ID from its URL (between `/d/` and `/edit`).
2. At console.cloud.google.com, create a project.
3. APIs & Services > Library > enable **Google Sheets API**.
4. IAM & Admin > Service Accounts > Create service account (no roles needed).
5. Open it > Keys > Add key > Create new key > **JSON**. Keep the file private.
6. Share your sheet with the service account's email address as **Editor**.
7. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in.
8. Run the app again. It creates the `Sales` and `Items` tabs.
9. Edit names and prices in the `Items` tab (changes show within a minute).

## 3. Put it online
1. Create a GitHub account and a repository. Upload this folder
   **without** `secrets.toml` or the JSON key. (Uploading in the browser ignores
   `.gitignore`, so check the file list yourself.)
2. At share.streamlit.io, sign in with GitHub > Create app > pick the repo and `app.py`.
3. Advanced settings > paste your secrets > Deploy.
4. On the phone, open the link, enter the PIN, then use "Add to Home Screen".

## Pictures
Put square photos in `images/` using the names in the `Items` tab
(for example `detergent.jpg`), about 400 x 400 pixels so they load fast.
Then upload them to GitHub. Items without a photo show an emoji.

## Things to know
- A free Streamlit app sleeps after 12 hours without visitors. The first person
  to open it then taps a wake-up button and waits.
- The PIN stays in the address so the shortcut opens directly. Anyone with that
  full link can record sales, so do not share it. To revoke it, change the PIN.
- Do not rename or reorder the columns in the `Sales` tab. For reports, add a new
  tab, for example with units and revenue per item:

      =QUERY(Sales!A:G, "select D, sum(E), sum(G) where D is not null group by D", 1)

## Track stock on hand (optional, no code changes)
In the `Items` tab, add the headings `starting_stock` in E1 and `on_hand` in F1.
Type your counted stock in E, put this in F2 and copy it down:

    =E2-SUMIF(Sales!D:D, A2, Sales!E:E)

`starting_stock` should be your first count plus everything restocked since.
Keep item names unchanged, because sales are matched by name.
#bally-laundromat
