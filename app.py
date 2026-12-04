import base64
import hashlib
import hmac
import html
import io
import json
import os
import re
import time
from pathlib import Path

import pandas as pd
import qrcode
import requests
import streamlit as st

BASE_DIR = Path(__file__).parent
MENU_FILE = BASE_DIR / "menu.json"
GITHUB_API = "https://api.github.com"
ALLOWED_IMAGES = ["hot_drink.jpg", "cold_drink.jpg", "breakfast.jpg"]

st.set_page_config(page_title="Café 128", page_icon="☕", layout="wide")

def secret(name, default=""):
    try:
        value = st.secrets.get(name, default)
    except Exception:
        value = default
    return str(value or os.environ.get(name, default))

def github_settings():
    return {"token": secret("GITHUB_TOKEN"), "repo": secret("GITHUB_REPO"),
            "branch": secret("GITHUB_BRANCH", "main")}

def github_enabled():
    c = github_settings()
    return bool(c["token"] and c["repo"])

def github_headers(token):
    return {"Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"}

def is_cloud():
    env = secret("APP_ENV", "").lower()
    if env:
        return env != "local"
    return Path("/mount/src").exists()

@st.cache_data(ttl=60, show_spinner=False)
def load_menu():
    if github_enabled():
        c = github_settings()
        url = f"{GITHUB_API}/repos/{c['repo']}/contents/menu.json"
        r = requests.get(url, headers=github_headers(c["token"]),
                         params={"ref": c["branch"]}, timeout=20)
        r.raise_for_status()
        return json.loads(base64.b64decode(r.json()["content"]).decode("utf-8"))
    with MENU_FILE.open(encoding="utf-8") as f:
        return json.load(f)

def save_menu(data):
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if github_enabled():
        c = github_settings()
        url = f"{GITHUB_API}/repos/{c['repo']}/contents/menu.json"
        headers = github_headers(c["token"])
        current = requests.get(url, headers=headers,
                               params={"ref": c["branch"]}, timeout=20)
        current.raise_for_status()
        payload = {"message": "Update Café 128 menu", "content":
                   base64.b64encode(raw.encode()).decode(),
                   "sha": current.json()["sha"], "branch": c["branch"]}
        r = requests.put(url, headers=headers, json=payload, timeout=20)
        r.raise_for_status()
        load_menu.clear()
        return "GitHub"
    if is_cloud():
        raise RuntimeError("ذخیره دائمی تنظیم نشده؛ Secrets گیت‌هاب را وارد کنید.")
    MENU_FILE.write_text(raw, encoding="utf-8")
    load_menu.clear()
    return "فایل محلی"

def admin_password():
    return secret("ADMIN_PASSWORD")

def validate_menu(data):
    if not isinstance(data, dict) or not isinstance(data.get("categories"), list):
        raise ValueError("ساختار منو معتبر نیست.")
    names = set()
    for cat in data["categories"]:
        name = str(cat.get("name", "")).strip()
        if not name or name in names:
            raise ValueError("نام دسته‌بندی خالی یا تکراری است.")
        names.add(name)
        if cat.get("image") not in ALLOWED_IMAGES:
            raise ValueError(f"تصویر دسته‌بندی «{name}» معتبر نیست.")
        if not isinstance(cat.get("items", []), list):
            raise ValueError("فهرست محصولات معتبر نیست.")
        for item in cat.get("items", []):
            item_name = str(item.get("name", "")).strip()
            price = str(item.get("price", "")).strip()
            if not item_name:
                raise ValueError("نام محصول نمی‌تواند خالی باشد.")
            if not price or not re.fullmatch(r"[0-9۰-۹٠-٩٬,.\s]+", price):
                raise ValueError(f"قیمت محصول «{item_name}» باید عددی باشد.")

def clean(value):
    return "" if pd.isna(value) else str(value).strip()

def reset_editor_state():
    for key in list(st.session_state.keys()):
        if key.startswith(("cat_name_", "cat_img_", "items_")):
            del st.session_state[key]

@st.cache_data(show_spinner=False)
def image_b64(filename):
    path = BASE_DIR / filename
    if not path.exists():
        return ""
    return base64.b64encode(path.read_bytes()).decode()

def make_qr(url):
    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#2b1005", back_color="#fff3df")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()

try:
    menu = load_menu()
    validate_menu(menu)
