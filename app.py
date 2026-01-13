import os
import sqlite3
import json
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "traders_mirror.db")


@st.cache_resource
def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_db()
    # Create table if not exists with relaxed NULL/defaults
    exists = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='entries'").fetchone()
    if not exists:
        conn.execute(
            """
            CREATE TABLE entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_type TEXT NOT NULL,
                action_today TEXT NOT NULL,
                rationale TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                actions_json TEXT,
                total_invest REAL,
                total_return REAL,
                pnl_amount REAL,
                pnl_ratio REAL,
                pnl REAL DEFAULT 0.0
            )
            """
        )
        conn.commit()
        return
    info = conn.execute("PRAGMA table_info(entries)").fetchall()
    cols = {row["name"]: row for row in info}
    # Auto-migrate if legacy NOT NULL or wrong default 'pnl' detected
    if ("pnl" not in cols) or (cols["pnl"]["notnull"] == 1) or (str(cols["pnl"]["dflt_value"]).strip() not in ("0.0", "0")):
        st.warning("检测到旧版表结构包含 NOT NULL 的 pnl 字段，已重建表结构以放宽约束。若需保留历史，请先备份 traders_mirror.db。")
        conn.execute("DROP TABLE entries")
        conn.execute(
            """
            CREATE TABLE entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_type TEXT NOT NULL,
                action_today TEXT NOT NULL,
                rationale TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                actions_json TEXT,
                total_invest REAL,
                total_return REAL,
                pnl_amount REAL,
                pnl_ratio REAL,
                pnl REAL DEFAULT 0.0
            )
            """
        )
        conn.commit()
        return
    # Progressive schema additions
    add_cols = []
    if "actions_json" not in cols:
        add_cols.append("ALTER TABLE entries ADD COLUMN actions_json TEXT")
    if "total_invest" not in cols:
        add_cols.append("ALTER TABLE entries ADD COLUMN total_invest REAL")
    if "total_return" not in cols:
        add_cols.append("ALTER TABLE entries ADD COLUMN total_return REAL")
    if "pnl_amount" not in cols:
        add_cols.append("ALTER TABLE entries ADD COLUMN pnl_amount REAL")
    if "pnl_ratio" not in cols:
        add_cols.append("ALTER TABLE entries ADD COLUMN pnl_ratio REAL")
    if "pnl" not in cols:
        add_cols.append("ALTER TABLE entries ADD COLUMN pnl REAL DEFAULT 0.0")
    for ddl in add_cols:
        conn.execute(ddl)
    conn.commit()

def delete_entry(entry_id):
    conn = get_db()
    conn.execute("DELETE FROM entries WHERE id=?", (entry_id,))
    conn.commit()


st.set_page_config(page_title="交易之镜", layout="centered")
init_db()
st.title("交易之镜")
st.caption("3句话复盘法：今天做了什么、结果如何、为什么这么做")

if "actions" not in st.session_state:
    st.session_state.actions = [{"type": "买入", "price": 0.0, "qty": 0.0}]
elif len(st.session_state.actions) == 0:
    st.session_state.actions = [{"type": "买入", "price": 0.0, "qty": 0.0}]

trade_type = st.selectbox("交易类型", ["中长线波段", "超短题材趋势"])
action_today = st.text_input("今日操作股票名称", placeholder="如：硅宝科技")

st.markdown("成交记录")

def parse_float(s):
    try:
        return float(str(s).strip())
    except Exception:
        return 0.0

rows = []
for i, a in enumerate(st.session_state.actions):
    c1, c2, c3, c4 = st.columns([1, 2, 2, 0.5], vertical_alignment="center")
    with c1:
        a_type = st.selectbox(
            "类型",
            ["买入", "卖出"],
            index=0 if a["type"] == "买入" else 1,
            key=f"type_{i}",
            label_visibility="collapsed",
        )
    with c2:
        price_default = "" if (a["price"] or 0) == 0 else str(a["price"])
        a_price_str = st.text_input(
            "成交价",
            value=price_default,
            key=f"price_{i}",
            placeholder="成交价",
            label_visibility="collapsed",
        )
    with c3:
        qty_default = "" if (a["qty"] or 0) == 0 else str(a["qty"])
        a_qty_str = st.text_input(
            "成交数量",
            value=qty_default,
            key=f"qty_{i}",
            placeholder="成交数量",
            label_visibility="collapsed",
        )
    with c4:
        del_row = st.button("🗑", key=f"del_{i}")
    rows.append({"type": a_type, "price": parse_float(a_price_str), "qty": parse_float(a_qty_str), "del": del_row})

keep = []
for i, r in enumerate(rows):
    if not r["del"]:
        keep.append({"type": r["type"], "price": r["price"], "qty": r["qty"]})
