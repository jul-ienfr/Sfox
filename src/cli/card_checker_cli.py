#!/usr/bin/env python3
"""
Card Checker CLI - Command-line interface for card checking operations.

Usage:
    python -m src.cli.card_checker_cli <command> [options]
    
Commands:
    cards   - Manage cards (list, add, import, export, delete)
    test    - Run tests (run, quick, batch, status, pause, resume, cancel)
    results - View results (list, export, stats)
    sites   - Manage sites (list, add, detect, delete)
    config  - Configuration (show, set, reset)

Examples:
    python -m src.cli.card_checker_cli cards list --status pending
    python -m src.cli.card_checker_cli test quick 4111111111111111
    python -m src.cli.card_checker_cli results stats --period 7d
"""

import os
import sys
import json
import csv
import click
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import urllib.request
import urllib.error
import urllib.parse

# Try to import Rich for better formatting
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich import print as rprint
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    Console = None


# ============================================================================
# Configuration
# ============================================================================

DEFAULT_API_BASE = "http://localhost:5000/api/card-checker"
CONFIG_FILE = Path.home() / ".card-checker" / "config.json"


def get_config() -> Dict[str, Any]:
    """Load CLI configuration."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "api_base": os.environ.get("CARD_CHECKER_API", DEFAULT_API_BASE),
        "timeout": 30,
        "default_format": "table",
        "color": True
    }


def save_config(config: Dict[str, Any]) -> bool:
    """Save CLI configuration."""
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        return True
    except Exception:
        return False


# ============================================================================
# API Client
# ============================================================================

class APIClient:
    """Simple HTTP client for Card Checker API."""
    
    def __init__(self, base_url: str = None, timeout: int = 30):
        config = get_config()
        self.base_url = (base_url or config.get("api_base", DEFAULT_API_BASE)).rstrip('/')
        self.timeout = timeout or config.get("timeout", 30)
    
    def _request(self, method: str, endpoint: str, data: Dict = None, 
                 params: Dict = None) -> Dict[str, Any]:
        """Make HTTP request to API."""
        url = f"{self.base_url}{endpoint}"
        
        if params:
            query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            if query:
                url = f"{url}?{query}"
        
        headers = {"Content-Type": "application/json"}
        body = json.dumps(data).encode('utf-8') if data else None
        
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else "{}"
            try:
                return {"error": json.loads(error_body).get("error", str(e)), "status": e.code}
            except (json.JSONDecodeError, ValueError, KeyError):
                return {"error": str(e), "status": e.code}
        except urllib.error.URLError as e:
            return {"error": f"Connection failed: {e.reason}", "status": 0}
        except Exception as e:
            return {"error": str(e), "status": 0}
    
    def get(self, endpoint: str, params: Dict = None) -> Dict[str, Any]:
        return self._request("GET", endpoint, params=params)
    
    def post(self, endpoint: str, data: Dict = None) -> Dict[str, Any]:
        return self._request("POST", endpoint, data=data)
    
    def put(self, endpoint: str, data: Dict = None) -> Dict[str, Any]:
        return self._request("PUT", endpoint, data=data)
    
    def delete(self, endpoint: str, params: Dict = None) -> Dict[str, Any]:
        return self._request("DELETE", endpoint, params=params)


# ============================================================================
# Output Formatting
# ============================================================================

class OutputFormatter:
    """Format output for terminal display."""
    
    def __init__(self, use_color: bool = True):
        self.use_color = use_color and RICH_AVAILABLE
        if self.use_color:
            self.console = Console()
    
    def error(self, message: str):
        """Print error message."""
        if self.use_color:
            self.console.print(f"[bold red]Error:[/bold red] {message}")
        else:
            click.echo(f"Error: {message}", err=True)
    
    def success(self, message: str):
        """Print success message."""
        if self.use_color:
            self.console.print(f"[bold green]✓[/bold green] {message}")
        else:
            click.echo(f"✓ {message}")
    
    def warning(self, message: str):
        """Print warning message."""
        if self.use_color:
            self.console.print(f"[bold yellow]Warning:[/bold yellow] {message}")
        else:
            click.echo(f"Warning: {message}")
    
    def info(self, message: str):
        """Print info message."""
        if self.use_color:
            self.console.print(f"[cyan]{message}[/cyan]")
        else:
            click.echo(message)
    
    def table(self, headers: List[str], rows: List[List[str]], title: str = None):
        """Print a table."""
        if self.use_color:
            table = Table(title=title, show_header=True, header_style="bold cyan")
            for header in headers:
                table.add_column(header)
            for row in rows:
                table.add_row(*[str(cell) for cell in row])
            self.console.print(table)
        else:
            # Simple ASCII table
            if title:
                click.echo(f"\n{title}")
                click.echo("=" * len(title))
            
            # Calculate column widths
            widths = [len(h) for h in headers]
            for row in rows:
                for i, cell in enumerate(row):
                    widths[i] = max(widths[i], len(str(cell)))
            
            # Print header
            header_line = " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
            click.echo(header_line)
            click.echo("-" * len(header_line))
            
            # Print rows
            for row in rows:
                row_line = " | ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row))
                click.echo(row_line)
    
    def json(self, data: Any):
        """Print JSON data."""
        if self.use_color:
            from rich.json import JSON
            self.console.print(JSON(json.dumps(data, indent=2, default=str)))
        else:
            click.echo(json.dumps(data, indent=2, default=str))
    
    def panel(self, content: str, title: str = None):
        """Print a panel."""
        if self.use_color:
            self.console.print(Panel(content, title=title))
        else:
            if title:
                click.echo(f"\n┌─ {title} ─┐")
            click.echo(content)
            if title:
                click.echo("└" + "─" * (len(title) + 4) + "┘")


# Global instances
api = APIClient()
fmt = OutputFormatter()


# ============================================================================
# CLI Groups
# ============================================================================

@click.group()
@click.option('--api-url', envvar='CARD_CHECKER_API', help='API base URL')
@click.option('--no-color', is_flag=True, help='Disable colored output')
@click.option('--json', 'json_output', is_flag=True, help='Output as JSON')
@click.pass_context
def cli(ctx, api_url, no_color, json_output):
    """Card Checker CLI - Manage cards and run payment tests."""
    ctx.ensure_object(dict)
    ctx.obj['api'] = APIClient(base_url=api_url)
    ctx.obj['fmt'] = OutputFormatter(use_color=not no_color)
    ctx.obj['json_output'] = json_output


# ============================================================================
# Cards Commands
# ============================================================================

@cli.group()
@click.pass_context
def cards(ctx):
    """Manage payment cards."""
    pass


@cards.command('list')
@click.option('--status', type=click.Choice(['pending', 'success', 'failed', 'blocked']),
              help='Filter by status')
@click.option('--type', 'card_type', type=click.Choice(['visa', 'mastercard', 'amex', 'discover']),
              help='Filter by card type')
@click.option('--limit', '-n', type=int, default=50, help='Maximum number of cards')
@click.pass_context
def cards_list(ctx, status, card_type, limit):
    """List all cards with optional filters."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    params = {}
    if status:
        params['status'] = status
    if card_type:
        params['type'] = card_type
    
    result = api.get('/cards', params=params)
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    cards_data = result.get('cards', [])[:limit]
    
    if ctx.obj.get('json_output'):
        fmt.json(cards_data)
        return
    
    if not cards_data:
        fmt.info("No cards found.")
        return
    
    headers = ['ID', 'Number', 'Type', 'Expiry', 'Status', 'Tests', 'Success Rate']
    rows = []
    
    for card in cards_data:
        card_num = card.get('number', '')
        masked = f"****{card_num[-4:]}" if len(card_num) >= 4 else card_num
        expiry = f"{card.get('expiry_month', '??')}/{card.get('expiry_year', '??')}"
        test_count = card.get('test_count', 0)
        success_count = card.get('success_count', 0)
        success_rate = f"{(success_count/test_count*100):.1f}%" if test_count > 0 else "N/A"
        
        rows.append([
            card.get('id', '')[:12],
            masked,
            card.get('type', 'unknown').upper(),
            expiry,
            card.get('status', 'pending'),
            str(test_count),
            success_rate
        ])
    
    fmt.table(headers, rows, title=f"Cards ({len(cards_data)} of {result.get('total', len(cards_data))})")


