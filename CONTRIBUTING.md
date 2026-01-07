# Contributing to Shift Reply Automation System

Thank you for your interest in contributing!

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/your-username/shift-automation.git`
3. Create a virtual environment: `uv venv && source .venv/bin/activate`
4. Install dependencies: `uv sync`
5. Copy the example config: `cp config/config.example.yaml config/config.yaml`
6. Edit the config with your settings

## Development

### Running Tests

```bash
# Test with sample emails
python main.py --file samples/sample1.txt --dry-run
python main.py --file samples/sample2.txt --dry-run
python main.py --file samples/sample3.txt --dry-run
```

### Code Style

- Follow PEP 8 guidelines
- Use type hints
- Add docstrings to functions and classes

## Pull Requests

1. Create a feature branch: `git checkout -b feature/your-feature`
2. Make your changes
3. Test thoroughly
4. Commit with clear messages
5. Push and create a PR

## Issues

Report bugs or request features via GitHub Issues.
