# Critical Value Chain Auditor

## Project Overview

The Critical Value Chain Auditor system integrates LIS critical value push notifications, nurse confirmations, and doctor handling records from three data sources. It constructs a state machine, automatically reconstructs the critical value response chain, flags delayed confirmations and unclosed events, and outputs department-level audit reports.

## Core Modules

- **Data Loading**: Supports CSV/Excel format for loading LIS critical values, nursing confirmations, and doctor handling records from three data sources
- **Patient ID Linking**: Exact matching and fuzzy matching to handle cases where outpatient IDs differ from inpatient IDs
- **State Machine**: NEW → LIS_SENT → NURSE_CONFIRMED → DOCTOR_NOTIFIED → DOCTOR_HANDLED → CLOSED
- **Audit Engine**: Detects timeout nodes, unclosed chains, and calculates average response times
- **Report Generation**: Supports CLI table output, HTML visualization reports, JSON export, and Excel export
- **Streamlit Dashboard**: Interactive visualization interface with data upload and filtering support

## Installation

```bash
# Clone the project
git clone <repository-url>
cd critical-value-chain-auditor

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

## Usage Examples

### Generate Sample Data

Before formal use, you can generate sample data for testing:

```bash
python data/generate_sample_data.py
```

This script generates the following files:
- `data/lis_critical_values.csv` - LIS critical value records
- `data/nurse_confirmations.csv` - Nursing confirmation records
- `data/emr_handlings.csv` - Doctor handling records
- `data/sample_patient_links.csv` - Patient ID linking data

---

## [CLI Usage Examples]

### 1. Load Data and Execute Audit

```bash
python cli.py audit --lis data/lis_critical_values.csv \
                    --nurse data/nurse_confirmations.csv \
                    --doctor data/emr_handlings.csv
```

**Output Description**:
- Results are displayed in the terminal as colored tables
- Timeout nodes are highlighted in red
- Shows total chain count, closure rate, timeout rate, and average response time
- Displays abnormal chain list grouped by department

**Sample Output**:
```
============= Critical Value Response Chain Audit Report ============
Total Chains: 50  |  Closure Rate: 82%  |  Timeout Rate: 18%
Avg Confirmation Time: 8.3 min  |  Avg Handling Time: 22.1 min

【Timeout Chains】（9）
┌─────────────────────────────────────────────┐
│ Patient: Zhang San  Dept: Cardiology  Timeout: LIS→Confirm 28min │
│ Patient: Li Si  Dept: Emergency  Timeout: Confirm→Handle 45min │
└─────────────────────────────────────────────┘

【Unclosed Chains】（3）
┌─────────────────────────────────────────────┐
│ Patient: Wang Wu  Dept: Respiratory  Status: DOCTOR_HANDLED  │
└─────────────────────────────────────────────┘
```

### 2. Generate HTML Report

```bash
python cli.py audit --lis data/lis_critical_values.csv \
                    --nurse data/nurse_confirmations.csv \
                    --doctor data/emr_handlings.csv \
                    --format html \
                    --output report_output/
```

**Output Description**:
- Generates HTML files in the `report_output/` directory
- Contains interactive charts and clickable drill-down detail pages
- Supports PDF export (via browser print)

**Generated Files**:
- `report_output/audit_overview.html` - Audit overview
- `report_output/chain_details.html` - Chain details
- `report_output/department_stats.html` - Department statistics

### 3. Batch Query by Department

```bash
python cli.py batch --department Cardiology \
                    --start-date 2024-01-01 \
                    --end-date 2024-01-31