@cards.command('add')
@click.argument('card_number')
@click.option('--expiry', '-e', help='Expiry date (MM/YY)')
@click.option('--cvv', '-c', help='CVV code')
@click.option('--name', '-n', help='Cardholder name')
@click.pass_context
def cards_add(ctx, card_number, expiry, cvv, name):
    """Add a new card."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    # Parse expiry
    exp_month, exp_year = "", ""
    if expiry:
        parts = expiry.replace('-', '/').split('/')
        if len(parts) == 2:
            exp_month, exp_year = parts[0], parts[1]
    
    data = {
        "number": card_number.replace(" ", "").replace("-", ""),
        "expiry_month": exp_month,
        "expiry_year": exp_year,
        "cvv": cvv or "",
        "cardholder_name": name or ""
    }
    
    result = api.post('/cards', data=data)
    
    if 'error' in result:
        fmt.error(result['error'])
        if 'details' in result:
            for detail in result['details']:
                fmt.warning(f"  - {detail}")
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
    else:
        fmt.success(f"Card added: {result.get('id', 'unknown')}")
        fmt.info(f"  Type: {result.get('type', 'unknown').upper()}")
        fmt.info(f"  BIN: {result.get('bin', 'N/A')}")


@cards.command('import')
@click.argument('file', type=click.Path(exists=True))
@click.option('--format', '-f', 'file_format', 
              type=click.Choice(['txt', 'csv', 'json', 'auto']),
              default='auto', help='File format')
@click.pass_context
def cards_import(ctx, file, file_format):
    """Import cards from a file."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    file_path = Path(file)
    
    # Detect format if auto
    if file_format == 'auto':
        ext = file_path.suffix.lower()
        file_format = ext[1:] if ext in ['.txt', '.csv', '.json'] else 'txt'
    
    fmt.info(f"Importing from {file_path.name} (format: {file_format})...")
    
    # For now, we'll parse locally and use POST /cards for each
    # In production, you'd use multipart upload to /cards/import
    
    imported = 0
    skipped = 0
    errors = []
    
    try:
        if file_format == 'json':
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                cards_data = data if isinstance(data, list) else data.get('cards', [])
                
            for card in cards_data:
                result = api.post('/cards', data=card)
                if 'error' in result:
                    skipped += 1
                    errors.append(result['error'])
                else:
                    imported += 1
        
        elif file_format == 'csv':
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data = {
                        "number": row.get('number', row.get('card_number', '')),
                        "expiry_month": row.get('expiry_month', row.get('exp_month', '')),
                        "expiry_year": row.get('expiry_year', row.get('exp_year', '')),
                        "cvv": row.get('cvv', row.get('cvc', '')),
                        "cardholder_name": row.get('cardholder_name', row.get('name', ''))
                    }
                    result = api.post('/cards', data=data)
                    if 'error' in result:
                        skipped += 1
                        errors.append(result['error'])
                    else:
                        imported += 1
        
        else:  # txt format: number|month|year|cvv|name
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    
                    parts = line.split('|')
                    if len(parts) >= 4:
                        data = {
                            "number": parts[0].strip(),
                            "expiry_month": parts[1].strip(),
                            "expiry_year": parts[2].strip(),
                            "cvv": parts[3].strip(),
                            "cardholder_name": parts[4].strip() if len(parts) > 4 else ""
                        }
                        result = api.post('/cards', data=data)
                        if 'error' in result:
                            skipped += 1
                            errors.append(result['error'])
                        else:
                            imported += 1
                    else:
                        skipped += 1
                        errors.append(f"Invalid line format: {line[:30]}...")
    
    except Exception as e:
        fmt.error(f"Import failed: {e}")
        return
    
    fmt.success(f"Import complete: {imported} imported, {skipped} skipped")
    if errors and len(errors) <= 5:
        for err in errors:
            fmt.warning(f"  - {err}")
    elif errors:
        fmt.warning(f"  ({len(errors)} errors, showing first 5)")
        for err in errors[:5]:
            fmt.warning(f"  - {err}")


