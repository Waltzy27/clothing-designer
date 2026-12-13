"""Run with: python -m clothing_designer"""
import sys
from PyQt6.QtWidgets import QApplication
from .gui.window import GarmentCADWindow


def main():
        app = QApplication(sys.argv)
        win = GarmentCADWindow()
        win.show()
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
