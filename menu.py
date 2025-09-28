# menu.py
from ursina import *
import subprocess
import sys
import os
import random

# ---------------- Ursina Setup ----------------
app = Ursina()
window.title = "AirVoid - Menu"
window.color = color.rgb(20, 20, 30)
window.borderless = False
window.fps_counter.enabled = False
window.exit_button.visible = False

# ---------------- Quotes ----------------
airvoid_quotes = [
    "AirVoid: Conquer the skies, defy the limits.",
    "Every flight is a story in AirVoid.",
    "Precision, speed, thrill — welcome to AirVoid.",
    "Fly high, shoot fast, survive longer.",
    "AirVoid: The sky is just the beginning."
]

# ---------------- Loading Screen ----------------
loading_time = 6.0
loading_counter = 0.0
menu_shown = False
last_quote_time = 0.0
quote_interval = 1.0

# White loading bar (background)
# loading_bar_white = Entity(
#     model='quad',
#     scale=(0.9, 0.07),  # bigger bar
#     color=color.white,
#     y=-0.2,
#     radius=0.03  # rounded corners
# )

# Green filling bar (foreground)
loading_bar_green = Entity(
    model='quad',
    scale=(0, 0.07),  # starts empty
    color=color.lime,
    y=-0.2,
    origin=(-0.5,0),  # grow from left
    radius=0.03
)

# Loading texts
loading_text = Text("Loading AirVoid...", origin=(0,0), scale=2, color=color.white, y=-0.35)
quote_text = Text("", origin=(0,0), scale=1.3, color=color.white, y=-0.45)

# ---------------- Logos ----------------
loading_logo = Sprite('./assets/logo_1.png', scale=3, visible=True, y=0.3)
menu_logo = Sprite('./assets/logo.png', scale=3, visible=False, y=0.4)

# ---------------- Main Menu Buttons ----------------
def create_button(text, y, color_main, color_hover):
    b = Button(text=text, scale=(0.35,0.1), y=y, visible=False, color=color_main)
    b.highlight_color = color_hover
    b.on_mouse_enter = Func(b.animate_scale, b.scale*1.05, duration=0.1, curve=curve.out_quad)
    b.on_mouse_exit = Func(b.animate_scale, b.scale/1.05, duration=0.1, curve=curve.out_quad)
    return b

single_button = create_button("Single Player", 0.1, color.azure, color.white)
multi_button = create_button("Multiplayer", -0.1, color.orange, color.white)
exit_button = create_button("Exit", -0.3, color.red, color.white)

# ---------------- Functions to Launch Games ----------------
def start_single():
    subprocess.Popen(
        [sys.executable, os.path.join(os.getcwd(), 'single_player.py')],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    destroy_menu()

def start_multi():
    subprocess.Popen(
        [sys.executable, os.path.join(os.getcwd(), 'multiplayer.py')],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    destroy_menu()

def exit_game():
    app.userExit()

# ---------------- Attach Button Actions ----------------
single_button.on_click = start_single
multi_button.on_click = start_multi
exit_button.on_click = exit_game

# ---------------- Destroy Menu ----------------
def destroy_menu():
    loading_text.visible = False
    quote_text.visible = False
    loading_logo.visible = False
    menu_logo.visible = False
    single_button.visible = False
    multi_button.visible = False
    exit_button.visible = False
    # loading_bar_white.visible = False
    loading_bar_green.visible = False

# ---------------- Update Function ----------------
def update():
    global loading_counter, menu_shown, last_quote_time
    if not menu_shown:
        loading_counter += time.dt

        # Green bar fills from left edge inside white bar
        progress = min(loading_counter/loading_time, 1.0)
        loading_bar_green.scale_x = 0.9 * progress  # match white bar width

        # Update quotes every 1 second
        if loading_counter - last_quote_time >= quote_interval:
            quote_text.text = random.choice(airvoid_quotes)
            last_quote_time = loading_counter

        # When loading completes, show menu
        if loading_counter >= loading_time:
            loading_logo.visible = False
            # loading_bar_white.visible = False
            loading_bar_green.visible = False
            loading_text.visible = False
            quote_text.visible = False

            # Show main menu
            menu_logo.visible = True
            single_button.visible = True
            multi_button.visible = True
            exit_button.visible = True
            menu_logo.animate_y(0.45, duration=0.5, curve=curve.out_elastic)
            menu_shown = True

# ---------------- Run App ----------------
app.run()