st.session_state.actions = keep

add_clicked = st.button("添加记录")
if add_clicked:
    st.session_state.actions.append({"type": "买入", "price": 0.0, "qty": 0.0})

filled = [a for a in st.session_state.actions if (a["price"] or 0) > 0 and (a["qty"] or 0) > 0]
total_invest = sum(a["price"] * a["qty"] for a in filled if a["type"] == "买入")
total_return = sum(a["price"] * a["qty"] for a in filled if a["type"] == "卖出")
has_buy = total_invest > 0
has_sell = total_return > 0
settled = has_buy and has_sell

if settled:
    pnl_amount = total_return - total_invest
    pnl_ratio = (pnl_amount / total_invest) if total_invest > 0 else 0.0
    st.markdown(f"预计盈亏金额：{'{:.2f}'.format(pnl_amount)}  ·  盈亏比例：{'{:.2%}'.format(pnl_ratio)}")
else:
    st.markdown("预计盈亏金额：待结算  ·  盈亏比例：--")

rationale = st.text_area("买卖理由", height=160, placeholder="当时为什么买/卖？")
submitted = st.button("记录复盘")

if submitted:
    ok = trade_type and action_today and rationale
    if ok:
        actions_json = json.dumps(st.session_state.actions, ensure_ascii=False)
        filled = [a for a in st.session_state.actions if (a["price"] or 0) > 0 and (a["qty"] or 0) > 0]
        total_invest = sum(a["price"] * a["qty"] for a in filled if a["type"] == "买入")
        total_return = sum(a["price"] * a["qty"] for a in filled if a["type"] == "卖出")
        has_buy = total_invest > 0
        has_sell = total_return > 0
        pnl_amount = (total_return - total_invest) if (has_buy and has_sell) else None
        pnl_ratio = ((pnl_amount / total_invest) if (pnl_amount is not None and total_invest > 0) else None)
        conn = get_db()
        conn.execute(
            """
            INSERT INTO entries (trade_type, action_today, rationale, actions_json, total_invest, total_return, pnl_amount, pnl_ratio)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trade_type,
                action_today,
                rationale,
                actions_json,
                total_invest if has_buy else None,
                total_return if has_sell else None,
                pnl_amount,
                pnl_ratio,
            ),
        )
        conn.commit()
        st.success("已记录复盘")
        st.session_state.actions = []
        st.rerun()
    else:
        st.warning("请完整填写基本信息")

st.subheader("历史流")
conn = get_db()
cur = conn.execute(
    "SELECT id, trade_type, action_today, rationale, actions_json, total_invest, total_return, pnl_amount, pnl_ratio, created_at FROM entries ORDER BY created_at DESC"
)
entries = cur.fetchall()

if entries:
    for e in entries:
        with st.container():
            hl, hr = st.columns([8, 1])
            with hl:
                st.write(f'{e["created_at"][:10]}  ·  {e["trade_type"]}')
            with hr:
                if st.button("🗑", key=f"del_entry_{e['id']}"):
                    st.session_state["confirm_delete_id"] = e["id"]
            st.write(f'今日操作：{e["action_today"]}')
            st.write(f'买卖理由：{e["rationale"]}')
            acts = []
            try:
                acts = json.loads(e["actions_json"]) if e["actions_json"] else []
            except Exception:
                acts = []
            if acts:
                for a in acts:
                    color = "#fee2e2" if a.get("type") == "买入" else "#d1fae5"
                    st.markdown(
                        f'<div style="background:{color};padding:4px 6px;border-radius:8px;display:inline-block;margin-right:6px;margin-bottom:6px;font-size:12px;">{a.get("type")} · {a.get("price")} · {a.get("qty")}</div>',
                        unsafe_allow_html=True,
                    )
            if e["pnl_amount"] is None:
                st.markdown("预计盈亏金额：待结算  ·  盈亏比例：--")
            else:
                st.markdown(
                    f'预计盈亏金额：{"{:.2f}".format(e["pnl_amount"])}  ·  盈亏比例：{"{:.2%}".format(e["pnl_ratio"] or 0)}'
                )
            pending = st.session_state.get("confirm_delete_id")
            if pending == e["id"]:
                st.warning("确认删除该记录？")
                c1, c2 = st.columns([1, 1])
                with c1:
                    if st.button("确认删除", key=f"confirm_delete_{e['id']}"):
                        delete_entry(e["id"])
                        st.session_state["confirm_delete_id"] = None
                        st.rerun()
                with c2:
                    if st.button("取消", key=f"cancel_delete_{e['id']}"):
                        st.session_state["confirm_delete_id"] = None
                        st.rerun()
else:
    st.caption("暂无记录")
