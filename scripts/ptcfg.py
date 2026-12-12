"""Shared config, read from environment so every module agrees. transcribe.py sets these before importing anything else.
PT_LO / PT_HI: lowest / highest candidate MIDI pitch (mandolin: 55 = G3 lowest; default top 91).  PT_TUN: tuning offset in semitones (+0.12 = 12 cents sharp)."""
import os
LO=int(os.environ.get('PT_LO','55')); HI=int(os.environ.get('PT_HI','91')); TUN=float(os.environ.get('PT_TUN','0.0'))
SR=22050