@cards.command('export')
@click.argument('file', type=click.Path())
@click.option('--format', '-f', 'file_format',
              type=click.Choice(['txt', 'csv', 'json']),
              default='csv', help='Export format')
@click.option('--status', help='Filter by status')
@click.pass_context
def cards_export(ctx, file, file_format, status):
    """Export cards to a file."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    params = {}
    if status:
        params['status'] = status
    
    result = api.get('/cards', params=params)
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    cards_data = result.get('cards', [])
    file_path = Path(file)
    
    try:
        if file_format == 'json':
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump({"cards": cards_data, "exported_at": datetime.utcnow().isoformat()}, 
                         f, indent=2)
        
        elif file_format == 'csv':
            with open(file_path, 'w', encoding='utf-8', newline='') as f:
                if cards_data:
                    writer = csv.DictWriter(f, fieldnames=['number', 'expiry_month', 'expiry_year', 
                                                          'cvv', 'cardholder_name', 'type', 'status'])
                    writer.writeheader()
                    for card in cards_data:
                        writer.writerow({k: card.get(k, '') for k in writer.fieldnames})
        
        else:  # txt
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("# Card Checker Export\n")
                f.write(f"# Exported: {datetime.utcnow().isoformat()}\n")
                f.write("# Format: number|month|year|cvv|name\n\n")
                for card in cards_data:
                    line = "|".join([
                        card.get('number', ''),
                        card.get('expiry_month', ''),
                        card.get('expiry_year', ''),
                        card.get('cvv', ''),
                        card.get('cardholder_name', '')
                    ])
                    f.write(line + "\n")
        
        fmt.success(f"Exported {len(cards_data)} cards to {file_path}")
    
    except Exception as e:
        fmt.error(f"Export failed: {e}")


@cards.command('delete')
@click.argument('card_id')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
@click.pass_context
def cards_delete(ctx, card_id, force):
    """Delete a card by ID."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    if not force:
        if not click.confirm(f"Delete card {card_id}?"):
            fmt.info("Cancelled.")
            return
    
    result = api.delete(f'/cards/{card_id}')
    
    if 'error' in result:
        fmt.error(result['error'])
    else:
        fmt.success(f"Card {card_id} deleted.")


