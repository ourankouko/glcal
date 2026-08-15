"""
Grand Live song calculator — Streamlit.

Track which songs you've BOUGHT, which you WANT, how much more PP you still
need to save per stat, and what effects those songs give you.

Run with:  streamlit run streamlit_app.py
"""

import re

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# DATA  —  edit these freely; nothing else is hardcoded to them.
# Each song is: (name, DA, PA, VO, VI, CO, mastery effect, concert effect)
# Costs are Dance, Passion, Vocal, Visual, Composure.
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
            ("Here Comes Our Time",              0,  0, 32,  0, 12, "Pow +22",        "FB +5%"),
            ("Full Speed Ahead! Umadol Power☆", 32,  0,  0, 12,  0, "Spd +22",        "FB +5%"),
            ("Run n' Run!",                     14,  0,  0, 16, 14, "SP +22",         "FB +5%"),
            ("Believe in Miracles!",             0, 21,  0,  0, 21, "Wit bonus +1",   "Spec Prio +5"),
            ("Zero Is Where the Center Stands!", 21,  0,  0, 21,  0, "Spd bonus +1",   "Event Chain +1"),
            ("Go This Way",                      0,  0, 21,  0, 21, "Pow bonus +1",   "Event Chain +1"),
            ("Getaway! Fallin' Love",           21,  0,  0, 21,  0, "Guts bonus +1",  "Event Chain +1"),
            ("Ring Ring Diary",                  0, 21,  0, 21,  0, "Stam bonus +1",  "Event Chain +1"),
        ],
    },
    {
        "name": "② Classic · 1st Half",
        "cap": 250,
        "songs": [
            ("Run for Our Dream!",  0, 21, 0, 21, 0, "SP bonus +2",   "Spec Prio +5"),
            ("Our Blue Bird Days", 21,  0, 0, 42, 0, "Spd bonus +2",  "Spec Prio +5"),
            ("Hey, Guess What!",   42,  0, 0, 21, 0, "Guts bonus +2", "Spec Prio +5"),
        ],
    },
    {
        "name": "③ Classic · 2nd Half",
        "cap": 300,
        "songs": [
            ("Grow Up and Shine!",   21,  0, 21, 0, 21, "SP bonus +3",   "Event Chain +1"),
            ("Seven Colors Scenery",  0,  0, 21, 0, 42, "Pow bonus +2",  "Spec Prio +5"),
            ("Sunbeam Cheer",         0, 42,  0, 0, 21, "Wit bonus +2",  "Event Chain +1"),
            ("Hoppity Sunny Days♪",   0, 42, 21, 0,  0, "Stam bonus +2", "Spec Prio +5"),
        ],
    },
    {
        "name": "④ Senior · 1st Half",
        "cap": 350,
        "songs": [
            ("Precious Treasure Box",   42,  0,  0, 26,  0, "Spd +26",  "FB +10%"),
            ("Fanfare for the Future!", 26,  0,  0, 42,  0, "Guts +26", "FB +10%"),
            ("Dream Sky",                0, 22,  0,  0, 22, "Wit +22",  "FB +5%"),
            ("Present March♪",           0,  0, 22,  0, 22, "Pow +22",  "FB +5%"),
            ("The World's at Our Whim",  0, 32, 12,  0,  0, "Stam +22", "FB +5%"),
            ("Sky-Blue Spring",         12,  0,  0, 32,  0, "Guts +22", "FB +5%"),
        ],
    },
]

COLUMNS = ["Bought", "Want", "Song"] + STATS + ["Mastery", "Concert"]

# Songs pre-ticked as "Want" on load, and restored by the Reset button.
# Add or remove names here; a typo will be caught by test_math.py.
DEFAULT_WANT = {
    "Here Comes Our Time",
    "Full Speed Ahead! Umadol Power☆",
    "Run n' Run!",
    "Believe in Miracles!",
    "Zero Is Where the Center Stands!",
    "Run for Our Dream!",
    "Our Blue Bird Days",
    "Grow Up and Shine!",
    "Seven Colors Scenery",
    "Precious Treasure Box",
    "Fanfare for the Future!",
    "Dream Sky",
    "Present March♪",
    "The World's at Our Whim",
    "Sky-Blue Spring",
}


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


