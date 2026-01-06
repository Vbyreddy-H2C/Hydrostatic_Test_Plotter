import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import re
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class HydroTestAnalyzer:
    """
    A GUI application to analyze and visualize hydrostatic test data.
    """

    def __init__(self, master):
        """
        Initializes the main application window.
        """
        self.master = master
        master.title("Hydrostatic Test Analyzer")
        master.geometry("1000x750")
        master.protocol("WM_DELETE_WINDOW", master.quit) # Ensures app quits on close

        # --- Configure style ---
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TButton", padding=6, relief="flat", background="#007bff", foreground="white")
        style.map("TButton", background=[('active', '#0056b3')])
        style.configure("TFrame", background="#f0f0f0")
        style.configure("TLabel", background="#f0f0f0", font=('Helvetica', 10))
        style.configure("Header.TLabel", font=('Helvetica', 12, 'bold'))
        style.configure("Result.TLabel", font=('Helvetica', 11, 'bold'))

        # --- Main frame ---
        main_frame = ttk.Frame(master, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- Top frame for controls ---
        top_frame = ttk.Frame(main_frame, padding=(0, 0, 0, 10))
        top_frame.pack(fill=tk.X)

        self.btn_select_file = ttk.Button(top_frame, text="Select Test File", command=self.select_file)
        self.btn_select_file.pack(side=tk.LEFT)

        self.file_label = ttk.Label(top_frame, text="No file selected", font=('Helvetica', 9, 'italic'))
        self.file_label.pack(side=tk.LEFT, padx=10)

        # --- Bottom frame for results (report and plot) ---
        results_frame = ttk.Frame(main_frame)
        results_frame.pack(fill=tk.BOTH, expand=True)
        results_frame.grid_rowconfigure(0, weight=1)
        results_frame.grid_columnconfigure(1, weight=1)

        # --- Report Frame (Left side) ---
        report_frame = ttk.Frame(results_frame, padding="10", relief="groove", borderwidth=1)
        report_frame.grid(row=0, column=0, sticky="nswe", padx=(0, 10))
        report_frame.grid_propagate(False)
        report_frame.config(width=280)

        ttk.Label(report_frame, text="Test Report", style="Header.TLabel").pack(pady=(0, 15))

        self.report_widgets = {}
        report_keys = [
            "Test Name", "Date & Time", "Pressure Setpoint", "Hold Duration",
            "Max Pressure (Pmax)", "Test Result", "Time above 570 bar"
        ]
        for key in report_keys:
            frame = ttk.Frame(report_frame)
            frame.pack(fill=tk.X, pady=4)
            label = ttk.Label(frame, text=f"{key}:", width=18, anchor="w")
            label.pack(side=tk.LEFT)
            value = ttk.Label(frame, text="--", wraplength=140, anchor="w", style="Result.TLabel")
            value.pack(side=tk.LEFT)
            self.report_widgets[key] = value

        # --- Plot Frame (Right side) ---
        plot_frame = ttk.Frame(results_frame)
        plot_frame.grid(row=0, column=1, sticky="nswe")

        self.fig, self.ax = plt.subplots(facecolor="#f0f0f0")
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # --- Add Matplotlib's navigation toolbar ---
        toolbar = NavigationToolbar2Tk(self.canvas, plot_frame)
        toolbar.update()

        self.init_plot()

    def init_plot(self):
        """Initializes the plot with default text."""
        self.ax.clear()
        self.ax.text(0.5, 0.5, "Select a file to plot the test data",
                     ha='center', va='center', fontsize=12, color='gray')
        self.fig.tight_layout()
        self.canvas.draw()

    def select_file(self):
        """Opens a file dialog to select a file and triggers analysis."""
        filepath = filedialog.askopenfilename(
            title="Select Hydrostatic Test File",
            filetypes=(("CSV files", "*.csv"), ("Text files", "*.txt"), ("All files", "*.*"))
        )
        if filepath:
            self.file_label.config(text=filepath.split('/')[-1])
            self.analyze_file(filepath)

    def parse_time_str(self, time_str):
        """
        Parses the custom time string (e.g., '1m2s345ms') into total seconds.
        Returns a float representing the total seconds, or None if format is invalid.
        """
        total_seconds = 0.0

        # Regex to capture minutes, seconds, and milliseconds components.
        # Anchored to start (^) and end ($) to ensure the whole string matches.
        pattern = re.compile(
            r'^((?P<minutes>\d+)m)?((?P<seconds>\d+)s)?((?P<milliseconds>\d+)ms)?$'
        )

        match = pattern.match(time_str)
        if not match or not match.group(0):  # No match or empty match (for empty input string)
            return None

        parts = match.groupdict()

        if parts['minutes']:
            total_seconds += int(parts['minutes']) * 60
        if parts['seconds']:
            total_seconds += int(parts['seconds'])
        if parts['milliseconds']:
            total_seconds += int(parts['milliseconds']) / 1000.0

        return total_seconds

    def analyze_file(self, filepath):
        """
        Reads, validates, parses, and plots the data from the selected file.
        """
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                lines = [line.strip() for line in f.readlines()]

            # --- Validation and Header Parsing ---
            if len(lines) < 8:
                raise ValueError("File is too short to be a valid test file.")

            test_name = lines[1]

            setpoint_match = re.match(r'(\d+(\.\d+)?)bar', lines[2])
            if not setpoint_match:
                raise ValueError("Invalid pressure setpoint format on line 3.")
            setpoint = float(setpoint_match.group(1))

            duration_match = re.match(r'(\d+)m', lines[3])
            if not duration_match:
                raise ValueError("Invalid duration format on line 4.")
            duration = f"{duration_match.group(1)} minute(s)"

            datetime_match = re.match(r'\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}', lines[4])
            if not datetime_match:
                raise ValueError("Invalid date/time format on line 5.")
            date_time = lines[4].replace('_', ' ')

            if lines[5] != "":
                raise ValueError("Line 6 must be a blank line.")

            # --- Dynamically Find Data Start (New Logic) ---
            # Finds the start by looking for two consecutive data rows.
            data_start_index = -1
            # Iterate up to the second-to-last line to allow checking i+1
            for i in range(6, len(lines) - 1):
                # Check current line format
                parts_current = lines[i].split('\t')
                is_current_data = len(parts_current) == 2 and self.parse_time_str(parts_current[0]) is not None

                if is_current_data:
                    # If current line is valid, check the next one
                    parts_next = lines[i + 1].split('\t')
                    is_next_data = len(parts_next) == 2 and self.parse_time_str(parts_next[0]) is not None

                    if is_next_data:
                        # If both are valid, we've found the start of the data block
                        data_start_index = i
                        break

            if data_start_index == -1:
                raise ValueError("Could not find a valid data block (at least two consecutive data rows required).")

            # --- Data Parsing ---
            time_data, pressure_data = [], []
            for i in range(data_start_index, len(lines)):
                line = lines[i]
                if line == "":
                    break  # End of data block

                parts = line.split('\t')
                if len(parts) != 2:
                    raise ValueError(f"Data format error on line {i + 1}. Expected 2 columns.")

                time_val = self.parse_time_str(parts[0])
                if time_val is None:
                    raise ValueError(f"Invalid time format on line {i + 1}: '{parts[0]}'")

                time_data.append(time_val)
                pressure_data.append(float(parts[1]))

            if not time_data:
                raise ValueError("No data points were found.")

            # --- Calculate time above 570 bar ---
            time_above_570 = 0.0
            if len(time_data) > 1:
                for i in range(1, len(time_data)):
                    # If the pressure at the start of the interval is above 570 bar
                    if pressure_data[i-1] > 570:
                        # Add the duration of this interval to the total
                        time_above_570 += time_data[i] - time_data[i-1]

            # --- Footer Parsing (from the end of the file for robustness) ---
            pmax = None
            result = None
            for line in reversed(lines):
                if pmax is None:
                    pmax_match = re.match(r'Pmax_(\d+(\.\d+)?)', line)
                    if pmax_match:
                        pmax = float(pmax_match.group(1))

                if result is None:
                    result_match = re.match(r'Prufergebnis_(.+)', line)
                    if result_match:
                        result = result_match.group(1)

                if pmax is not None and result is not None:
                    break

            if pmax is None:
                raise ValueError("Could not find or parse the final Pmax value.")
            if result is None:
                raise ValueError("Could not find or parse the final test result.")

            # --- Update GUI with results ---
            self.update_report({
                "Test Name": test_name,
                "Date & Time": date_time,
                "Pressure Setpoint": f"{setpoint} bar",
                "Hold Duration": duration,
                "Max Pressure (Pmax)": f"{pmax:.4f} bar",
                "Test Result": result,
                "Time above 570 bar": f"{time_above_570:.3f} s"
            })
            self.plot_data(time_data, pressure_data, test_name)

        except Exception as e:
            self.init_plot()
            self.clear_report()
            messagebox.showerror("File Format Error", f"Failed to analyze file:\n\n{e}")

    def update_report(self, data):
        """Updates the labels in the report frame with new data."""
        for key, value in data.items():
            if key in self.report_widgets:
                self.report_widgets[key].config(text=value)

    def clear_report(self):
        """Clears the text from all report widgets."""
        for widget in self.report_widgets.values():
            widget.config(text="--")

    def plot_data(self, time_data, pressure_data, title):
        """Plots the parsed data on the matplotlib canvas."""
        self.ax.clear()
        self.ax.plot(time_data, pressure_data, label='Measured Pressure', color='#007bff')
        self.ax.axhline(y=570, color='r', linestyle='--', label='Setpoint (570 bar)')

        self.ax.set_title(f"Hydrostatic Test: {title}", fontsize=14, weight='bold')
        self.ax.set_xlabel("Time (seconds)", fontsize=10)
        self.ax.set_ylabel("Pressure (bar)", fontsize=10)
        self.ax.grid(True, which='both', linestyle='--', linewidth=0.5)
        self.ax.legend()
        self.ax.set_facecolor("#ffffff")
        self.fig.tight_layout()
        self.canvas.draw()


if __name__ == "__main__":
    root = tk.Tk()
    app = HydroTestAnalyzer(root)
    root.mainloop()







