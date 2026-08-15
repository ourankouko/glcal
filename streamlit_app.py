"""
Grand Live song calculator — Streamlit.
 
Track which songs you've BOUGHT, which you WANT, and how much more PP you
still need to save per stat.
 
Run with:  streamlit run app.py
"""
 
import pandas as pd
import streamlit as st
 
# ---------------------------------------------------------------------------
# DATA  —  edit these numbers freely; nothing else depends on them.
# Costs are (Dance, Passion, Vocal, Visual, Composure).
# ---------------------------------------------------------------------------
 
STATS = ["DA", "PA", "VO", "VI", "CO"]
STAT_NAMES = {
    "DA": "Dance",
    "PA": "Passion",
    "VO": "Vocal",
    "VI": "Visual",
    "CO": "Composure",
}
 
PHASES = [
    {
        "name": "① Junior",
        "cap": 200,
        "songs": [
            # (song name, DA, PA, VO, VI, CO)
            ("Here Comes Our Time",              0,  0, 32,  0, 12),
            ("Full Speed Ahead! Umadol Power☆", 32,  0,  0, 12,  0),
            ("Run n' Run!",                     14,  0,  0, 16, 14),
            ("Believe in Miracles!",              0, 21,  0,  0, 21),
            ("Zero Is Where the Center Stands!", 21,  0,  0, 21,  0),
            ("Go This Way",                       0,  0, 21,  0, 21),
            ("Getaway! Fallin' Love",            21,  0,  0, 21,  0),
            ("Ring Ring Diary",                   0, 21,  0, 21,  0),
        ],
    },
    {
        "name": "② Classic · 1st Half",
        "cap": 250,
        "songs": [
            ("Run for Our Dream!",   0, 21, 0, 21, 0),
            ("Our Blue Bird Days",  21,  0, 0, 42, 0),
            ("Hey, Guess What!",    42,  0, 0, 21, 0),
        ],
    },
    {
        "name": "③ Classic · 2nd Half",
        "cap": 300,
        "songs": [
            ("Grow Up and Shine!",   21,  0, 21, 0, 21),
            ("Seven Colors Scenery",  0,  0, 21, 0, 42),
            ("Sunbeam Cheer",         0, 42,  0, 0, 21),
            ("Hoppity Sunny Days♪",   0, 42, 21, 0,  0),
        ],
    },
    {
        "name": "④ Senior · 1st Half",
        "cap": 350,
        "songs": [
            ("Precious Treasure Box",   42,  0,  0, 26,  0),
            ("Fanfare for the Future!", 26,  0,  0, 42,  0),
            ("Dream Sky",                0, 22,  0,  0, 22),
            ("Present March♪",           0,  0, 22,  0, 22),
            ("The World's at Our Whim",  0, 32, 12,  0,  0),
            ("Sky-Blue Spring",         12,  0,  0, 32,  0),
        ],
    },
]
 
COLUMNS = ["Bought", "Want", "Song"] + STATS
 
 
# ---------------------------------------------------------------------------
# MATH  (pure functions, so they can be unit-tested without Streamlit)
# ---------------------------------------------------------------------------
 
def outstanding(rows):
    """Rows you still have to pay for: wanted, and not already bought."""
    return rows[rows["Want"] & ~rows["Bought"]]
 
 
def cost_of(rows):
    """Per-stat PP cost of a set of rows."""
    return {s: int(rows[s].sum()) for s in STATS}
 
 
def shortfall(need, have):
    """How much more you need to save, per stat. Never negative."""
    return {s: max(0, need[s] - have.get(s, 0)) for s in STATS}
 
 
# ---------------------------------------------------------------------------
# STATE
# ---------------------------------------------------------------------------
 
def blank_frame(phase):
    """A fresh, nothing-selected DataFrame for one phase."""
    return pd.DataFrame(
        [
            {"Bought": False, "Want": False, "Song": name,
             "DA": da, "PA": pa, "VO": vo, "VI": vi, "CO": co}
            for name, da, pa, vo, vi, co in phase["songs"]
        ],
        columns=COLUMNS,
    )
 
 
st.set_page_config(page_title="Grand Live Calculator", page_icon="🎤",
                   layout="wide")
 