def parse_concert(text):
    """'FB +5%' -> {'fb': 5, 'prio': 0, 'chain': 0}. Unknown text -> all zero."""
    out = {"fb": 0, "prio": 0, "chain": 0}
    m = re.match(r"FB \+(\d+)%", text)
    if m:
        out["fb"] = int(m.group(1))
    m = re.match(r"Spec Prio \+(\d+)", text)
    if m:
        out["prio"] = int(m.group(1))
    m = re.match(r"Event Chain \+(\d+)", text)
    if m:
        out["chain"] = int(m.group(1))
    return out


def concert_totals(rows):
    """Summed concert effects for a set of rows."""
    total = {"fb": 0, "prio": 0, "chain": 0}
    for text in rows["Concert"]:
        for k, v in parse_concert(text).items():
            total[k] += v
    return total


# ---------------------------------------------------------------------------
# STATE
# ---------------------------------------------------------------------------

def blank_frame(phase):
    """A fresh DataFrame for one phase, with DEFAULT_WANT songs pre-ticked."""
    return pd.DataFrame(
        [
            {"Bought": False, "Want": name in DEFAULT_WANT, "Song": name,
             "DA": da, "PA": pa, "VO": vo, "VI": vi, "CO": co,
             "Mastery": mastery, "Concert": concert}
            for name, da, pa, vo, vi, co, mastery, concert in phase["songs"]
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
    st.button("↺ Reset to defaults", on_click=reset_all,
              width="stretch", type="primary",
              help="Zeroes your points and restores the default Want "
                   "selection (your priority songs).")


# ---------------------------------------------------------------------------
# MAIN — one editable table per phase
# ---------------------------------------------------------------------------

st.title("🎤 Grand Live song calculator")
st.caption(
    "Your priority songs are pre-ticked under **Want**. Tick **Bought** as you "
    "buy them — the sidebar shows how much more you still need to save."
)

col_cfg = {
    "Bought": st.column_config.CheckboxColumn("Bought", width="small"),
    "Want": st.column_config.CheckboxColumn("Want", width="small"),
    "Song": st.column_config.TextColumn("Song", disabled=True, width="medium"),
    "Mastery": st.column_config.TextColumn(
        "Mastery", disabled=True, width="small",
        help="Stat bonus applied when you master the song."),
    "Concert": st.column_config.TextColumn(
        "Concert", disabled=True, width="small",
        help="FB = friendship bonus · Spec Prio = specialty priority · "
             "Event Chain = extra event links."),
    **{
        s: st.column_config.NumberColumn(STAT_NAMES[s], disabled=True,
                                         width="small", format="%d")
        for s in STATS
    },
}

edited_frames = []
running_spend = 0
running_cap = 0
rollover_rows = []

for i, phase in enumerate(PHASES):
    st.subheader(phase["name"])

    edited = st.data_editor(
        blank_frame(phase),
        column_config=col_cfg,
        column_order=COLUMNS,
        hide_index=True,
        width="stretch",
        key=f"phase_{i}_{n}",
    )
    edited_frames.append(edited)

    # A song marked Bought is already paid for, so it never counts as "still
    # to buy" even if Want is also ticked.
    spend = cost_of(outstanding(edited))
    phase_total = sum(spend.values())

    running_spend += phase_total
    running_cap += phase["cap"]
    deferred = phase_total - phase["cap"]

    rollover_rows.append({
        "Phase": phase["name"],
        "Window cost": phase_total,
        "Window cap": phase["cap"],
        "Cumulative cost": running_spend,
        "Cumulative cap": running_cap,
        "Headroom": running_cap - running_spend,
    })

    cells = st.columns(6)
    for cell, s in zip(cells, STATS):
        cell.metric(s, spend[s])
    cells[5].metric(
        "Window / cumulative",
        f"{phase_total} / {phase['cap']}",
        delta=f"{running_spend} of {running_cap} so far",
        delta_color="off",
    )

    # Songs left unbought stay on the shelf, so exceeding a single window's cap
    # only means part of the selection slides into a later one.
    if deferred > 0:
        st.info(
            f"{deferred} PP over this window's {phase['cap']} PP cap — those "
            "songs roll over and can be bought in a later window."
        )
    st.divider()


# ---------------------------------------------------------------------------
# TOTALS
# ---------------------------------------------------------------------------

all_rows = pd.concat(edited_frames, ignore_index=True)
wanted = outstanding(all_rows)
owned = all_rows[all_rows["Bought"]]
planned = all_rows[all_rows["Bought"] | all_rows["Want"]]

need = cost_of(wanted)
short = shortfall(need, have)

left, right = st.columns(2)

with left:
    st.header("Still to save")
    if wanted.empty:
        st.info("Tick some **Want** boxes above and your shortfall shows up here.")
    else:
        cols = st.columns(5)
        for cell, s in zip(cols, STATS):
            cell.metric(
                STAT_NAMES[s], short[s],
                delta=f"have {have[s]} of {need[s]}", delta_color="off",
            )
        st.progress(
            0.0 if sum(need.values()) == 0
            else min(1.0, sum(have.values()) / sum(need.values())),
            text=(f"{sum(have.values())} / {sum(need.values())} PP banked — "
                  f"{sum(short.values())} still to go"),
        )
        st.dataframe(
            pd.DataFrame({
                "Stat": [STAT_NAMES[s] for s in STATS],
                "Cost of wanted songs": [need[s] for s in STATS],
                "You have": [have[s] for s in STATS],
                "Still need": [short[s] for s in STATS],
            }),
            hide_index=True, width="stretch",
        )

with left:
    st.subheader("Rollover")
    st.caption(
        "Unbought songs stay available in later windows, so a window going "
        "over its cap just defers part of the plan. Only the **cumulative** "
        "line is a hard limit."
    )
    st.dataframe(pd.DataFrame(rollover_rows), hide_index=True, width="stretch")

    # Deferring is only a problem if the whole plan outgrows the whole budget.
    if running_spend > running_cap:
        st.error(
            f"The full plan costs {running_spend} PP but only {running_cap} PP "
            f"is available across every window — {running_spend - running_cap} "
            "PP too much. Rollover can't absorb this; drop a song."
        )
    else:
        st.success(
            f"Whole plan fits: {running_spend} of {running_cap} PP across all "
            f"windows, {running_cap - running_spend} PP spare."
        )

with right:
    st.header("Effects")
    now = concert_totals(owned)
    proj = concert_totals(planned)

    c1, c2, c3 = st.columns(3)
    c1.metric("Friendship bonus", f"{now['fb']}%",
              delta=f"+{proj['fb'] - now['fb']}% if bought"
              if proj["fb"] > now["fb"] else None)
    c2.metric("Specialty priority", now["prio"],
              delta=f"+{proj['prio'] - now['prio']} if bought"
              if proj["prio"] > now["prio"] else None)
    c3.metric("Event chain", now["chain"],
              delta=f"+{proj['chain'] - now['chain']} if bought"
              if proj["chain"] > now["chain"] else None)
    st.caption("Bold figures are from songs you've **bought**. "
               "The green delta is what you'd add by buying everything wanted.")

    if planned.empty:
        st.info("Mastery bonuses from your selected songs will be listed here.")
    else:
        st.markdown("**Mastery bonuses**")
        st.dataframe(
            planned.assign(
                Status=lambda d: d["Bought"].map({True: "Bought", False: "Want"})
            )[["Song", "Mastery", "Concert", "Status"]],
            hide_index=True, width="stretch",
        )

with st.sidebar:
    st.divider()
    st.metric("Songs bought", len(owned))
    st.metric("Songs wanted", len(wanted))
    st.metric("Total PP still needed", sum(short.values()))