except Exception as exc:
    st.error("بارگذاری منو ناموفق بود. تنظیمات و فایل menu.json را بررسی کنید.")
    st.exception(exc)
    st.stop()

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"],[data-testid="stAppViewContainer"]{background:#210b02;color:#f5dfbd;font-family:'Vazirmatn',sans-serif}
[data-testid="stHeader"]{background:transparent}
[data-testid="stToolbar"],footer{visibility:hidden}
.block-container{max-width:1500px;padding:.7rem 1rem 2rem}
.menu-card{direction:rtl;background:linear-gradient(145deg,#fff3df,#f3dfc1);color:#4a2412;border:2px solid #d6a36e;border-radius:26px;padding:15px 18px 20px;min-height:350px;box-shadow:0 10px 28px #0005;margin-bottom:12px}
.card-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:95px;border-bottom:2px solid #bd8758;padding-bottom:10px;margin-bottom:10px}
.card-heading h2{color:#4a2412;font-size:clamp(18px,1.8vw,27px);font-weight:800;margin:0}
.card-image{width:112px;height:85px;object-fit:contain}
.menu-row{display:flex;justify-content:space-between;gap:8px;direction:rtl;padding:10px 2px;border-bottom:1px solid #75482725;color:#4a2412;font-size:clamp(14px,1.35vw,19px);font-weight:600}
.menu-row:last-child{border:0}.menu-price{white-space:nowrap}
.stButton button{background:#d6a36e;color:#2b1005;border:0;font-weight:700;border-radius:10px}
.stButton button:hover{background:#f0c99d;color:#2b1005}
div[data-testid="stExpander"]{border:1px solid #bd8758;border-radius:12px;background:#2b1005}
label,p,span{font-family:'Vazirmatn',sans-serif}
@media(max-width:700px){.menu-card{min-height:unset}.card-image{width:85px;height:72px}}
</style>
""", unsafe_allow_html=True)

header = BASE_DIR / "header.jpg"
if header.exists():
    st.image(str(header), use_container_width=True)
st.markdown("<h1 style='text-align:center;color:#f5dfbd'>منوی کافه ۱۲۸</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center;color:#d6a36e'>طعم خوب، لحظه‌های به‌یادماندنی</p>", unsafe_allow_html=True)

order = ["صبحانه‌ها", "نوشیدنی‌های سرد", "نوشیدنی‌های گرم"]
cats = menu["categories"]
sorted_cats = [c for n in order for c in cats if c["name"] == n]
sorted_cats += [c for c in cats if c["name"] not in order]
cols = st.columns(3, gap="medium")
for i, cat in enumerate(sorted_cats):
    with cols[i % 3]:
        encoded = image_b64(cat["image"])
        rows = "".join(
            '<div class="menu-row"><span>' + html.escape(str(x["name"])) +
            '</span><span class="menu-price">' + html.escape(str(x["price"])) +
            ' تومان</span></div>' for x in cat.get("items", [])
        )
        st.markdown(
            '<section class="menu-card"><div class="card-heading"><h2>' +
            html.escape(cat["name"]) + '</h2><img class="card-image" src="data:image/jpeg;base64,' +
            encoded + '"></div>' + rows + '</section>', unsafe_allow_html=True)

st.markdown("<div style='text-align:center;color:#d6a36e;font-size:32px'>❧</div>", unsafe_allow_html=True)

with st.expander("🔐 ورود مدیریت"):
    password = admin_password()
    if not password:
        st.warning("رمز مدیریت تنظیم نشده است. در فایل secrets.toml مقدار ADMIN_PASSWORD را قرار دهید.")
    elif not st.session_state.get("admin_authenticated", False):
        # Temporary lockout after repeated failed attempts (per browser session).
        now = time.time()
        locked_until = st.session_state.get("login_locked_until", 0)
        if now < locked_until:
            st.error(f"به‌دلیل تلاش ناموفق متعدد، ورود موقتاً قفل است. {int(locked_until-now)} ثانیه دیگر تلاش کنید.")
        else:
            with st.form("login"):
                entered = st.text_input("رمز عبور مدیر", type="password")
                submit = st.form_submit_button("ورود")
            if submit:
                attempts = st.session_state.get("login_attempts", 0)
                if hmac.compare_digest(entered.encode("utf-8"), password.encode("utf-8")):
                    st.session_state.admin_authenticated = True
                    st.session_state.login_attempts = 0
                    st.rerun()
                attempts += 1
                st.session_state.login_attempts = attempts
                if attempts >= 5:
                    st.session_state.login_locked_until = time.time() + 60
                    st.session_state.login_attempts = 0
                st.error("رمز عبور نادرست است.")
    else:
        a, b = st.columns([5, 1])
        a.success("وارد پنل مدیریت شده‌اید.")
        if b.button("خروج"):
            st.session_state.admin_authenticated = False
            st.rerun()

        flash = st.session_state.pop("flash", None)
        if flash:
            st.success(flash)

        st.subheader("مدیریت دسته‌بندی‌ها و محصولات")
        edited_categories = []
        image_options = ALLOWED_IMAGES
        for idx, cat in enumerate(menu["categories"]):
            with st.container(border=True):
                st.markdown(f"### {cat['name']}")
                c1, c2 = st.columns([3, 2])
                new_name = c1.text_input("نام دسته‌بندی", value=cat["name"], key=f"cat_name_{idx}")
                current_image = cat["image"] if cat["image"] in image_options else image_options[0]
                new_image = c2.selectbox("تصویر دسته‌بندی", image_options,
                                         index=image_options.index(current_image), key=f"cat_img_{idx}")
                frame = pd.DataFrame(cat.get("items", []), columns=["name", "price"])
                edited = st.data_editor(frame, num_rows="dynamic", use_container_width=True,
                    key=f"items_{idx}",
                    column_config={
                        "name": st.column_config.TextColumn("نام محصول", required=True),
                        "price": st.column_config.TextColumn("قیمت (تومان)", required=True)
                    })
                edited_categories.append({"name": new_name.strip(), "image": new_image,
                    "items": [{"name": clean(r["name"]), "price": clean(r["price"])}
                              for _, r in edited.iterrows() if clean(r["name"])]})
                if st.button(f"حذف دسته‌بندی «{cat['name']}»", key=f"delete_{idx}"):
                    st.session_state["delete_category"] = idx
                    st.rerun()

        if "delete_category" in st.session_state:
            idx = st.session_state.pop("delete_category")
            edited_categories.pop(idx)
            new_data = dict(menu); new_data["categories"] = edited_categories
            try:
                validate_menu(new_data); save_menu(new_data)
                reset_editor_state()
                st.session_state["flash"] = "دسته‌بندی حذف شد."
                st.rerun()
            except Exception as e:
                st.error(f"حذف انجام نشد: {e}")

        st.markdown("#### افزودن دسته‌بندی جدید")
        with st.form("add_category"):
            n1, n2 = st.columns(2)
            add_name = n1.text_input("نام دسته‌بندی جدید")
            add_image = n2.selectbox("تصویر", image_options)
            add_clicked = st.form_submit_button("افزودن دسته‌بندی")
        if add_clicked:
            new_data = dict(menu)
            new_data["categories"] = edited_categories + [{"name": add_name.strip(),
                "image": add_image, "items": []}]
            try:
                validate_menu(new_data); save_menu(new_data)
                st.session_state["flash"] = "دسته‌بندی اضافه شد."
                st.rerun()
            except Exception as e:
                st.error(f"افزودن انجام نشد: {e}")

        if st.button("💾 ذخیره همه تغییرات", type="primary"):
            new_data = dict(menu); new_data["categories"] = edited_categories
            try:
                validate_menu(new_data)
                destination = save_menu(new_data)
                st.session_state["flash"] = f"تغییرات در {destination} ذخیره شد."
                st.rerun()
            except requests.RequestException as e:
                st.error(f"ارتباط با GitHub ناموفق بود: {e}")
            except Exception as e:
                st.error(f"ذخیره‌سازی ناموفق بود: {e}")

        st.divider()
        st.subheader("ساخت QR Code منو")
        menu_url = st.text_input("آدرس اینترنتی منو را وارد کنید", placeholder="https://your-menu.streamlit.app")
        if menu_url:
            if re.match(r"^https?://", menu_url.strip()):
                png = make_qr(menu_url.strip())
                st.image(png, width=220)
                st.download_button("دانلود QR Code", data=png, file_name="cafe128_qr.png",
                                   mime="image/png")
            else:
                st.warning("آدرس باید با http:// یا https:// شروع شود.")