```

**Filter Parameters**:
- `--department`: Specify department name (supports fuzzy matching)
- `--start-date`: Start date (format YYYY-MM-DD)
- `--end-date`: End date (format YYYY-MM-DD)
- `--test-type`: Test item type (e.g., blood potassium, blood sodium)
- `--output`: Output file path (optional, defaults to terminal)

**Output Description**:
- Displays chain list matching the criteria
- Shows timeout rate and closure rate statistics for the department
- Supports CSV format export

### 4. Export Excel Report

```bash
python cli.py export --output audit_report.xlsx
```

**Excel File Contains the Following Sheets**:

| Sheet Name | Content Description |
|------------|---------------------|
| Sheet1: Overview Stats | Total chain count, closure rate, timeout rate, avg response time |
| Sheet2: Timeout Chain Details | All timeout chains with patient, department, timeout type, delay duration |
| Sheet3: Unclosed Chains | All unclosed chains with current status and pending steps |
| Sheet4: Department Stats | Critical value count, response rate, timeout rate ranking by department |
| Sheet5: Raw Data | Imported original data records |

---

## [Streamlit Usage Examples]

### 1. Launch Dashboard

```bash
streamlit run streamlit_app.py
```

After launching, open http://localhost:8501 in your browser

### 2. Upload Data Files

In the **"Data Upload"** section of the left sidebar, upload the following files in order:

| File Type | Description |
|-----------|-------------|
| LIS Critical Value CSV | Required, critical value records exported from LIS system |
| Nursing Confirmation CSV | Required, confirmation records exported from nursing system |
| Doctor Handling CSV | Required, handling records exported from EMR system |
| Patient Linking CSV | Optional, outpatient ID to inpatient ID mapping data |

**Upload Validation**:
- System automatically checks if required fields are complete
- Validates timestamp format
- Shows data loading results (success count, skipped count, error count)

### 3. Use Filters

Configure filters in the **"Filter Conditions"** section of the left sidebar:

- **Department Multi-select**: Select departments to view (Ctrl/Cmd multi-select supported)
- **Date Range**: Select date range (default shows last 30 days)
- **Timeout Type**:
  - All (default)
  - Show only timeout chains
  - Show only unclosed chains
- **Test Item Type**: Dropdown selection or search input
- **Keyword Search**: Search by patient name or doctor name

**Real-time Updates**: When filter conditions change, all charts and tables automatically recalculate and refresh.

### 4. Export Reports

Export options are provided in the upper right corner or below the filters:

| Export Format | Description |
|---------------|-------------|
| Download HTML | Export self-contained HTML report (can be emailed) |
| Download CSV | Export modern data tables as CSV files |
| Download Excel | Export complete Excel report with multiple sheets |

---

## [Configuration]

### Environment Variables

Configure via `.env` file or environment variables:

```bash
# Create .env file
cp .env.example .env

# Edit configuration
LOG_LEVEL=INFO        # Log level: DEBUG/INFO/WARNING/ERROR
DATA_DIR=./data       # Data directory path
OUTPUT_DIR=./report_output  # Report output directory
LOG_DIR=./logs        # Log file directory
```

### Data File Paths

You can specify different paths via CLI parameters:

```bash
python cli.py audit --lis /path/to/lis.csv \
                    --nurse /path/to/nurse.csv \
                    --doctor /path/to/doctor.csv
```

### Field Mapping Configuration

If data source field names differ from the system standard fields, you can configure field mapping in `src/config.py`:

```python
LIS_CRITICAL_VALUE_MAPPING = {
    'original_field_name': 'standard_field_name',
    # For example:
    'patient_id': 'patient_id',
    'report_time': 'report_time',
}
```

Refer to comments in `src/config.py` for detailed mapping configuration.

## Project Structure

```
critical-value-chain-auditor/
├── src/
│   ├── models.py          # Data model definitions
│   ├── config.py          # Configuration and field mapping
│   ├── linker.py          # Patient ID linker
│   ├── state_machine.py   # State machine
│   ├── auditor.py         # Audit engine
│   ├── logger.py          # Logging module
│   ├── validators.py      # Data validation
│   ├── loaders/           # Data loaders
│   └── reporters/         # Report generators
├── data/                  # Data directory
├── tests/                 # Unit tests
├── cli.py                 # CLI entry point
├── streamlit_app.py       # Streamlit dashboard
├── requirements.txt      # Dependencies
└── pyproject.toml        # Package configuration
```

## State Transition Rules

| State Transition | Maximum Allowed Time |
|------------------|---------------------|
| LIS_SENT → NURSE_CONFIRMED | 15 minutes |
| NURSE_CONFIRMED → DOCTOR_HANDLED | 30 minutes |

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
