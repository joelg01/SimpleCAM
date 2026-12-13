class Colors:
    background_light = "#a7e4e6" # Lighter Blue
    background_medium = "#92ddeb" # Light Blue
    background_dark = "#2399c4" # Dark Blue
    background_top_bar = "#62c7dd" # MIDDLE bLUE
    background_label = "#2399c4" # Blue
    background_button = "#62c7dd" # MIDDLE BLUE
    background_panel = "#74cee2" # slightly lighter than the buttons, boxes with lists and views
    background_page = "#0b68a5" # Darker Blue
    error = "#e33d3d" # Red, background of cycles the machine would refuse
    success = "#2e9e5b" # Green, background of the hint bar after saving

# The axis colors of the handwheel (Handwheel/src/Screen.cpp axisColor): X red, Y green, Z blue. A B C take the colors of
# X Y Z, the handwheel's lighter ones can't be read on the light buttons
AXIS_COLORS = {"X": "#ff2828", "Y": "#28dc28", "Z": "#326eff"}
AXIS_COLORS.update(A=AXIS_COLORS["X"], B=AXIS_COLORS["Y"], C=AXIS_COLORS["Z"])
