"""The list in "What's linked to it": one row per factor or next-day thing, and a click
opens that row in box 3.

A small Streamlit component: Python hands it the rows and the row to highlight, and it
remembers the row clicked last. Every click, even on the row already open, also fires a
one-off "click" that Python can act on (the Advanced window opens on it). Upstream rows
draw a bar for their size; Downstream rows say it in words, with how sure in a column
of its own.
"""

import streamlit as st

CSS = """
.list { font-family: Inter, sans-serif; color: #161B26; }
.heads, .row { display: flex; align-items: center; gap: 10px; padding: 0 8px; }
.heads { font-size: 11.5px; font-weight: 600; color: #545C6B; height: 18px; }
.heads .track { display: flex; justify-content: space-between; }
.row {
  width: 100%; height: 21px; border: 0; border-radius: 7px; background: transparent;
  font: inherit; color: inherit; text-align: left; cursor: pointer;
}
.words .row { height: 30px; }
.row:hover { background: #F4F5F7; }
.row.on { background: #ECEEFB; box-shadow: inset 3px 0 0 #3442B0; }
.row:focus-visible { outline: 2px solid #3442B0; outline-offset: -2px; }
.name {
  flex: 0 0 256px; min-width: 0; overflow: hidden; white-space: nowrap;
  text-overflow: ellipsis; font-size: 13px; font-weight: 600;
}
.words .name { flex-basis: 190px; }
.per { font-size: 11.5px; font-weight: 400; color: #545C6B; }
.pair { color: #3442B0; font-weight: 700; }
.track { flex: 1 1 auto; position: relative; height: 14px; }
.row .track::before {
  content: ""; position: absolute; top: -5px; bottom: -5px; left: 50%;
  width: 1px; background: #AEB4BF;
}
.bar { position: absolute; top: 0; bottom: 0; }
.bar.minus { right: 50%; border-radius: 4px 0 0 4px; }
.bar.plus { left: 50%; border-radius: 0 4px 4px 0; }
.value {
  flex: 0 0 74px; text-align: right; white-space: nowrap; font-size: 13px;
  font-weight: 600; font-variant-numeric: tabular-nums;
}
.said {
  flex: 1 1 auto; min-width: 0; overflow: hidden; white-space: nowrap;
  text-overflow: ellipsis; font-size: 13px;
}
.row .said.missing { color: #545C6B; }
.sure {
  flex: 0 0 146px; display: flex; align-items: center; gap: 7px; font-size: 13px;
}
.dot { flex: none; width: 8px; height: 8px; border-radius: 50%; }
.dot.empty { box-sizing: border-box; border: 1px solid #AEB4BF; }
"""

JS = """
function span(className, text) {
  const element = document.createElement("span");
  element.className = className;
  element.textContent = text;
  return element;
}

function barCells(row) {
  const name = span("name", row.name + " ");
  name.append(span("per", row.per));
  if (row.pair) name.append(span("pair", " " + row.pair));
  const bar = span(row.effect < 0 ? "bar minus" : "bar plus", "");
  bar.style.width = row.width + "%";
  bar.style.background = row.color;
  const track = span("track", "");
  track.append(bar);
  return [name, track, span("value", row.value)];
}

function wordCells(row) {
  const dot = span(row.color ? "dot" : "dot empty", "");
  if (row.color) dot.style.background = row.color;
  const sure = span("sure", "");
  sure.append(dot, span("", row.label));
  const said = span(row.color ? "said" : "said missing", row.value);
  return [span("name", row.name), said, sure];
}

export default function (component) {
  const { data, parentElement, setStateValue, setTriggerValue } = component;
  let list = parentElement.querySelector(".list");
  if (!list) {
    list = document.createElement("div");
    parentElement.appendChild(list);
  }
  const words = Boolean(data.heads);
  list.className = words ? "list words" : "list";
  const heads = span("heads", "");
  if (words) {
    const [name, said, sure] = data.heads;
    heads.append(span("name", name), span("said", said), span("sure", sure));
  } else {
    const ends = span("track", "");
    ends.append(span("", data.less), span("", data.more));
    heads.append(span("name", ""), ends, span("value", ""));
  }
  const rows = data.rows.map((row) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = row.id === data.selected ? "row on" : "row";
    button.setAttribute("aria-pressed", row.id === data.selected);
    button.append(...(words ? wordCells(row) : barCells(row)));
    button.addEventListener("click", () => {
      list.querySelectorAll(".row.on").forEach((other) => {
        other.classList.remove("on");
        other.setAttribute("aria-pressed", false);
      });
      button.classList.add("on");
      button.setAttribute("aria-pressed", true);
      setStateValue("row", row.id);
      setTriggerValue("click", row.id);
    });
    return button;
  });
  list.replaceChildren(heads, ...rows);
}
"""

_list = st.components.v2.component("oura_explorer.linked_list", css=CSS, js=JS)


def _picked(data, key, on_click):
    """Draw the list with the picked row highlighted, and return that row's id: the row
    clicked last if it's still in the list, else the first row. on_click is called on
    every click, before the page redraws.

    The pick is worked out before the list is drawn, so the highlight and box 3 always
    show the same row, even when a new date range or Hide weak links changes the rows.
    """
    shown = [row["id"] for row in data["rows"]]
    clicked = (st.session_state.get(key) or {}).get("row")
    picked = clicked if clicked in shown else shown[0]
    _list(
        data=data | {"selected": picked},
        key=key,
        on_row_change=lambda: None,
        on_click_change=on_click,
    )
    return picked


def bar_list(rows, less, more, key, on_click=lambda: None):
    """The Upstream list: each factor's size as a bar.

    rows: dicts with the row's id, name, per (its unit), value (the size as text),
    effect, width (the bar's share of half the track, in %), color and pair (a mark
    after a row that overlaps another, or empty). less and more label the two ends
    of the bar track. Returns the row picked (see _picked).
    """
    return _picked({"rows": rows, "less": less, "more": more}, key, on_click)


def word_list(rows, heads, key, on_click=lambda: None):
    """The Downstream list: each next-day thing's size in words, and how sure.

    rows: dicts with the row's id, name, value (the size in words), label and color (the
    label's dot; None for a row without enough data, which gets an empty dot and a
    grey value). heads are the three column titles. Returns the row picked (see
    _picked).
    """
    return _picked({"rows": rows, "heads": heads}, key, on_click)
