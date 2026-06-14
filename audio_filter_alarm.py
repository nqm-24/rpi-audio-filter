#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Raspberry Pi Real-time Adaptive Lowpass Filter + Audio Type Detection
Features: Advanced Rule-based Alarm Detection with Temporal Debounce & Full-Screen Warning
"""

import numpy as np
import pyaudio
import threading
import queue
import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from scipy.signal import butter, lfilter
from collections import deque
import wave
from datetime import datetime

plt.rcParams['axes.unicode_minus'] = False 

class AdaptiveAudioFilter:
    def __init__(self, root):
        self.root = root
        self.root.title("RPi Adaptive Lowpass Filter & Smart Detection")
        self.root.geometry("1000x750")

        # Audio stream parameters
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000
        self.CHUNK = 1024

        # Frequency control parameters
        self.cutoff_freq = 4000
        self.min_freq = 1000  
        self.max_freq = 7500  
        self.smoothing_factor = 0.1  

        # Mode flags & Debounce variables
        self.auto_mode = False  
        self.is_recording = False
        
        # --- Alarm Debounce Parameters ---
        self.alarm_counter = 0              # Frame counter for continuous alarm states
        self.ALARM_TRIGGER_FRAMES = 4       # Must detect alarm for 4 continuous frames (~0.25s) to trigger
        self.is_alarming = False            # Current UI state

        # Data buffers
        self.audio_queue = queue.Queue(maxsize=20)
        self.filtered_queue = queue.Queue(maxsize=20)
        self.frames = []

        # Audio interface
        self.p = pyaudio.PyAudio()
        self.update_filter_coefficients()

        # Build GUI and Plots
        self.create_widgets()
        self.create_plot()
        
        # Create Full-Screen Alarm Overlay (Hidden initially)
        self.alarm_overlay = tk.Label(self.root, text="ALARM DETECTED ", 
                                      bg="#D32F2F", fg="white", font=("Arial", 60, "bold"))

        # Start background threads
        self.update_thread = threading.Thread(target=self.update_loop, daemon=True)
        self.update_thread.start()

        self.auto_thread = threading.Thread(target=self.auto_tune_loop, daemon=True)
        self.auto_thread.start()

    def update_filter_coefficients(self):
        nyq = 0.5 * self.RATE
        normal_cutoff = self.cutoff_freq / nyq
        self.b, self.a = butter(N=2, Wn=normal_cutoff, btype='low', analog=False)
        self.zi = np.zeros(max(len(self.a), len(self.b)) - 1)

    def apply_filter(self, data):
        y, self.zi = lfilter(self.b, self.a, data.astype(np.float32), zi=self.zi)
        return y

    def analyze_spectrum(self, audio_data):
        fft_data = np.abs(np.fft.fft(audio_data))[:self.CHUNK // 2]
        freqs = np.fft.fftfreq(self.CHUNK, 1 / self.RATE)[:self.CHUNK // 2]

        valid_idx = freqs > 300
        fft_valid = fft_data[valid_idx]
        freq_valid = freqs[valid_idx]

        if len(fft_valid) == 0:
            return self.cutoff_freq

        total_energy = np.sum(fft_valid)
        if total_energy < 1000:  
            return self.cutoff_freq

        cumsum = np.cumsum(fft_valid)
        target_idx = np.where(cumsum >= 0.9 * total_energy)[0]

        if len(target_idx) > 0:
            suggested_freq = freq_valid[target_idx[0]]
            suggested_freq = np.clip(suggested_freq, self.min_freq, self.max_freq)
            return int(suggested_freq)
        return self.cutoff_freq

    def detect_audio_type(self, freqs, mag):
        """
        Returns: (status_text, is_alarm_bool)
        """
        valid_idx = freqs > 100
        f = freqs[valid_idx]
        m = mag[valid_idx]
        
        if len(m) == 0:
            return " SILENCE ", False
            
        total_energy = np.sum(m)
        
        if total_energy < 8000:  
            return " SILENCE ", False

        peak_idx = np.argmax(m)
        peak_freq = f[peak_idx]
        peak_mag = m[peak_idx]
        mean_mag = np.mean(m)

        # Stricter Rules: Frequency > 1000Hz AND Peak > 15 times the average
        if peak_freq > 1000 and peak_mag > 15 * mean_mag:
            return f" ALARM ({int(peak_freq)}Hz) ", True
        else:
            return " HUMAN VOICE ", False

    def auto_tune_loop(self):
        while True:
            if self.auto_mode and self.is_recording and not self.audio_queue.empty():
                try:
                    raw_data = self.audio_queue.get_nowait()
                    target_freq = self.analyze_spectrum(raw_data)
                    new_freq = int(self.smoothing_factor * target_freq +
                                   (1 - self.smoothing_factor) * self.cutoff_freq)
                    
                    if abs(new_freq - self.cutoff_freq) > 200:
                        self.cutoff_freq = new_freq
                        self.root.after(0, self.update_freq_display)
                except queue.Empty:
                    pass
            threading.Event().wait(0.1) 

    def update_freq_display(self):
        self.freq_var.set(self.cutoff_freq)
        self.freq_label.config(text=f"{self.cutoff_freq} Hz")
        self.update_filter_coefficients()

    def create_widgets(self):
        control_frame = ttk.Frame(self.root, padding=10)
        control_frame.pack(side=tk.TOP, fill=tk.X)

        self.btn_record = ttk.Button(control_frame, text="Start", command=self.toggle_recording)
        self.btn_record.pack(side=tk.LEFT, padx=5)

        ttk.Button(control_frame, text="Play Origin",
                   command=lambda: self.play_audio(original=True)).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Play Filtered",
                   command=lambda: self.play_audio(original=False)).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Save WAV", command=self.save_audio).pack(side=tk.LEFT, padx=5)

        self.mode_var = tk.BooleanVar(value=False)
        self.chk_auto = ttk.Checkbutton(control_frame, text="Auto Mode",
                                        variable=self.mode_var, command=self.toggle_auto_mode)
        self.chk_auto.pack(side=tk.LEFT, padx=20)

        ttk.Label(control_frame, text="Cutoff:").pack(side=tk.LEFT, padx=5)
        self.freq_var = tk.IntVar(value=self.cutoff_freq)
        self.freq_scale = ttk.Scale(control_frame, from_=500, to=8000,
                                    variable=self.freq_var, orient=tk.HORIZONTAL,
                                    length=200, command=self.on_manual_freq_change)
        self.freq_scale.pack(side=tk.LEFT, padx=5)
        self.freq_label = ttk.Label(control_frame, text=f"{self.cutoff_freq} Hz")
        self.freq_label.pack(side=tk.LEFT)

        self.type_indicator = tk.Label(control_frame, text="[ Waiting... ]", 
                                       foreground="#ff00ff", font=("Arial", 12, "bold"))
        self.type_indicator.pack(side=tk.RIGHT, padx=15)

        self.status_label = ttk.Label(control_frame, text="Ready", foreground="green")
        self.status_label.pack(side=tk.RIGHT, padx=5)

        self.auto_indicator = ttk.Label(control_frame, text="", foreground="orange")
        self.auto_indicator.pack(side=tk.RIGHT, padx=5)

    def toggle_auto_mode(self):
        self.auto_mode = self.mode_var.get()
        if self.auto_mode:
            self.freq_scale.config(state='disabled')
            self.auto_indicator.config(text="[AUTO]")
            self.status_label.config(text="Auto", foreground="blue")
        else:
            self.freq_scale.config(state='normal')
            self.auto_indicator.config(text="")
            self.status_label.config(text="Manual", foreground="green")

    def on_manual_freq_change(self, value):
        if not self.auto_mode:
            self.cutoff_freq = int(float(value))
            self.freq_label.config(text=f"{self.cutoff_freq} Hz")
            self.update_filter_coefficients()
            self.zi = np.zeros(max(len(self.a), len(self.b)) - 1)

    def create_plot(self):
        plt.style.use('dark_background')
        self.fig, axes = plt.subplots(2, 2, figsize=(10, 7), dpi=100)
        self.fig.tight_layout(pad=3.0)

        self.ax_time_raw = axes[0, 0]
        self.line_time_raw, = self.ax_time_raw.plot([], [], 'cyan', lw=0.8)
        self.ax_time_raw.set_title('Original Signal (Time)', fontsize=10)
        self.ax_time_raw.set_ylim(-32768, 32767)
        self.ax_time_raw.set_xlim(0, self.CHUNK)
        self.ax_time_raw.grid(True, alpha=0.3)

        self.ax_time_filt = axes[0, 1]
        self.line_time_filt, = self.ax_time_filt.plot([], [], 'yellow', lw=0.8)
        self.ax_time_filt.set_title('Filtered Signal (Time)', fontsize=10)
        self.ax_time_filt.set_ylim(-32768, 32767)
        self.ax_time_filt.set_xlim(0, self.CHUNK)
        self.ax_time_filt.grid(True, alpha=0.3)

        self.ax_freq_raw = axes[1, 0]
        self.line_freq_raw, = self.ax_freq_raw.plot([], [], 'cyan', lw=1)
        self.line_cutoff = self.ax_freq_raw.axvline(x=self.cutoff_freq, color='r',
                                                    linestyle='--', alpha=0.7, label='Cutoff')
        self.ax_freq_raw.set_title('Original Spectrum', fontsize=10)
        self.ax_freq_raw.set_xlim(0, self.RATE // 2)
        self.ax_freq_raw.set_ylim(0, 100)
        self.ax_freq_raw.grid(True, alpha=0.3)

        self.ax_freq_filt = axes[1, 1]
        self.line_freq_filt, = self.ax_freq_filt.plot([], [], 'yellow', lw=1)
        self.ax_freq_filt.set_title('Filtered Spectrum', fontsize=10)
        self.ax_freq_filt.set_xlim(0, self.RATE // 2)
        self.ax_freq_filt.set_ylim(0, 100)
        self.ax_freq_filt.grid(True, alpha=0.3)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True)

        self.freqs = np.fft.fftfreq(self.CHUNK, 1 / self.RATE)[:self.CHUNK // 2]

    def audio_callback(self, in_data, frame_count, time_info, status):
        audio_data = np.frombuffer(in_data, dtype=np.int16)

        if self.is_recording:
            self.frames.append(audio_data.copy())
            filtered = self.apply_filter(audio_data).astype(np.int16)

            try:
                self.audio_queue.put_nowait(audio_data)
                self.filtered_queue.put_nowait(filtered)
            except queue.Full:
                pass
        return (in_data, pyaudio.paContinue)

    def toggle_recording(self):
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()

    def start_recording(self):
        self.is_recording = True
        self.frames = []
        self.btn_record.config(text="Stop")
        self.status_label.config(text="Recording...", foreground="red")
        self.type_indicator.config(text="[ Analyzing... ]", foreground="white")
        
        # Reset debounce counters
        self.alarm_counter = 0
        if self.is_alarming:
            self.alarm_overlay.place_forget()
            self.is_alarming = False
            
        self.zi = np.zeros(max(len(self.a), len(self.b)) - 1)

        self.stream = self.p.open(
            format=self.FORMAT, channels=self.CHANNELS, rate=self.RATE,
            input=True, frames_per_buffer=self.CHUNK,
            stream_callback=self.audio_callback
        )
        self.stream.start_stream()

    def stop_recording(self):
        self.is_recording = False
        self.btn_record.config(text="Start")
        if self.auto_mode:
            self.status_label.config(text="Auto - Ready", foreground="blue")
        else:
            self.status_label.config(text="Ready", foreground="green")
            
        self.type_indicator.config(text="[ Waiting... ]", foreground="#ff00ff")
        
        # Hide overlay when stopped
        if self.is_alarming:
            self.alarm_overlay.place_forget()
            self.is_alarming = False
            
        if hasattr(self, 'stream'):
            self.stream.stop_stream()
            self.stream.close()

    def update_loop(self):
        while True:
            if self.is_recording and not self.audio_queue.empty():
                try:
                    raw = self.audio_queue.get_nowait()
                    filt = self.filtered_queue.get_nowait()

                    raw_mag = np.abs(np.fft.fft(raw))[:self.CHUNK // 2]
                    
                    # Get audio type AND alarm status boolean
                    audio_type, is_alarm_frame = self.detect_audio_type(self.freqs, raw_mag)
                    self.type_indicator.config(text=audio_type)

                    # --- ALARM DEBOUNCE LOGIC ---
                    if is_alarm_frame:
                        self.alarm_counter += 1
                    else:
                        self.alarm_counter = 0

                    if self.alarm_counter >= self.ALARM_TRIGGER_FRAMES:
                        # Trigger Overlay
                        if not self.is_alarming:
                            self.alarm_overlay.place(relx=0.5, rely=0.5, anchor='center', relwidth=1, relheight=1)
                            self.alarm_overlay.lift() # Bring to absolute front
                            self.is_alarming = True
                        
                        # Update overlay text with exact frequency
                        self.alarm_overlay.config(text=f"🚨 ALARM DETECTED 🚨\n\n{audio_type.strip()}")
                    else:
                        # Hide Overlay
                        if self.is_alarming:
                            self.alarm_overlay.place_forget()
                            self.is_alarming = False
                    # ----------------------------

                    fft_raw = 20 * np.log10(raw_mag + 1e-10)
                    fft_filt = 20 * np.log10(np.abs(np.fft.fft(filt))[:self.CHUNK // 2] + 1e-10)

                    x = np.arange(len(raw))
                    self.line_time_raw.set_data(x, raw)
                    self.line_time_filt.set_data(x, filt)
                    self.line_freq_raw.set_data(self.freqs, fft_raw)
                    self.line_freq_filt.set_data(self.freqs, fft_filt)

                    self.line_cutoff.set_xdata([self.cutoff_freq, self.cutoff_freq])

                    mode_str = "AUTO" if self.auto_mode else "MANUAL"
                    self.ax_time_filt.set_title(f'Filtered (Time) - {mode_str} {self.cutoff_freq}Hz',
                                                fontsize=10)

                    self.canvas.draw_idle()
                except queue.Empty:
                    pass
            threading.Event().wait(0.066)  

    def play_audio(self, original=True):
        if not self.frames:
            return

        def play():
            data = np.concatenate(self.frames) if original else \
                lfilter(self.b, self.a, np.concatenate(self.frames).astype(np.float32)).astype(np.int16)
            stream = self.p.open(format=self.FORMAT, channels=self.CHANNELS,
                                 rate=self.RATE, output=True)
            for i in range(0, len(data), 1024):
                stream.write(data[i:i + 1024].tobytes())
            stream.close()

        threading.Thread(target=play, daemon=True).start()

    def save_audio(self):
        if not self.frames:
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        for name, data in [("raw", np.concatenate(self.frames)),
                           ("filtered", lfilter(self.b, self.a,
                                                np.concatenate(self.frames).astype(np.float32)).astype(np.int16))]:
            wf = wave.open(f"{name}_{ts}.wav", 'wb')
            wf.setnchannels(self.CHANNELS)
            wf.setsampwidth(self.p.get_sample_size(self.FORMAT))
            wf.setframerate(self.RATE)
            wf.writeframes(data.tobytes())
            wf.close()
        self.status_label.config(text=f"Saved raw_{ts}.wav", foreground="green")

    def on_closing(self):
        self.stop_recording()
        self.p.terminate()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = AdaptiveAudioFilter(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()