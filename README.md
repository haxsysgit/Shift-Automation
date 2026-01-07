# Shift Reply Automation System (SRAS)

A real-time email automation system that automatically replies to first-come-first-served shift emails from Team Support / MHR.

## Overview

This system monitors shift notification emails, extracts available shifts, applies decision rules to select the best option, and generates compliant reply emails—all within seconds.

### Key Features

- **Real-time Monitoring**: Gmail IMAP listener detects shift emails within seconds
- **Smart Selection**: Chooses the best shift based on configurable rules (duration, location, time)
- **Auto-Reply**: Sends compliant replies via Gmail SMTP automatically
- **Duplicate Prevention**: SQLite-based tracking prevents replying twice to the same email
- **Dry-Run Mode**: Test the system safely without sending actual emails
- **Production Ready**: Runs as background service with systemd/cron support

---

## Project Structure

```
shift_automation/
├── main.py                    # Main orchestration script
├── requirements.txt           # Python dependencies
├── README.md                  # This documentation
│
├── config/
│   ├── __init__.py
│   ├── config.yaml            # User preferences and settings
│   └── loader.py              # Configuration loader
│
├── parser/
│   ├── __init__.py
│   ├── models.py              # Pydantic data models (Shift, EmailMetadata)
│   └── email_parser.py        # Email parsing and shift extraction
│
├── decision_engine/
│   ├── __init__.py
│   └── rules.py               # Shift selection logic
│
├── reply_engine/
│   ├── __init__.py
│   └── generator.py           # Reply email generation
│
├── storage/
│   ├── __init__.py
│   ├── history.py             # Reply history and duplicate prevention
│   └── reply_history.db       # SQLite database (auto-created)
│
├── email_listener/
│   ├── __init__.py            # Email listener module
│   ├── imap_listener.py       # Gmail IMAP listener with IDLE
│   └── smtp_sender.py         # Gmail SMTP sender for replies
│
├── samples/                   # Sample email files for testing
│   ├── sample1.txt
│   ├── sample2.txt
│   └── sample3.txt
│
└── logs/                      # Log files
    └── shift_automation.log
```

---

## Installation

### Prerequisites

- Python 3.12+
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Setup with uv (Recommended)

```bash
# Navigate to project directory
cd shift_automation

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate
uv pip install pydantic PyYAML
```

### Setup with pip

```bash
# Navigate to project directory
cd shift_automation

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## Usage

### Basic Usage (Dry-Run Mode)

```bash
# Activate virtual environment
source .venv/bin/activate

# Process a sample email (dry-run by default)
python main.py --file samples/sample1.txt
```

### Command-Line Options

| Option | Short | Description |
|--------|-------|-------------|
| `--file PATH` | `-f` | Path to email text file to process |
| `--dry-run` | `-d` | Force dry-run mode (don't send reply) |
| `--send` | `-s` | Disable dry-run mode (send reply) |
| `--listen` | `-l` | Start live IMAP listener for Gmail |
| `--config PATH` | `-c` | Path to custom config file |
| `--list-history` | | Show recent reply history |
| `--clear-history` | | Clear all reply history |

### Examples

```bash
# Process specific email file
python main.py --file /path/to/email.txt

# Force dry-run mode
python main.py --file samples/sample1.txt --dry-run

# Start live Gmail listener (dry-run)
python main.py --listen

# Start live listener with auto-send enabled
python main.py --listen --send

# View reply history
python main.py --list-history

# Clear history (with confirmation)
python main.py --clear-history
```

---

## Live Email Listener (Production Mode)

The system can monitor your Gmail inbox in real-time using IMAP IDLE.

### Prerequisites

1. **Enable 2-Factor Authentication** on your Gmail account
2. **Generate an App Password**:
   - Go to [Google Account Security](https://myaccount.google.com/security)
   - Under "2-Step Verification", click "App passwords"
   - Generate a new password for "Mail"

### Configuration

Add your credentials to `config/config.yaml`:

```yaml
GMAIL_USER: "your-email@gmail.com"
GMAIL_APP_PASSWORD: "xxxx xxxx xxxx xxxx"
```

**⚠️ Security Note**: Never commit credentials to git. Consider using environment variables instead:

```bash
export GMAIL_USER="your-email@gmail.com"
export GMAIL_APP_PASSWORD="xxxx xxxx xxxx xxxx"
```

### Starting the Listener

```bash
# Dry-run mode (recommended for first run)
python main.py --listen

# Production mode (sends real replies)
python main.py --listen --send
```

### How It Works

1. Connects to Gmail via IMAP SSL
2. Monitors INBOX for new emails every 30 seconds
3. Filters for shift emails (from Team Support, subject contains "SHIFT")
4. Processes matching emails through the pipeline
5. Sends reply via SMTP (if not in dry-run mode)

### Stopping the Listener

Press `Ctrl+C` to stop the listener gracefully.

---

## Running as a Background Service (Cron/Systemd)

### Option 1: Cron Job (Simple)

Run the listener on system startup:

```bash
# Edit crontab
crontab -e

# Add this line to start listener on reboot
@reboot cd /path/to/shift_automation && /path/to/shift_automation/.venv/bin/python main.py --listen --send >> /var/log/shift_automation.log 2>&1
```

### Option 2: Systemd Service (Recommended for Production)

Create a systemd service file:

```bash
sudo nano /etc/systemd/system/shift-automation.service
```

Add the following content:

```ini
[Unit]
Description=Shift Reply Automation System
After=network.target

[Service]
Type=simple
User=your-username
WorkingDirectory=/path/to/shift_automation
ExecStart=/path/to/shift_automation/.venv/bin/python main.py --listen --send
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

