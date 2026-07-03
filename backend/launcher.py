"""PyInstaller entry point."""

import multiprocessing

from backend.app.main import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