# ============================================================================
# Test Commands
# ============================================================================

@cli.group()
@click.pass_context
def test(ctx):
    """Run payment tests."""
    pass


@test.command('run')
@click.argument('card_id')
@click.option('--site', '-s', help='Site configuration to test')
@click.option('--wait', '-w', is_flag=True, help='Wait for result')
@click.pass_context
def test_run(ctx, card_id, site, wait):
    """Run a test for a specific card."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    if not site:
        fmt.error("Site is required. Use --site SITE_NAME")
        return
    
    data = {
        "card_id": card_id,
        "site_config": site
    }
    
    fmt.info(f"Starting test for card {card_id[:12]}... on {site}")
    
    result = api.post('/tests/quick', data=data)
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
    else:
        status = result.get('status', 'unknown')
        if status == 'success':
            fmt.success(f"Test PASSED on {site}")
        else:
            fmt.error(f"Test FAILED on {site}")
        
        if result.get('error_code'):
            fmt.info(f"  Error Code: {result.get('error_code')}")
        if result.get('message'):
            fmt.info(f"  Message: {result.get('message')}")


@test.command('quick')
@click.argument('card_number')
@click.option('--expiry', '-e', help='Expiry date (MM/YY)')
@click.option('--cvv', '-c', help='CVV')
@click.option('--site', '-s', help='Site to test on')
@click.pass_context
def test_quick(ctx, card_number, expiry, cvv, site):
    """Quick test a card number without saving."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    # First, validate the card format
    card_num = card_number.replace(" ", "").replace("-", "")
    
    if not card_num.isdigit() or len(card_num) < 13:
        fmt.error("Invalid card number format")
        return
    
    fmt.info(f"Quick testing card ****{card_num[-4:]}...")
    
    # Add card temporarily
    exp_month, exp_year = "", ""
    if expiry:
        parts = expiry.replace('-', '/').split('/')
        if len(parts) == 2:
            exp_month, exp_year = parts[0], parts[1]
    
    card_data = {
        "number": card_num,
        "expiry_month": exp_month,
        "expiry_year": exp_year,
        "cvv": cvv or "000",
        "cardholder_name": "Quick Test"
    }
    
    # Create card
    result = api.post('/cards', data=card_data)
    
    if 'error' in result:
        fmt.error(f"Card validation failed: {result['error']}")
        return
    
    card_id = result.get('id')
    fmt.success(f"Card validated: {result.get('type', 'unknown').upper()}")
    
    # Run test if site specified
    if site:
        test_result = api.post('/tests/quick', data={
            "card_id": card_id,
            "site_config": site
        })
        
        if 'error' in test_result:
            fmt.error(f"Test failed: {test_result['error']}")
        else:
            status = test_result.get('status', 'unknown')
            if status == 'success':
                fmt.success(f"✓ Card is LIVE on {site}")
            else:
                fmt.warning(f"✗ Card is DEAD on {site}")
    else:
        fmt.info("No site specified. Use --site to test on a specific site.")
    
    # Clean up - delete the temp card
    api.delete(f'/cards/{card_id}')