Enable and start the service:

```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable on boot
sudo systemctl enable shift-automation

# Start the service
sudo systemctl start shift-automation

# Check status
sudo systemctl status shift-automation

# View logs
journalctl -u shift-automation -f
```

### Option 3: Screen/Tmux (Development)

```bash
# Start in a screen session
screen -S shift
cd /path/to/shift_automation
source .venv/bin/activate
python main.py --listen --send

# Detach: Ctrl+A, D
# Reattach: screen -r shift
```

---

## Configuration

Edit `config/config.yaml` to customize behavior:

```yaml
# Preferred locations - shifts here get priority
preferred_locations:
  - Elmhurst

# Allowed job roles (SC, CA, BC)
allowed_roles:
  - SC
  - CA
  - BC

# Time constraints (24-hour format)
earliest_start: "06:00"
latest_end: "19:00"

# Minimum booking duration in days
min_days: 1

# Behavior settings
auto_reply: true    # Enable auto-reply
dry_run: true       # Safe mode - don't send emails

# User details
user_name: "Arinze"
recipient_name: "Shawkat"
```

### Configuration Options

| Setting | Type | Description |
|---------|------|-------------|
| `preferred_locations` | list | Locations to prioritize (partial match) |
| `allowed_roles` | list | Job roles to consider (SC, CA, BC) |
| `earliest_start` | string | Earliest acceptable start time (HH:MM) |
| `latest_end` | string | Latest acceptable end time (HH:MM) |
| `min_days` | int | Minimum booking duration |
| `dry_run` | bool | If true, replies are NOT sent |
| `auto_reply` | bool | Enable automatic replies |

---

## How It Works

### 1. Email Parsing

The parser identifies the booking section in emails by looking for patterns like:
- `Bookings Wednesday 07/01/2026:-`
- `Extra booking Monday 05/01/2026:-`

Then extracts shift rows matching this format:
```
SC Elmhurst 06:00 09:00 1 days School Number 23
CA London D&E UTC 10:30 15:00 ONGOING School Number 117
```

### 2. Decision Engine

Shifts are ranked by:
1. **ONGOING bookings** (highest priority - indefinite work)
2. **Duration** (longer bookings preferred)
3. **Preferred locations** (matching locations get bonus)

Filters applied:
- Allowed roles only
- Within time constraints
- Meets minimum days requirement

### 3. Reply Generation

Generates compliant replies in this exact format:

```
Hello Shawkat,

Please can I book:

SC – Elmhurst
06:00 to 09:00
1 day – School Number 23

Kind regards,
Arinze
```

### 4. Duplicate Prevention

Every processed email is recorded in SQLite database with:
- Email ID (unique identifier)
- Selected shift
- Reply content
- Timestamp
- Sent status

Re-processing the same email will be blocked automatically.

---

## Email Format Reference

### Supported Email Types

The system recognizes emails with:
- **Subject**: "MORNING SHIFT", "REPLY FOR SHIFTS", "CATERING ONGOING", etc.
- **Sender**: Team Support / MHR
- **Body**: Contains booking section with shift rows

### Shift Row Format

```
{JOB} {LOCATION} {START} {END} {DAYS} days School Number {NUMBER}
```

Examples:
- `SC Elmhurst 06:00 09:00 1 days School Number 23`
- `CA William Davies 10:00 13:30 4 days School Number 102`
- `CA London D&E UTC 10:30 15:00 ONGOING School Number 117`

### Job Title Abbreviations

| Code | Meaning |
|------|---------|
| SC | School Cleaning |
| CA | Catering Assistant |
| BC | Building Cleaning |

---

## Testing

### Run Tests Against Samples

```bash
# Test all sample emails
python main.py --file samples/sample1.txt  # Single shift
python main.py --file samples/sample2.txt  # ONGOING shift
python main.py --file samples/sample3.txt  # Multiple shifts
```

### Expected Output

```
[07:55:03] INFO: ==================================================
[07:55:03] INFO: SHIFT REPLY AUTOMATION SYSTEM
[07:55:03] INFO: ==================================================
[07:55:03] INFO: Parsing email content...
[07:55:03] INFO: Found 1 shift(s):
[07:55:03] INFO:   [1] SC – Elmhurst | 06:00 to 09:00 | 1 day(s) | School #23
[07:55:03] INFO: Applying decision rules...
[07:55:03] INFO: Selected shift: SC – Elmhurst | 06:00 to 09:00 | 1 day(s) | School #23
[07:55:03] INFO: Generating reply...
[07:55:03] INFO: DRY-RUN MODE - Reply NOT sent

==================================================
REPLY PREVIEW (DRY-RUN MODE)
==================================================

Hello Shawkat,

Please can I book:

SC – Elmhurst
06:00 to 09:00
1 day – School Number 23

Kind regards,
Arinze

==================================================
```

---

## Future Enhancements

- [ ] **Telegram/Discord Notifications**: Get alerts when shifts are booked
- [ ] **Web Dashboard**: View history and manage settings via UI
- [ ] **Multi-account Support**: Monitor multiple Gmail accounts

---

## Troubleshooting

### No Shifts Found

- Check that the email contains a valid booking section
- Verify the date format matches `DD/MM/YYYY`
- Ensure shift rows follow the expected format

### Duplicate Email Warning

- The system prevents replying twice to the same email
- Use `--clear-history` to reset (with caution)
- Check history with `--list-history`

### Import Errors

- Ensure virtual environment is activated
- Verify all dependencies are installed: `uv pip install pydantic PyYAML`

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## Author

**Arinze** - Shift Reply Automation System

Built for speed, reliability, and simplicity.
