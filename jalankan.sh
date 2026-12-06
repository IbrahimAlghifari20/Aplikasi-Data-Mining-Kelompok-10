#!/usr/bin/env bash
# Peluncur satu klik (Linux/Mac): buat venv, pasang dependensi, jalankan aplikasi.
cd "$(dirname "$0")"
PY=$(command -v python3.13 || command -v python3)
[ -d .venv ] || "$PY" -m venv .venv
source .venv/bin/activate
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt
python main.py