@test.command('batch')
@click.option('--cards', 'cards_file', type=click.Path(exists=True), 
              help='File with card IDs (one per line)')
@click.option('--sites', 'sites_file', type=click.Path(exists=True),
              help='File with site names (one per line)')
@click.option('--parallel', '-p', type=int, default=3, help='Parallel workers')
@click.option('--mode', type=click.Choice(['sequential', 'parallel']), default='parallel')
@click.pass_context
def test_batch(ctx, cards_file, sites_file, parallel, mode):
    """Run batch tests on multiple cards and sites."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    # Get card IDs
    card_ids = []
    if cards_file:
        with open(cards_file, 'r') as f:
            card_ids = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    else:
        # Get all pending cards
        result = api.get('/cards', params={'status': 'pending'})
        if 'cards' in result:
            card_ids = [c['id'] for c in result['cards']]
    
    if not card_ids:
        fmt.error("No cards to test")
        return
    
    # Get site configs
    site_configs = []
    if sites_file:
        with open(sites_file, 'r') as f:
            site_configs = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    else:
        fmt.error("Sites file is required. Use --sites FILE")
        return
    
    fmt.info(f"Starting batch test: {len(card_ids)} cards × {len(site_configs)} sites")
    fmt.info(f"Mode: {mode}, Workers: {parallel}")
    
    data = {
        "card_ids": card_ids,
        "site_configs": site_configs,
        "mode": mode,
        "parallel_workers": parallel
    }
    
    result = api.post('/tests/start', data=data)
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    session = result.get('session', {})
    fmt.success(f"Batch test started: Session {session.get('id', 'unknown')[:12]}")
    fmt.info(f"Total tests: {session.get('total_tests', 'N/A')}")
    fmt.info("Use 'test status' to monitor progress")


@test.command('status')
@click.pass_context
def test_status(ctx):
    """Show current test session status."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    result = api.get('/tests/status')
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
        return
    
    if not result.get('active'):
        fmt.info("No active test session.")
        return
    
    session = result.get('session', {})
    
    content = f"""Session ID: {session.get('id', 'N/A')[:12]}
Status: {session.get('status', 'N/A')}
Progress: {session.get('completed', 0)}/{session.get('total', 0)}
Success: {session.get('success_count', 0)}
Failed: {session.get('fail_count', 0)}
Started: {session.get('started_at', 'N/A')}"""
    
    fmt.panel(content, title="Test Session Status")


@test.command('pause')
@click.pass_context
def test_pause(ctx):
    """Pause current test session."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    result = api.post('/tests/pause')
    
    if 'error' in result:
        fmt.error(result['error'])
    elif result.get('success'):
        fmt.success("Test session paused.")
    else:
        fmt.warning("Could not pause session.")


@test.command('resume')
@click.pass_context
def test_resume(ctx):
    """Resume paused test session."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    result = api.post('/tests/resume')
    
    if 'error' in result:
        fmt.error(result['error'])
    elif result.get('success'):
        fmt.success("Test session resumed.")
    else:
        fmt.warning("Could not resume session.")


