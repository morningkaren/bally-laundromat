"""Laundromat sales tracker: tap an item, enter the quantity, save.

Sales go to Google Sheets. With no Google credentials configured, the app runs
in DEMO mode and writes to demo_sales.csv so you can try it right away.
"""
import csv
import hmac
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

BASE = Path(__file__).parent
DEMO_FILE = BASE / "demo_sales.csv"

SALE_COLUMNS = ["sale_id", "date", "time", "item", "quantity", "unit_price", "total"]
ITEM_COLUMNS = ["name", "price", "image", "emoji"]

# Used in demo mode, and to fill the "Items" tab the first time the app runs.
# After that, edit items and prices in the spreadsheet, not here.
# "image" is a file name in the images/ folder or a public image URL.
STARTER_ITEMS = [
    {"name": "Detergent", "price": 1.50, "image": "detergent.jpg", "emoji": "🧴"},
    {"name": "Fabric softener", "price": 1.25, "image": "softener.jpg", "emoji": "🌸"},
    {"name": "Dryer sheets", "price": 0.75, "image": "dryer_sheets.jpg", "emoji": "🍃"},
    {"name": "Bleach", "price": 1.00, "image": "bleach.jpg", "emoji": "🫧"},
    {"name": "Laundry bag", "price": 5.00, "image": "bag.jpg", "emoji": "🛍️"},
    {"name": "Snack", "price": 1.25, "image": "snack.jpg", "emoji": "🍫"},
]

st.set_page_config(page_title="Laundromat Sales", page_icon="🧺")


def secret(key, default=None):
    try:
        return st.secrets.get(key, default)
    except FileNotFoundError:  # no secrets.toml at all
        return default


DEMO = secret("gcp_service_account") is None
TZ = ZoneInfo(secret("timezone", "America/New_York"))


# ---------- Storage (change only this section to switch databases) ----------
@st.cache_resource
def get_workbook():
    import gspread

    client = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    book = client.open_by_key(st.secrets["sheet_id"])
    existing = {ws.title for ws in book.worksheets()}
    if "Sales" not in existing:
        ws = book.add_worksheet("Sales", rows=1000, cols=len(SALE_COLUMNS))
        ws.append_row(SALE_COLUMNS)
    if "Items" not in existing:
        ws = book.add_worksheet("Items", rows=100, cols=len(ITEM_COLUMNS))
        ws.append_rows([ITEM_COLUMNS] + [[i[c] for c in ITEM_COLUMNS] for i in STARTER_ITEMS])
    return book


@st.cache_data(ttl=60)
def load_items():
    if DEMO:
        return STARTER_ITEMS
    rows = get_workbook().worksheet("Items").get_all_records(
        value_render_option="UNFORMATTED_VALUE"
    )
    return [r for r in rows if str(r.get("name", "")).strip()]


@st.cache_data(ttl=15)
def load_sales():
    if DEMO:
        if not DEMO_FILE.exists():
            return []
        with DEMO_FILE.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    # FORMATTED_VALUE keeps dates readable, e.g. 2026-12-12
    return get_workbook().worksheet("Sales").get_all_records()


def save_row(row):
    if DEMO:
        is_new = not DEMO_FILE.exists()
        with DEMO_FILE.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(SALE_COLUMNS)
            writer.writerow(row)
    else:
        # append_row adds to the bottom, so two phones can save at the same time.
        get_workbook().worksheet("Sales").append_row(
            row, value_input_option="USER_ENTERED", table_range="A1"
        )
    load_sales.clear()


def record_sale(item_name, quantity, unit_price):
    now = datetime.now(TZ)  # the server clock is UTC, so convert explicitly
    save_row([
        "S-" + uuid.uuid4().hex[:8],
        now.strftime("%Y-%m-%d"),
        now.strftime("%H:%M:%S"),
        item_name,
        quantity,
        unit_price,
        round(quantity * unit_price, 2),
    ])


# ---------- Screens ----------
def require_pin():
    """Ask for the PIN once. It stays in the URL, so a home-screen shortcut skips it."""
    pin = str(secret("app_pin", ""))
    if not pin:
        return
    if hmac.compare_digest(st.query_params.get("pin", "").encode(), pin.encode()):
        return
    with st.form("login"):
        entered = st.text_input("Staff PIN", type="password")
        if st.form_submit_button("Open", width="stretch"):
            if hmac.compare_digest(entered.encode(), pin.encode()):
                st.query_params["pin"] = entered
                st.rerun()
            st.error("Wrong PIN")
    st.stop()


def show_picture(item):
    image = str(item.get("image", "")).strip()
    if image.startswith("https://"):
        st.image(image, width="stretch")
    elif image and (BASE / "images" / image).is_file():
        st.image(str(BASE / "images" / image), width="stretch")
    else:
        st.markdown(
            f"<div style='font-size:72px;text-align:center'>{item.get('emoji') or '🧺'}</div>",
            unsafe_allow_html=True,
        )


@st.dialog("Record sale")
def sale_dialog(item):
    price = float(item["price"])
    st.subheader(item["name"])
    quantity = st.number_input("Quantity sold", min_value=1, max_value=999, value=1, step=1)
    st.write(f"Total: **${quantity * price:,.2f}**")
    if st.button("Save sale", type="primary", width="stretch"):
        try:
            record_sale(item["name"], int(quantity), price)
        except Exception as error:
            st.error(f"Not confirmed. Check the sheet before trying again. ({error})")
            return
        st.session_state.flash = f"Saved: {quantity} × {item['name']}"
        st.rerun()


def item_grid(items):
    # A horizontal container wraps, giving two items per row on a phone.
    with st.container(horizontal=True):
        for number, item in enumerate(items):
            with st.container(width=150, border=True):
                show_picture(item)
                label = f"{item['name']}  \n${float(item['price']):.2f}"
                if st.button(label, key=f"item_{number}", width="stretch"):
                    sale_dialog(item)


@st.fragment(run_every=30)  # picks up sales entered on other phones
def todays_sales():
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    sales = [s for s in load_sales() if str(s["date"]) == today]
    total = sum(float(str(s["total"]).replace("$", "").replace(",", "")) for s in sales)
    st.metric("Sales today", f"${total:,.2f}")
    if not sales:
        return

    with st.expander("Today's entries"):
        st.dataframe(
            [{k: s[k] for k in ("time", "item", "quantity", "total")} for s in reversed(sales)],
            hide_index=True,
            width="stretch",
        )
        # Undo adds a negative row, so the history is never erased.
        undone = {str(s["sale_id"])[2:] for s in sales if str(s["sale_id"]).startswith("U-")}
        open_sales = [
            s for s in sales
            if str(s["sale_id"]).startswith("S-") and str(s["sale_id"])[2:] not in undone
        ]
        if open_sales:
            last = open_sales[-1]
            if st.button(f"Undo {last['quantity']} × {last['item']} ({last['time']})"):
                now = datetime.now(TZ)
                save_row([
                    "U-" + str(last["sale_id"])[2:],
                    now.strftime("%Y-%m-%d"),
                    now.strftime("%H:%M:%S"),
                    last["item"],
                    -int(last["quantity"]),
                    last["unit_price"],
                    -float(str(last["total"]).replace("$", "").replace(",", "")),
                ])
                st.rerun()


def main():
    require_pin()
    st.title("🧺 Sales")
    if DEMO:
        st.warning("Demo mode: sales are saved to a temporary file, not Google Sheets.")
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    try:
        item_grid(load_items())
        todays_sales()
    except Exception as error:
        st.error(f"Could not reach the spreadsheet: {error!r}")


main()
