import sys

if sys.version_info < (3, 10):
    sys.exit(f"Butuh Python 3.10 atau lebih baru (terdeteksi {sys.version.split()[0]}).")

from gui.app import run

if __name__ == "__main__":
    run()