@test.command('cancel')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
@click.pass_context
def test_cancel(ctx, force):
    """Cancel current test session."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    if not force:
        if not click.confirm("Cancel the current test session?"):
            fmt.info("Cancelled.")
            return
    
    result = api.post('/tests/cancel')
    
    if 'error' in result:
        fmt.error(result['error'])
    elif result.get('success'):
        fmt.success("Test session cancelled.")
    else:
        fmt.warning("Could not cancel session.")


# ============================================================================
# Results Commands
# ============================================================================

@cli.group()
@click.pass_context
def results(ctx):
    """View and export test results."""
    pass


@results.command('list')
@click.option('--card', 'card_id', help='Filter by card ID')
@click.option('--status', type=click.Choice(['success', 'failed', 'pending']),
              help='Filter by status')
@click.option('--limit', '-n', type=int, default=50, help='Maximum results')
@click.pass_context
def results_list(ctx, card_id, status, limit):
    """List test results."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    params = {'limit': limit}
    if card_id:
        params['card_id'] = card_id
    if status:
        params['status'] = status
    
    result = api.get('/results', params=params)
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    results_data = result.get('results', [])
    
    if ctx.obj.get('json_output'):
        fmt.json(results_data)
        return
    
    if not results_data:
        fmt.info("No results found.")
        return
    
    headers = ['ID', 'Card', 'Site', 'Status', 'Error', 'Time']
    rows = []
    
    for r in results_data:
        card_num = r.get('card_number', '')
        masked = f"****{card_num[-4:]}" if len(card_num) >= 4 else r.get('card_id', '')[:8]
        
        rows.append([
            r.get('id', '')[:8],
            masked,
            r.get('site_config', r.get('site_name', 'N/A'))[:15],
            r.get('status', 'N/A'),
            r.get('error_code', '-')[:10],
            r.get('created_at', '')[:16]
        ])
    
    fmt.table(headers, rows, title=f"Results ({len(results_data)})")


@results.command('export')
@click.argument('file', type=click.Path())
@click.option('--format', '-f', 'file_format',
              type=click.Choice(['csv', 'json']),
              default='csv', help='Export format')
@click.option('--card', 'card_id', help='Filter by card ID')
@click.option('--status', help='Filter by status')
@click.pass_context
def results_export(ctx, file, file_format, card_id, status):
    """Export results to a file."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    params = {'limit': 10000}
    if card_id:
        params['card_id'] = card_id
    if status:
        params['status'] = status
    
    result = api.get('/results', params=params)
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    results_data = result.get('results', [])
    file_path = Path(file)
    
    try:
        if file_format == 'json':
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump({
                    "results": results_data,
                    "exported_at": datetime.utcnow().isoformat(),
                    "count": len(results_data)
                }, f, indent=2)
        else:  # csv
            with open(file_path, 'w', encoding='utf-8', newline='') as f:
                if results_data:
                    fields = ['id', 'card_id', 'site_config', 'status', 'error_code', 
                             'message', 'created_at', 'duration_ms']
                    writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
                    writer.writeheader()
                    writer.writerows(results_data)
        
        fmt.success(f"Exported {len(results_data)} results to {file_path}")
    
    except Exception as e:
        fmt.error(f"Export failed: {e}")


@results.command('stats')
@click.option('--period', type=click.Choice(['7d', '30d', 'all']), 
              default='7d', help='Time period')
@click.pass_context
def results_stats(ctx, period):
    """Show result statistics."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    result = api.get('/results/statistics')
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
        return
    
    stats = result
    
    total = stats.get('total', 0)
    success = stats.get('success', 0)
    failed = stats.get('failed', 0)
    success_rate = (success / total * 100) if total > 0 else 0
    
    content = f"""Total Tests: {total}
Success: {success} ({success_rate:.1f}%)
Failed: {failed}

By Status:
  ✓ Success: {success}
  ✗ Failed: {failed}
  ○ Pending: {stats.get('pending', 0)}

Period: {period}"""
    
    fmt.panel(content, title="Results Statistics")
    
    # Best cards
    best_cards = api.get('/results/best-cards', params={'limit': 5})
    if 'error' not in best_cards and best_cards:
        fmt.info("\nTop Performing Cards:")
        for i, card in enumerate(best_cards[:5], 1):
            fmt.info(f"  {i}. {card.get('card_id', 'N/A')[:12]} - {card.get('success_rate', 0):.1f}%")


