"""Assemble the self-contained game with the receiver's air and valve properties."""

import base64
import json
from pathlib import Path

from gas_properties import get_gas_properties
from rig_physics import BORE_M, DISCHARGE_COEFFICIENT


def parameters():
    r, cp, cv = get_gas_properties("Air")
    return dict(R=r, cp=cp, cv=cv, bore=BORE_M, cd=DISCHARGE_COEFFICIENT)


def game_html():
    # Keep the controls and fixed time steps in the iframe for instant feedback.
    base = Path(__file__).parent
    page = (base / "orbit.html").read_text(encoding="utf-8")
    for part in ("astronaut.svg", "orbit_title.html", "orbit_scene.svg", "orbit_success.html",
                 "orbit_model.js", "orbit_ui.js", "orbit_launch.js"):
        page = page.replace("<!-- " + part + " -->", (base / part).read_text(encoding="utf-8"))
    page = page.replace("<!-- station artwork -->", (base / "station.svg").read_text(encoding="utf-8"))
    clip = base64.b64encode((base / "excellent.wav").read_bytes()).decode("ascii")
    page = page.replace("__PRAISE_WAV__", clip)
    return page.replace("__AIR__", json.dumps(parameters()))


def show_game(open_practice):
    """Only leaving the game needs a round trip to Python."""
    import streamlit as st

    st.html("""<style>
      [data-testid="stMain"] .block-container {max-width:1500px;padding:3.8rem 1rem .5rem}
      [data-testid="stAppViewContainer"],[data-testid="stApp"],[data-testid="stHeader"] {background:#070e22}
      @media(max-width:640px){[data-testid="stMain"] .block-container{padding-inline:.3rem}}
    </style>""")
    game = st.components.v2.component(
        "orbit_rescue",
        html='<iframe title="Orbit Rescue" style="width:100%;display:block;border:0" scrolling="no"></iframe>',
        js="""
        export default function({parentElement, data, setTriggerValue}) {
            const frame = parentElement.querySelector("iframe");
            let observer, doc;
            const practice = () => setTriggerValue("practice", true);
            function connect() {
                doc = frame.contentDocument;
                const game = doc.getElementById("game");
                if (!game) return;
                observer = new ResizeObserver(() => {
                    const height = Math.ceil(game.getBoundingClientRect().height);
                    if (height && frame.height !== String(height)) frame.height = height;
                });
                observer.observe(game);
                doc.addEventListener("practice", practice);
            }
            frame.onload = connect;
            if (frame.srcdoc !== data) frame.srcdoc = data;
            else connect();
            return () => {
                observer?.disconnect();
                doc?.removeEventListener("practice", practice);
                frame.onload = null;
            };
        }
        """,
    )
    game(data=game_html(), key="orbit_game", on_practice_change=open_practice)
