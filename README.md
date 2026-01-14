# Hydrostatic Test Analysis Tools

This repository contains tools for analyzing and generating reports from hydrostatic test data. It consists of two main applications:

1.  **Hydro Test Analyzer**: A GUI tool for interactive, single-file analysis and plotting.
2.  **Hydro Report Generator**: A batch processing tool that generates PDF and PNG reports for multiple test files at once.

## Features

*   **Hydro Test Analyzer**:
    *   Load individual test files (CSV/TXT).
    *   Visualize Pressure vs. Time with a reference line at 570 bar.
    *   Calculate key metrics: Max Pressure (Pmax), Test Result (Pass/Fail), Time above 570 bar.
    *   Interactive plot navigation.

*   **Hydro Report Generator**:
    *   Select multiple files for batch processing.
    *   Automatically generates professional PDF and PNG reports.
    *   Saves reports in a `reports/` subdirectory relative to the input files.

## How to Use (Executables)

The easiest way to use these tools is by running the pre-packaged executables located in the `dist` folder.

1.  Navigate to the `dist` folder.
2.  **To analyze a single file:** Double-click `hydro_test_analyzer.exe`.
    *   Click "Select Test File" to choose your data file.
    *   The results and plot will appear in the window.
3.  **To generate reports for multiple files:** Double-click `hydro_report_generator.exe`.
    *   Click "Select Files and Generate Reports".
    *   Select all the test files you want to process.
    *   Wait for the "Process Complete" message.
    *   Find your reports in the `reports` folder created next to your data files.

## How to Run from Source

If you prefer to run the Python scripts directly, follow these steps.

### Prerequisites

*   Python 3.x installed on your machine.

### Installation

1.  **Install Dependencies**: Open a terminal or command prompt and run the following command to install the required libraries:
    ```bash
    pip install -r requirements.txt
    ```

### Running the Applications

*   **Run the Analyzer**:
    ```bash
    python hydro_test_analyzer.py
    ```

*   **Run the Report Generator**:
    ```bash
    python hydro_report_generator.py
    ```

## Packaging

The executables in the `dist` folder were created using **PyInstaller**. If you need to repackage the applications (e.g., after modifying the code), you can use the following method (assuming PyInstaller is installed):

```bash
pyinstaller --onefile --noconsole hydro_test_analyzer.py
pyinstaller --onefile --noconsole hydro_report_generator.py
```