# ============================================================================
# Sites Commands
# ============================================================================

@cli.group()
@click.pass_context
def sites(ctx):
    """Manage test sites."""
    pass


@sites.command('list')
@click.option('--psp', help='Filter by PSP')
@click.pass_context
def sites_list(ctx, psp):
    """List configured sites."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    # Try to get sites from API, fallback to local config files
    result = api.get('/sites', params={'psp': psp} if psp else None)
    
    if 'error' in result:
        # Fallback: list site config files
        fmt.info("API not available. Showing local site configurations...")
        
        sites_dir = Path("configs/sites")
        if sites_dir.exists():
            sites_data = []
            for f in sites_dir.glob("*.json"):
                try:
                    with open(f, 'r', encoding='utf-8') as file:
                        config = json.load(file)
                        sites_data.append({
                            'name': f.stem,
                            'url': config.get('url', 'N/A'),
                            'psp': config.get('psp', 'unknown')
                        })
                except (OSError, json.JSONDecodeError, KeyError):
                    pass
            
            if sites_data:
                headers = ['Name', 'URL', 'PSP']
                rows = [[s['name'], s['url'][:40], s['psp']] for s in sites_data]
                fmt.table(headers, rows, title="Sites")
            else:
                fmt.info("No site configurations found.")
        return
    
    sites_data = result.get('sites', [])
    
    if ctx.obj.get('json_output'):
        fmt.json(sites_data)
        return
    
    if not sites_data:
        fmt.info("No sites configured.")
        return
    
    headers = ['ID', 'Name', 'URL', 'PSP', 'Status']
    rows = []
    
    for site in sites_data:
        rows.append([
            site.get('id', '')[:8],
            site.get('name', 'N/A'),
            site.get('url', 'N/A')[:35],
            site.get('psp', 'unknown'),
            site.get('status', 'active')
        ])
    
    fmt.table(headers, rows, title="Sites")


@sites.command('add')
@click.argument('url')
@click.option('--psp', help='Payment Service Provider')
@click.option('--name', '-n', help='Site name')
@click.pass_context
def sites_add(ctx, url, psp, name):
    """Add a new site configuration."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    data = {
        "url": url,
        "psp": psp or "unknown",
        "name": name or url.split('/')[2] if '/' in url else url
    }
    
    result = api.post('/sites', data=data)
    
    if 'error' in result:
        fmt.error(result['error'])
    else:
        fmt.success(f"Site added: {data['name']}")
        if result.get('detected_psp'):
            fmt.info(f"  Detected PSP: {result.get('detected_psp')}")


@sites.command('detect')
@click.argument('url')
@click.pass_context
def sites_detect(ctx, url):
    """Detect PSP for a URL."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    fmt.info(f"Detecting PSP for {url}...")
    
    result = api.post('/sites/detect', data={"url": url})
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
        return
    
    psp = result.get('psp', 'unknown')
    confidence = result.get('confidence', 0)
    
    content = f"""URL: {url}
Detected PSP: {psp}
Confidence: {confidence:.0%}

Indicators:
"""
    for indicator in result.get('indicators', []):
        content += f"  - {indicator}\n"
    
    fmt.panel(content, title="PSP Detection")


@sites.command('delete')
@click.argument('site_id')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
@click.pass_context
def sites_delete(ctx, site_id, force):
    """Delete a site configuration."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    if not force:
        if not click.confirm(f"Delete site {site_id}?"):
            fmt.info("Cancelled.")
            return
    
    result = api.delete(f'/sites/{site_id}')
    
    if 'error' in result:
        fmt.error(result['error'])
    else:
        fmt.success(f"Site {site_id} deleted.")


# ============================================================================
# Config Commands
# ============================================================================

@cli.group()
@click.pass_context
def config(ctx):
    """Manage CLI configuration."""
    pass


