from core.startup import initialize_application
from ui.main_window import X4DEngineeringExplorer

if __name__ == "__main__":
    initialize_application()
    app = X4DEngineeringExplorer()
    app.mainloop()
