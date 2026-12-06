from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st
import db

st.set_page_config(
    page_title="Облік витрат на ремонт",
    layout="wide",
)

db.init_db()

AUTHOR_IMG = Path(__file__).resolve().parent / "assets" / "author.jpg"
UNITS = ["шт.", "м²", "міш.", "відра", "рул.", "л", "кг", "м"]


def page_overview():
    st.title("Облік витрат на ремонт")
    st.caption("Контроль закупівель матеріалів і бюджету по кімнатах")

    rooms = db.list_rooms()
    room_options = {"Усі приміщення": None}
    for r in rooms:
        room_options[r["name"]] = r["id"]

    c1, c2 = st.columns([1, 2])
    with c1:
        selected_room = st.selectbox("Приміщення", list(room_options.keys()))
    with c2:
        search_text = st.text_input("Пошук", placeholder="Назва матеріалу або примітка")

    rows = db.list_purchases(room_id=room_options[selected_room], query=search_text)

    total_spent = sum(r["total_cost"] for r in rows)
    avg_cost = total_spent / len(rows) if rows else 0.0

    m1, m2, m3 = st.columns(3)
    m1.metric("Усього витрачено", f"{total_spent:.2f} грн")
    m2.metric("Кількість позицій", len(rows))
    m3.metric("Середня покупка", f"{avg_cost:.2f} грн")

    st.subheader("Список закупівель")
    if rows:
        df = pd.DataFrame(
            [
                {
                    "Дата": r["purchase_date"],
                    "Матеріал": r["title"],
                    "Приміщення": r["room_name"],
                    "Кількість": f"{r['quantity']:g} {r['unit']}",
                    "Ціна, грн": r["unit_price"],
                    "Сума, грн": r["total_cost"],
                    "Примітка": r["note"],
                }
                for r in rows
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("За вказаними умовами записів не знайдено.")

    st.subheader("Бюджет по приміщеннях")
    summary = db.get_room_summary()
    if summary:
        sum_df = pd.DataFrame(
            [
                {
                    "Приміщення": s["room_name"],
                    "Бюджет, грн": s["budget"],
                    "Витрачено, грн": s["spent"],
                    "Залишок, грн": s["remaining"],
                }
                for s in summary
            ]
        )
        st.dataframe(sum_df, use_container_width=True, hide_index=True)

        chart_df = sum_df.set_index("Приміщення")[["Витрачено, грн", "Бюджет, грн"]]
        st.bar_chart(chart_df)

    all_rows = db.list_purchases()
    if all_rows:
        with st.expander("Редагувати або видалити запис"):
            labels = {
                f"#{r['id']} — {r['title']} ({r['room_name']}, {r['total_cost']:.0f} грн)": r
                for r in all_rows
            }
            chosen = st.selectbox("Оберіть запис", list(labels.keys()))
            rec = labels[chosen]
            room_names = [r["name"] for r in rooms]
            room_ids = {r["name"]: r["id"] for r in rooms}

            with st.form("edit_purchase_form"):
                e_title = st.text_input("Назва матеріалу", value=rec["title"])
                ec1, ec2, ec3 = st.columns(3)
                with ec1:
                    e_qty = st.number_input("Кількість", min_value=0.1, value=float(rec["quantity"]), step=1.0)
                with ec2:
                    u_idx = UNITS.index(rec["unit"]) if rec["unit"] in UNITS else 0
                    e_unit = st.selectbox("Одиниця", UNITS, index=u_idx)
                with ec3:
                    e_price = st.number_input("Ціна за од., грн", min_value=1.0, value=float(rec["unit_price"]), step=10.0)

                ec4, ec5 = st.columns(2)
                with ec4:
                    r_idx = room_names.index(rec["room_name"]) if rec["room_name"] in room_names else 0
                    e_room = st.selectbox("Приміщення", room_names, index=r_idx)
                with ec5:
                    e_date = st.date_input("Дата", value=date.fromisoformat(rec["purchase_date"]))
                e_note = st.text_input("Примітка", value=rec["note"] or "")

                b1, b2 = st.columns(2)
                save_btn = b1.form_submit_button("Зберегти зміни")
                del_btn = b2.form_submit_button("Видалити запис")

            if save_btn:
                try:
                    db.update_purchase(
                        rec["id"], e_title, room_ids[e_room], e_qty, e_unit, e_price, e_date, e_note
                    )
                    st.success("Запис оновлено.")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
            if del_btn:
                db.delete_purchase(rec["id"])
                st.warning("Запис видалено.")
                st.rerun()


def page_add():
    st.title("Додати запис")
    st.caption("Внесення нової закупівлі або додавання приміщення")

    rooms = db.list_rooms()
    room_map = {r["name"]: r["id"] for r in rooms}

    with st.form("add_purchase_form", clear_on_submit=False):
        title = st.text_input("Назва матеріалу або роботи", placeholder="наприклад, Ґрунтовка глибокого проникнення")
        c1, c2, c3 = st.columns(3)
        with c1:
            qty = st.number_input("Кількість", min_value=0.1, value=1.0, step=1.0)
        with c2:
            unit = st.selectbox("Одиниця виміру", UNITS)
        with c3:
            unit_price = st.number_input("Ціна за од., грн", min_value=1.0, value=250.0, step=10.0)

        c4, c5 = st.columns(2)
        with c4:
            room_name = st.selectbox("Приміщення", list(room_map.keys()))
        with c5:
            p_date = st.date_input("Дата покупки", value=date.today())

        note = st.text_input("Примітка", placeholder="Необов'язково")
        submitted = st.form_submit_button("Додати закупівлю")

    if submitted:
        try:
            db.add_purchase(title, room_map[room_name], qty, unit, unit_price, p_date, note)
            st.success(f"Додано запис «{title.strip()}» ({qty * unit_price:.2f} грн).")
        except ValueError as err:
            st.error(str(err))

    st.subheader("Додати приміщення")
    with st.form("add_room_form", clear_on_submit=True):
        rc1, rc2 = st.columns(2)
        with rc1:
            new_room = st.text_input("Назва приміщення", placeholder="наприклад, Балкон")
        with rc2:
            new_budget = st.number_input("Плановий бюджет, грн", min_value=500.0, value=8000.0, step=500.0)
        add_room_btn = st.form_submit_button("Зберегти приміщення")

    if add_room_btn:
        try:
            db.add_room(new_room, new_budget)
            st.success(f"Додано приміщення «{new_room.strip()}».")
        except ValueError as err:
            st.error(str(err))


def page_about():
    st.title("Про автора та проєкт")
    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("Інформація про автора")
        st.write("**Студент:** Максимець Максим")
        st.write("**Група:** П-31")
        st.write("**Навчальний заклад:** Гусятинський фаховий коледж ТНТУ імені Івана Пулюя")
        st.write("**Дисципліна:** Інформаційні технології")

        st.subheader("Про застосунок")
        st.write(
            "Вебзастосунок призначений для обліку матеріалів і витрат під час ремонту. "
            "Він дозволяє фіксувати закупівлі за приміщеннями, контролювати залишок бюджету, "
            "шукати потрібні позиції та редагувати записи."
        )
        st.write("Для зберігання даних використано дві пов’язані таблиці SQLite:")
        st.markdown("- `rooms` — приміщення та плановий бюджет ремонту;")
        st.markdown("- `purchases` — закупівлі матеріалів із зовнішнім ключем `room_id`.")
        st.info(
            "Дані зберігаються у локальній базі SQLite. У Streamlit Community Cloud після перезапуску "
            "контейнера демонстраційна база автоматично відновлюється зі скрипта ініціалізації."
        )
    with col2:
        if AUTHOR_IMG.exists():
            st.image(str(AUTHOR_IMG), caption="Максимець Максим", use_container_width=True)


with st.sidebar:
    nav = st.radio(
        "Навігація",
        ["Перегляд витрат", "Додати запис", "Про автора"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Максимець Максим · група П-31")

if nav == "Перегляд витрат":
    page_overview()
elif nav == "Додати запис":
    page_add()
else:
    page_about()