@config.command('show')
@click.pass_context
def config_show(ctx):
    """Show current configuration."""
    fmt = ctx.obj['fmt']
    
    cfg = get_config()
    
    if ctx.obj.get('json_output'):
        fmt.json(cfg)
        return
    
    content = f"""API Base: {cfg.get('api_base', DEFAULT_API_BASE)}
Timeout: {cfg.get('timeout', 30)}s
Default Format: {cfg.get('default_format', 'table')}
Color: {cfg.get('color', True)}

Config File: {CONFIG_FILE}"""
    
    fmt.panel(content, title="CLI Configuration")
    
    # Also show server config if available
    api = ctx.obj['api']
    result = api.get('/config')
    
    if 'error' not in result:
        fmt.info("\nServer Configuration:")
        for key, value in list(result.items())[:10]:
            fmt.info(f"  {key}: {value}")


@config.command('set')
@click.argument('key')
@click.argument('value')
@click.pass_context
def config_set(ctx, key, value):
    """Set a configuration value."""
    fmt = ctx.obj['fmt']
    
    cfg = get_config()
    
    # Type conversion
    if value.lower() == 'true':
        value = True
    elif value.lower() == 'false':
        value = False
    elif value.isdigit():
        value = int(value)
    
    cfg[key] = value
    
    if save_config(cfg):
        fmt.success(f"Configuration updated: {key} = {value}")
    else:
        fmt.error("Failed to save configuration")


@config.command('reset')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
@click.pass_context
def config_reset(ctx, force):
    """Reset configuration to defaults."""
    fmt = ctx.obj['fmt']
    
    if not force:
        if not click.confirm("Reset all CLI configuration to defaults?"):
            fmt.info("Cancelled.")
            return
    
    default_config = {
        "api_base": DEFAULT_API_BASE,
        "timeout": 30,
        "default_format": "table",
        "color": True
    }
    
    if save_config(default_config):
        fmt.success("Configuration reset to defaults.")
    else:
        fmt.error("Failed to reset configuration")


# ============================================================================
# Utility Commands
# ============================================================================

@cli.command('version')
def version():
    """Show CLI version."""
    click.echo("Card Checker CLI v1.0.0")
    click.echo(f"Rich support: {'Yes' if RICH_AVAILABLE else 'No'}")


@cli.command('health')
@click.pass_context
def health(ctx):
    """Check API health status."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    result = api.get('/health')
    
    if 'error' in result:
        fmt.error(f"API unavailable: {result['error']}")
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
        return
    
    status = result.get('status', 'unknown')
    if status == 'healthy':
        fmt.success(f"API is healthy (v{result.get('version', '?')})")
    else:
        fmt.warning(f"API status: {status}")
    
    managers = result.get('managers', {})
    fmt.info("\nComponents:")
    for name, available in managers.items():
        icon = "✓" if available else "✗"
        fmt.info(f"  {icon} {name}")


@cli.command('dashboard')
@click.pass_context
def dashboard(ctx):
    """Show dashboard summary."""
    api = ctx.obj['api']
    fmt = ctx.obj['fmt']
    
    result = api.get('/dashboard')
    
    if 'error' in result:
        fmt.error(result['error'])
        return
    
    if ctx.obj.get('json_output'):
        fmt.json(result)
        return
    
    cards = result.get('cards', {})
    results_data = result.get('results', {})
    session = result.get('session')
    
    # Cards summary
    card_stats = cards.get('statistics', {})
    fmt.info("=== Cards ===")
    fmt.info(f"Total: {card_stats.get('total', 0)}")
    fmt.info(f"  Pending: {card_stats.get('by_status', {}).get('pending', 0)}")
    fmt.info(f"  Success: {card_stats.get('by_status', {}).get('success', 0)}")
    fmt.info(f"  Failed: {card_stats.get('by_status', {}).get('failed', 0)}")
    
    # Results summary
    result_stats = results_data.get('statistics', {})
    fmt.info("\n=== Results ===")
    fmt.info(f"Total Tests: {result_stats.get('total', 0)}")
    fmt.info(f"Success Rate: {result_stats.get('success_rate', 0):.1f}%")
    
    # Active session
    fmt.info("\n=== Session ===")
    if session:
        fmt.info(f"Active: {session.get('id', 'N/A')[:12]}")
        fmt.info(f"Progress: {session.get('completed', 0)}/{session.get('total', 0)}")
    else:
        fmt.info("No active session")


# ============================================================================
# Entry Point
# ============================================================================

def main():
    """Main entry point."""
    cli(obj={})


if __name__ == '__main__':
    main()