# `nonce` is the reset mechanism. Streamlit forbids writing to a widget's
# session_state key after that widget has rendered, so instead of mutating the
# editors we change their keys — which remounts them with fresh defaults.
if "nonce" not in st.session_state:
    st.session_state.nonce = 0
 
 
def reset_all():
    st.session_state.nonce += 1
 
 
# ---------------------------------------------------------------------------
# SIDEBAR — what you currently have banked
# ---------------------------------------------------------------------------
 
n = st.session_state.nonce
 
with st.sidebar:
    st.header("Points you have")
    st.caption("Your current PP balance in each stat.")
    have = {}
    for s in STATS:
        have[s] = st.number_input(
            f"{STAT_NAMES[s]} ({s})",
            min_value=0, max_value=9999, value=0, step=1,
            key=f"have_{s}_{n}",
        )
 
    st.divider()
    st.button("↺ Reset everything", on_click=reset_all,
              width="stretch", type="primary",
              help="Clears every checkbox and zeroes your points.")
 
 
# ---------------------------------------------------------------------------
# MAIN — one editable table per phase
# ---------------------------------------------------------------------------
 
st.title("🎤 Grand Live song calculator")
st.caption(
    "Tick **Bought** for songs you already own and **Want** for what you're "
    "planning. The sidebar totals show how much more you need to save."
)
 
col_cfg = {
    "Bought": st.column_config.CheckboxColumn("Bought", width="small"),
    "Want": st.column_config.CheckboxColumn("Want", width="small"),
    "Song": st.column_config.TextColumn("Song", disabled=True, width="large"),
    **{
        s: st.column_config.NumberColumn(STAT_NAMES[s], disabled=True,
                                         width="small", format="%d")
        for s in STATS
    },
}
 
edited_frames = []
 
for i, phase in enumerate(PHASES):
    st.subheader(phase["name"])
 
    edited = st.data_editor(
        blank_frame(phase),
        column_config=col_cfg,
        hide_index=True,
        width="stretch",
        key=f"phase_{i}_{n}",
    )
    edited_frames.append(edited)
 
    # A song marked Bought is already paid for, so it never counts as "still
    # to buy" even if Want is also ticked.
    spend = cost_of(outstanding(edited))
    phase_total = sum(spend.values())
 
    over = phase_total > phase["cap"]
    cells = st.columns(6)
    for cell, s in zip(cells, STATS):
        cell.metric(s, spend[s])
    cells[5].metric(
        "Phase total",
        f"{phase_total} / {phase['cap']}",
        delta=f"{phase_total - phase['cap']:+d} over cap" if over else None,
        delta_color="inverse",
    )
    if over:
        st.warning(
            f"Selection costs {phase_total - phase['cap']} PP more than the "
            f"{phase['cap']} PP cap for this phase."
        )
    st.divider()
 
 
# ---------------------------------------------------------------------------
# GRAND TOTAL — the "how much more do I need" answer
# ---------------------------------------------------------------------------
 
all_rows = pd.concat(edited_frames, ignore_index=True)
wanted = outstanding(all_rows)
owned = all_rows[all_rows["Bought"]]
 
need = cost_of(wanted)
short = shortfall(need, have)
 
st.header("Still to save")
 
if wanted.empty:
    st.info("Tick some **Want** boxes above and your shortfall shows up here.")
else:
    cols = st.columns(5)
    for cell, s in zip(cols, STATS):
        cell.metric(
            STAT_NAMES[s],
            short[s],
            delta=f"have {have[s]} of {need[s]}",
            delta_color="off",
        )
 
    st.progress(
        0.0 if sum(need.values()) == 0
        else min(1.0, sum(have.values()) / sum(need.values())),
        text=(
            f"{sum(have.values())} / {sum(need.values())} PP banked — "
            f"{sum(short.values())} still to go"
        ),
    )
 
    summary = pd.DataFrame(
        {
            "Stat": [STAT_NAMES[s] for s in STATS],
            "Cost of wanted songs": [need[s] for s in STATS],
            "You have": [have[s] for s in STATS],
            "Still need": [short[s] for s in STATS],
        }
    )
    st.dataframe(summary, hide_index=True, width="stretch")
 
with st.sidebar:
    st.divider()
    st.metric("Songs bought", len(owned))
    st.metric("Songs wanted", len(wanted))
    st.metric("Total PP still needed", sum(short.values()))
