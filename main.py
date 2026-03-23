"""Entry point for the PDF Splitter application."""

import customtkinter as ctk
from gui import App


def main():
    ctk.set_appearance_mode("light")
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
