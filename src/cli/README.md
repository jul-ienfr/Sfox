# Card Checker CLI

Command-line interface for the Card Checker addon.

## Installation

The CLI requires `click` for command parsing. `rich` is optional but recommended for better output formatting.

```bash
pip install click rich
```

## Usage

```bash
# Using module
python -m src.cli.card_checker_cli <command> [options]

# Using batch file (Windows)
cardchecker <command> [options]

# Using Python script
python cardchecker <command> [options]
```

## Commands

### Cards Management

```bash
# List all cards
cardchecker cards list
cardchecker cards list --status pending --limit 20

# Add a new card
cardchecker cards add 4111111111111111 --expiry 12/25 --cvv 123

# Import cards from file
cardchecker cards import cards.csv --format csv
cardchecker cards import cards.json --format json
cardchecker cards import cards.txt --format txt

# Export cards
cardchecker cards export output.csv --format csv
cardchecker cards export output.json --format json --status success

# Delete a card
cardchecker cards delete card_abc123 --force
```

### Test Operations

```bash
# Run test on a specific card
cardchecker test run card_abc123 --site amazon_fr

# Quick test (validates card without saving)
cardchecker test quick 4111111111111111 --expiry 12/25 --cvv 123 --site amazon_fr

# Batch test
cardchecker test batch --cards cards.txt --sites sites.txt --parallel 5

# Check test status
cardchecker test status

# Control test session
cardchecker test pause
cardchecker test resume
cardchecker test cancel --force
```

### Results

```bash
# List results
cardchecker results list
cardchecker results list --card card_abc123 --status success

# Export results
cardchecker results export results.csv --format csv
cardchecker results export results.json --format json

# View statistics
cardchecker results stats --period 7d
cardchecker results stats --period 30d
cardchecker results stats --period all
```

### Sites Management

```bash
# List configured sites
cardchecker sites list
cardchecker sites list --psp stripe

# Add a new site
cardchecker sites add https://shop.example.com --psp stripe --name "Example Shop"

# Detect PSP for a URL
cardchecker sites detect https://shop.example.com

# Delete a site
cardchecker sites delete site_abc123 --force
```

### Configuration

```bash
# Show current config
cardchecker config show

# Set a config value
cardchecker config set api_base http://localhost:5000/api/card-checker
cardchecker config set timeout 60
cardchecker config set color false

# Reset to defaults
cardchecker config reset --force
```

### Utility Commands

```bash
# Show version
cardchecker version

# Check API health
cardchecker health

# Show dashboard summary
cardchecker dashboard
```

## Global Options

```bash
--api-url URL      # Override API base URL
--no-color         # Disable colored output
--json             # Output as JSON (for scripting)
--help             # Show help for any command
```

## Environment Variables

- `CARD_CHECKER_API`: Default API base URL (default: `http://localhost:5000/api/card-checker`)

## File Formats

### TXT Format
```
# Comments start with #
4111111111111111|12|25|123|John Doe
4222222222222222|06|26|456|Jane Smith
```

### CSV Format
```csv
number,expiry_month,expiry_year,cvv,cardholder_name
4111111111111111,12,25,123,John Doe
4222222222222222,06,26,456,Jane Smith
```

### JSON Format
```json
{
  "cards": [
    {
      "number": "4111111111111111",
      "expiry_month": "12",
      "expiry_year": "25",
      "cvv": "123",
      "cardholder_name": "John Doe"
    }
  ]
}
```

## Exit Codes

- `0`: Success
- `1`: Error (invalid arguments, API error, etc.)
- `2`: Command cancelled by user

## Configuration File

The CLI stores configuration in `~/.card-checker/config.json`:

```json
{
  "api_base": "http://localhost:5000/api/card-checker",
  "timeout": 30,
  "default_format": "table",
  "color": true
}
```
