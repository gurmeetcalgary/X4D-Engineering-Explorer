PRIMARY_BUTTON_STYLE = """
QPushButton {
    font-size: 11pt;
    font-weight: bold;
    padding: 7px 16px;
    min-height: 34px;
    border-radius: 5px;
}
"""

SCAN_BUTTON_STYLE = """
QPushButton {
    background-color: #0d6fd1;
    color: white;
    font-size: 11pt;
    font-weight: bold;
    padding: 7px 18px;
    min-height: 34px;
    border-radius: 5px;
}
QPushButton:hover {
    background-color: #0b5fb3;
}
"""

STOP_BUTTON_STYLE = """
QPushButton {
    background-color: #d71920;
    color: white;
    font-size: 11pt;
    font-weight: bold;
    padding: 7px 18px;
    min-height: 34px;
    border-radius: 5px;
}
QPushButton:hover {
    background-color: #b5141a;
}
"""

EXPORT_BUTTON_STYLE = """
QPushButton {
    background-color: #16853b;
    color: white;
    font-size: 11pt;
    font-weight: bold;
    padding: 7px 18px;
    min-height: 34px;
    border-radius: 5px;
}
QPushButton:hover {
    background-color: #116b2f;
}
"""

SECONDARY_BUTTON_STYLE = """
QPushButton {
    font-size: 10pt;
    font-weight: bold;
    padding: 6px 12px;
    min-height: 30px;
    border-radius: 4px;
}
"""

SMALL_ICON_BUTTON_STYLE = """
QPushButton {
    min-width: 34px;
    max-width: 38px;
    min-height: 30px;
    padding: 3px;
}
"""

GROUP_STYLE = """
QGroupBox {
    font-weight: bold;
    border: 1px solid #d0d0d0;
    border-radius: 4px;
    margin-top: 8px;
    padding-top: 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0px 4px 0px 4px;
}
"""
