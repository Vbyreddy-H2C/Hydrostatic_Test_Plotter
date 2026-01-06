import tkinter as tk
from tkinter import filedialog, messagebox
import os
import re
import io
from datetime import datetime

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
# Corrected the import on the line below
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib import colors
from reportlab.lib.units import inch


class BatchReporter:
    """
    A GUI application to batch process hydrostatic test files into PDF and PNG reports.
    """

    def __init__(self, master):
        """Initializes the main application window."""
        self.master = master
        master.title("Batch Report Generator")
        master.geometry("400x150")
        master.resizable(False, False)

        main_frame = tk.Frame(master, padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        label = tk.Label(main_frame, text="Select multiple test files to generate PDF & PNG reports.", wraplength=360)
        label.pack(pady=(0, 15))

        btn_process = tk.Button(
            main_frame,
            text="Select Files and Generate Reports",
            command=self.run_batch_process,
            bg="#007bff",
            fg="white",
            font=('Helvetica', 10, 'bold'),
            relief=tk.FLAT,
            padx=10,
            pady=5
        )
        btn_process.pack()

    def parse_time_str(self, time_str):
        """
        Parses the custom time string (e.g., '1m2s345ms') into total seconds.
        """
        total_seconds = 0.0
        pattern = re.compile(
            r'^((?P<minutes>\d+)m)?((?P<seconds>\d+)s)?((?P<milliseconds>\d+)ms)?$'
        )
        match = pattern.match(time_str)
        if not match or not match.group(0):
            return None
        parts = match.groupdict()
        if parts['minutes']:
            total_seconds += int(parts['minutes']) * 60
        if parts['seconds']:
            total_seconds += int(parts['seconds'])
        if parts['milliseconds']:
            total_seconds += int(parts['milliseconds']) / 1000.0
        return total_seconds

    def process_file(self, filepath):
        """
        Reads, validates, and parses the data from a single test file.
        """
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            lines = [line.strip() for line in f.readlines()]

        if len(lines) < 8:
            raise ValueError("File is too short.")

        test_name = lines[1]
        setpoint_match = re.match(r'(\d+(\.\d+)?)bar', lines[2])
        if not setpoint_match:
            raise ValueError("Invalid pressure setpoint format on line 3.")
        setpoint = setpoint_match.group(1)
        duration = lines[3]

        test_datetime_str = lines[4]
        try:
            dt_obj = datetime.strptime(test_datetime_str, '%Y-%m-%d_%H-%M-%S')
            formatted_datetime = dt_obj.strftime('%d-%m-%Y %H:%M:%S')
        except ValueError:
            formatted_datetime = test_datetime_str

        if duration.endswith('m'):
            num = duration[:-1]
            formatted_duration = f"{num} minute{'s' if num != '1' else ''}"
        elif duration.endswith('s'):
            num = duration[:-1]
            formatted_duration = f"{num} second{'s' if num != '1' else ''}"
        else:
            formatted_duration = duration

        data_start_index = -1
        for i in range(6, len(lines) - 1):
            parts_current = lines[i].split('\t')
            is_current_data = len(parts_current) == 2 and self.parse_time_str(parts_current[0]) is not None
            if is_current_data and i + 1 < len(lines):
                parts_next = lines[i + 1].split('\t')
                is_next_data = len(parts_next) == 2 and self.parse_time_str(parts_next[0]) is not None
                if is_next_data:
                    data_start_index = i
                    break

        if data_start_index == -1:
            raise ValueError("Could not find a valid data block.")

        time_data, pressure_data = [], []
        for i in range(data_start_index, len(lines)):
            line = lines[i]
            if not line or '\t' not in line:
                break
            parts = line.split('\t')
            time_val = self.parse_time_str(parts[0])
            if time_val is not None:
                time_data.append(time_val)
                pressure_data.append(float(parts[1]))

        if not time_data:
            raise ValueError("No data points were found.")

        time_above_570 = sum(
            time_data[i] - time_data[i - 1]
            for i in range(1, len(time_data))
            if pressure_data[i - 1] > 570
        )

        pmax, result = None, None
        for line in reversed(lines):
            if line.startswith("Pmax_") and pmax is None:
                pmax = float(line.split('_')[1])
            elif line.startswith("Prufergebnis_") and result is None:
                result = line.split('_', 1)[1]
            if pmax is not None and result is not None:
                break

        if pmax is None or result is None:
            raise ValueError("Could not find Pmax or Test Result in footer.")

        final_result = "PASS" if result == "GUT" else "FAIL"

        return {
            "name": test_name, "time": time_data, "pressure": pressure_data,
            "setpoint": f"{setpoint} bar", "duration": formatted_duration,
            "pmax": f"{pmax:.4f} bar", "result": final_result,
            "time_above_570": f"{time_above_570:.3f} s", "start_datetime": formatted_datetime,
        }

    def create_pdf_report(self, data, output_path):
        """Generates a professional PDF report from the processed data."""
        doc = SimpleDocTemplate(output_path, pagesize=A4, topMargin=inch, bottomMargin=inch)
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name='TitleStyle', parent=styles['h1'], fontName='Helvetica-Bold', fontSize=18,
                                  spaceAfter=14, alignment=TA_CENTER))
        story = []

        story.append(Paragraph(data['name'], styles['TitleStyle']))
        story.append(Spacer(1, 0.25 * inch))

        # Generate plot image in-memory
        buffer = io.BytesIO()
        fig, ax = plt.subplots(figsize=(7.5, 4))
        ax.plot(data['time'], data['pressure'], color='#007bff', linewidth=1.5)
        ax.axhline(y=570, color='r', linestyle='--', label='Minimum test pressure (570 bar)')
        ax.set_title("Pressure over Time", fontsize=14, weight='bold')
        ax.set_xlabel("Time (seconds)", fontsize=10)
        ax.set_ylabel("Pressure (bar)", fontsize=10)
        ax.grid(True, which='both', linestyle='--', linewidth=0.5)
        ax.legend()
        fig.tight_layout()
        plt.savefig(buffer, format='png', dpi=300)
        plt.close(fig)
        buffer.seek(0)
        story.append(Image(buffer, width=7.5 * inch, height=4 * inch))
        story.append(Spacer(1, 0.4 * inch))

        summary_data = [
            ['Test Result:', Paragraph(f"<b>{data['result']}</b>", styles['BodyText'])],
            ['Test Start:', data['start_datetime']],
            ['Minimum Test Pressure:', '570 bar'],
            ['Target Hold Duration:', data['duration']],
            ['Max Pressure (Pmax):', data['pmax']],
            ['Time Above 570 bar:', data['time_above_570']],
        ]

        summary_table = Table(summary_data, colWidths=[2.5 * inch, 4.5 * inch])
        summary_table.hAlign = 'CENTER'
        summary_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 12), ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor("#222222")),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, colors.HexColor("#fafafa")]),
        ]))
        story.append(summary_table)

        doc.build(story)

    def create_png_report(self, data, output_path):
        """
        Generates a high-quality, A4-sized PNG image report.
        """
        # Set figure size to A4 dimensions in inches (8.27 x 11.69)
        fig = plt.figure(figsize=(8.27, 11.69))

        # Use GridSpec for a structured layout (Title, Plot, Table)
        gs = gridspec.GridSpec(3, 1, height_ratios=[1, 8, 4], hspace=0.4)
        ax_title = fig.add_subplot(gs[0])
        ax_plot = fig.add_subplot(gs[1])
        ax_table = fig.add_subplot(gs[2])

        # --- Populate Content ---

        # 1. Title
        ax_title.text(0.5, 0.5, data['name'], ha='center', va='center', fontsize=20, weight='bold')
        ax_title.axis('off')

        # 2. Graph
        ax_plot.plot(data['time'], data['pressure'], color='#007bff', linewidth=1.5)
        ax_plot.axhline(y=570, color='r', linestyle='--', label='Min test pressure (570 bar)')
        ax_plot.set_title("Pressure over Time", fontsize=14, weight='bold')
        ax_plot.set_xlabel("Time (seconds)", fontsize=10)
        ax_plot.set_ylabel("Pressure (bar)", fontsize=10)
        ax_plot.grid(True, which='both', linestyle='--', linewidth=0.5)
        ax_plot.legend(fontsize='small')

        # 3. Summary Table
        ax_table.axis('off')
        summary_data = [
            ['Test Result:', data['result']],
            ['Test Start:', data['start_datetime']],
            ['Min Test Pressure:', '570 bar'],
            ['Target Duration:', data['duration']],
            ['Max Pressure (Pmax):', data['pmax']],
            ['Time > 570 bar:', data['time_above_570']],
        ]

        table = ax_table.table(cellText=summary_data, colWidths=[0.4, 0.6], cellLoc='left', loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(11)
        table.scale(1, 1.8)  # Adjust cell height for better spacing

        # Style the table
        for (row, col), cell in table.get_celld().items():
            if col == 0:
                cell.set_text_props(weight='bold')
                cell.set_facecolor('#f0f0f0') # Light gray for key column
            cell.set_edgecolor('lightgray')

        # Adjust layout to prevent elements from overlapping
        fig.tight_layout(pad=0.5)

        # Save the final figure to a PNG file
        plt.savefig(
            output_path,
            dpi=300, # High resolution
            format='png',
            bbox_inches='tight',
            pad_inches=0.2 # Add a small, clean border
        )
        plt.close(fig) # Free up memory

    def run_batch_process(self):
        """Main function to handle file selection and processing loop."""
        filepaths = filedialog.askopenfilenames(
            title="Select Hydrostatic Test Files",
            filetypes=(("CSV files", "*.csv"), ("Text files", "*.txt"), ("All files", "*.*"))
        )
        if not filepaths:
            return

        reports_dir = os.path.join(os.path.dirname(filepaths[0]), "reports")
        os.makedirs(reports_dir, exist_ok=True)

        success_count, errors = 0, []
        for f_path in filepaths:
            basename = os.path.basename(f_path)
            try:
                print(f"Processing {basename}...")
                parsed_data = self.process_file(f_path)
                safe_test_name = re.sub(r'[\\/*?:"<>|]', "", parsed_data['name'])

                pdf_filename = f"{safe_test_name}_report.pdf"
                png_filename = f"{safe_test_name}_report.png"
                pdf_output_path = os.path.join(reports_dir, pdf_filename)
                png_output_path = os.path.join(reports_dir, png_filename)

                self.create_pdf_report(parsed_data, pdf_output_path)
                self.create_png_report(parsed_data, png_output_path)

                success_count += 1
            except Exception as e:
                errors.append(f"{basename}: {e}")
                print(f"Error processing {basename}: {e}")

        message = f"Batch process complete.\n\nSuccessfully generated {success_count} reports (PDF and PNG)."
        if errors:
            message += "\n\nErrors encountered:\n" + "\n".join(errors)
        messagebox.showinfo("Process Complete", message)


if __name__ == "__main__":
    root = tk.Tk()
    app = BatchReporter(root)
    root.mainloop()