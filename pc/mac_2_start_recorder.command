#!/bin/bash
# WorkLog AI - start recording on this Mac (keep this Terminal window open, you can minimise it)
cd "$(dirname "$0")"
exec ./venv/bin/python recorder.py
