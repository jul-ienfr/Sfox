# -*- coding: utf-8 -*-
"""
Email Notifier for Card Checker
Send email notifications and reports via SMTP.
"""

import asyncio
import logging
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from typing import Optional, Dict, Any, List, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import aiosmtplib

logger = logging.getLogger(__name__)


class ReportType(Enum):
    """Available report types."""
    DAILY_SUMMARY = "daily_summary"
    WEEKLY_SUMMARY = "weekly_summary"
    LIVE_CARDS = "live_cards"
    ERROR_REPORT = "error_report"
    CUSTOM = "custom"


@dataclass
class SMTPConfig:
    """SMTP server configuration."""
    host: str
    port: int
    username: str
    password: str
    use_tls: bool = True
    use_starttls: bool = False
    from_address: Optional[str] = None
    from_name: str = "Card Checker"
    timeout: int = 30
    
    @property
    def sender(self) -> str:
        """Get formatted sender address."""
        email = self.from_address or self.username
        return f"{self.from_name} <{email}>"


@dataclass
class EmailTemplate:
    """Email template with HTML and text versions."""
    subject: str
    html_body: str
    text_body: str
    attachments: List[Dict[str, Any]] = field(default_factory=list)


class EmailNotifier:
    """
    Email Notifier for Card Checker.
    
    Features:
    - SMTP configuration and connection management
    - HTML and plain text email support
    - Report generation and sending
    - Template-based notifications
    - Async email sending
    """
    
    def __init__(self):
        """Initialize email notifier."""
        self.config: Optional[SMTPConfig] = None
        self._stats = {
            "emails_sent": 0,
            "emails_failed": 0,
            "last_sent": None,
        }
        self._data_provider: Optional[callable] = None
    
    def configure_smtp(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        use_tls: bool = True,
        use_starttls: bool = False,
        from_address: Optional[str] = None,
        from_name: str = "Card Checker"
    ) -> bool:
        """
        Configure SMTP settings.
        
        Args:
            host: SMTP server hostname
            port: SMTP server port
            user: SMTP username
            password: SMTP password
            use_tls: Use TLS encryption (port 465)
            use_starttls: Use STARTTLS (port 587)
            from_address: Sender email address (defaults to username)
            from_name: Sender display name
            
        Returns:
            True if configuration is valid
        """
        self.config = SMTPConfig(
            host=host,
            port=port,
            username=user,
            password=password,
            use_tls=use_tls,
            use_starttls=use_starttls,
            from_address=from_address,
            from_name=from_name,
        )
        
        logger.info(f"SMTP configured: {host}:{port}")
        return True
    
    def set_data_provider(self, provider: callable):
        """
        Set a data provider for reports.
        
        Args:
            provider: Callable that returns report data dictionary
        """
        self._data_provider = provider
    
    async def send_email(
        self,
        to: Union[str, List[str]],
        subject: str,
        body: str,
        html_body: Optional[str] = None,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        attachments: Optional[List[Dict[str, Any]]] = None,
        reply_to: Optional[str] = None
    ) -> bool:
        """
        Send an email.
        
        Args:
            to: Recipient(s) email address
            subject: Email subject
            body: Plain text body
            html_body: Optional HTML body
            cc: CC recipients
            bcc: BCC recipients
            attachments: List of attachments [{filename, content, content_type}]
            reply_to: Reply-to address
            
        Returns:
            True if sent successfully
        """
        if not self.config:
            logger.error("SMTP not configured")
            return False
        
        # Normalize recipients
        recipients = [to] if isinstance(to, str) else to
        all_recipients = recipients + (cc or []) + (bcc or [])
        
        try:
            # Create message
            if html_body:
                message = MIMEMultipart("alternative")
                message.attach(MIMEText(body, "plain", "utf-8"))
                message.attach(MIMEText(html_body, "html", "utf-8"))
            else:
                message = MIMEMultipart()
                message.attach(MIMEText(body, "plain", "utf-8"))
            
            # Set headers
            message["Subject"] = subject
            message["From"] = self.config.sender
            message["To"] = ", ".join(recipients)
            
            if cc:
                message["Cc"] = ", ".join(cc)
            if reply_to:
                message["Reply-To"] = reply_to
            
            message["Date"] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S %z")
            message["X-Mailer"] = "CardChecker/1.0"
            
            # Add attachments
            if attachments:
                for att in attachments:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(att["content"])
                    encoders.encode_base64(part)
                    part.add_header(
                        "Content-Disposition",
                        f"attachment; filename={att['filename']}"
                    )
                    message.attach(part)
            
            # Send email asynchronously
            if self.config.use_tls:
                # Direct TLS connection (port 465)
                await aiosmtplib.send(
                    message,
                    hostname=self.config.host,
                    port=self.config.port,
                    username=self.config.username,
                    password=self.config.password,
                    use_tls=True,
                    timeout=self.config.timeout,
                )
            else:
                # STARTTLS connection (port 587)
                await aiosmtplib.send(
                    message,
                    hostname=self.config.host,
                    port=self.config.port,
                    username=self.config.username,
                    password=self.config.password,
                    start_tls=self.config.use_starttls,
                    timeout=self.config.timeout,
                )
            
            self._stats["emails_sent"] += 1
            self._stats["last_sent"] = datetime.now()
            logger.info(f"Email sent to {', '.join(recipients)}: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            self._stats["emails_failed"] += 1
            return False
    
    async def send_report(
        self,
        to: Union[str, List[str]],
        report_type: Union[ReportType, str],
        data: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Send a formatted report.
        
        Args:
            to: Recipient(s) email address
            report_type: Type of report to send
            data: Optional data to include (uses data provider if not provided)
            
        Returns:
            True if sent successfully
        """
        if isinstance(report_type, str):
            try:
                report_type = ReportType(report_type)
            except ValueError:
                report_type = ReportType.CUSTOM
        
        # Get data from provider if not provided
        if data is None and self._data_provider:
            try:
                data = self._data_provider()
            except Exception as e:
                logger.error(f"Data provider error: {e}")
                data = {}
        
        data = data or {}
        
        # Generate report template
        template = self._generate_report_template(report_type, data)
        
        return await self.send_email(
            to=to,
            subject=template.subject,
            body=template.text_body,
            html_body=template.html_body,
            attachments=template.attachments,
        )
    
    def _generate_report_template(
        self,
        report_type: ReportType,
        data: Dict[str, Any]
    ) -> EmailTemplate:
        """Generate email template based on report type."""
        
        if report_type == ReportType.DAILY_SUMMARY:
            return self._daily_summary_template(data)
        elif report_type == ReportType.WEEKLY_SUMMARY:
            return self._weekly_summary_template(data)
        elif report_type == ReportType.LIVE_CARDS:
            return self._live_cards_template(data)
        elif report_type == ReportType.ERROR_REPORT:
            return self._error_report_template(data)
        else:
            return self._custom_template(data)
    
    def _daily_summary_template(self, data: Dict[str, Any]) -> EmailTemplate:
        """Generate daily summary template."""
        total = data.get("total", 0)
        live = data.get("live", 0)
        dead = data.get("dead", 0)
        errors = data.get("errors", 0)
        live_rate = (live / total * 100) if total > 0 else 0
        
        date_str = datetime.now().strftime("%Y-%m-%d")
        
        subject = f"📊 Card Checker Daily Summary - {date_str}"
        
        text_body = f"""
Card Checker Daily Summary
{date_str}

Results:
- Total Checked: {total}
- Live: {live} ({live_rate:.1f}%)
- Dead: {dead}
- Errors: {errors}

Top Sites:
{self._format_top_sites_text(data.get("top_sites", []))}

This is an automated report from Card Checker.
"""
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #4CAF50; color: white; padding: 20px; text-align: center; }}
        .stats {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 20px 0; }}
        .stat-box {{ flex: 1; min-width: 120px; padding: 15px; border-radius: 8px; text-align: center; }}
        .stat-live {{ background: #d4edda; color: #155724; }}
        .stat-dead {{ background: #f8d7da; color: #721c24; }}
        .stat-total {{ background: #e7e9eb; color: #333; }}
        .stat-number {{ font-size: 24px; font-weight: bold; }}
        .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 Daily Summary</h1>
            <p>{date_str}</p>
        </div>
        
        <div class="stats">
            <div class="stat-box stat-total">
                <div class="stat-number">{total}</div>
                <div>Total Checked</div>
            </div>
            <div class="stat-box stat-live">
                <div class="stat-number">{live}</div>
                <div>Live ({live_rate:.1f}%)</div>
            </div>
            <div class="stat-box stat-dead">
                <div class="stat-number">{dead}</div>
                <div>Dead</div>
            </div>
        </div>
        
        {self._format_top_sites_html(data.get("top_sites", []))}
        
        <div class="footer">
            <p>This is an automated report from Card Checker.</p>
        </div>
    </div>
</body>
</html>
"""
        
        return EmailTemplate(subject=subject, html_body=html_body, text_body=text_body)
    
    def _weekly_summary_template(self, data: Dict[str, Any]) -> EmailTemplate:
        """Generate weekly summary template."""
        today = datetime.now()
        week_start = (today - timedelta(days=7)).strftime("%Y-%m-%d")
        week_end = today.strftime("%Y-%m-%d")
        
        subject = f"📈 Card Checker Weekly Summary - {week_start} to {week_end}"
        
        text_body = f"""
Card Checker Weekly Summary
{week_start} to {week_end}

Weekly Statistics:
- Total Checked: {data.get("total", 0)}
- Live Cards: {data.get("live", 0)}
- Dead Cards: {data.get("dead", 0)}
- Errors: {data.get("errors", 0)}
- Average Success Rate: {data.get("avg_success_rate", 0):.1f}%

Daily Breakdown:
{self._format_daily_breakdown_text(data.get("daily", []))}

This is an automated report from Card Checker.
"""
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #2196F3; color: white; padding: 20px; text-align: center; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background: #f5f5f5; }}
        .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📈 Weekly Summary</h1>
            <p>{week_start} to {week_end}</p>
        </div>
        
        <h2>Statistics</h2>
        <table>
            <tr><td>Total Checked</td><td><strong>{data.get("total", 0)}</strong></td></tr>
            <tr><td>Live Cards</td><td><strong style="color: green;">{data.get("live", 0)}</strong></td></tr>
            <tr><td>Dead Cards</td><td><strong style="color: red;">{data.get("dead", 0)}</strong></td></tr>
            <tr><td>Errors</td><td><strong>{data.get("errors", 0)}</strong></td></tr>
            <tr><td>Avg Success Rate</td><td><strong>{data.get("avg_success_rate", 0):.1f}%</strong></td></tr>
        </table>
        
        <div class="footer">
            <p>This is an automated report from Card Checker.</p>
        </div>
    </div>
</body>
</html>
"""
        
        return EmailTemplate(subject=subject, html_body=html_body, text_body=text_body)
    
    def _live_cards_template(self, data: Dict[str, Any]) -> EmailTemplate:
        """Generate live cards report template."""
        cards = data.get("cards", [])
        count = len(cards)
        
        subject = f"✅ Live Cards Report - {count} cards found"
        
        text_body = f"""
Live Cards Report
Found {count} live cards

Cards:
{self._format_cards_text(cards)}

This is an automated report from Card Checker.
"""
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #4CAF50; color: white; padding: 20px; text-align: center; }}
        .card-list {{ margin: 20px 0; }}
        .card-item {{ background: #f5f5f5; padding: 10px; margin: 5px 0; border-radius: 4px; font-family: monospace; }}
        .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>✅ Live Cards Report</h1>
            <p>Found {count} live cards</p>
        </div>
        
        <div class="card-list">
            {self._format_cards_html(cards)}
        </div>
        
        <div class="footer">
            <p>This is an automated report from Card Checker.</p>
        </div>
    </div>
</body>
</html>
"""
        
        return EmailTemplate(subject=subject, html_body=html_body, text_body=text_body)
    
    def _error_report_template(self, data: Dict[str, Any]) -> EmailTemplate:
        """Generate error report template."""
        errors = data.get("errors", [])
        count = len(errors)
        
        subject = f"⚠️ Card Checker Error Report - {count} errors"
        
        text_body = f"""
Error Report
{count} errors occurred

Errors:
{self._format_errors_text(errors)}

This is an automated report from Card Checker.
"""
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #f44336; color: white; padding: 20px; text-align: center; }}
        .error-item {{ background: #ffebee; padding: 10px; margin: 5px 0; border-left: 4px solid #f44336; }}
        .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>⚠️ Error Report</h1>
            <p>{count} errors occurred</p>
        </div>
        
        {self._format_errors_html(errors)}
        
        <div class="footer">
            <p>This is an automated report from Card Checker.</p>
        </div>
    </div>
</body>
</html>
"""
        
        return EmailTemplate(subject=subject, html_body=html_body, text_body=text_body)
    
    def _custom_template(self, data: Dict[str, Any]) -> EmailTemplate:
        """Generate custom template."""
        subject = data.get("subject", "Card Checker Notification")
        body = data.get("body", "No content provided.")
        
        return EmailTemplate(
            subject=subject,
            text_body=body,
            html_body=f"<html><body><pre>{body}</pre></body></html>"
        )
    
    # Helper methods for formatting
    def _format_top_sites_text(self, sites: List[Dict]) -> str:
        if not sites:
            return "  No data available"
        return "\n".join(f"  - {s['name']}: {s['count']} checks" for s in sites[:5])
    
    def _format_top_sites_html(self, sites: List[Dict]) -> str:
        if not sites:
            return "<p>No site data available</p>"
        items = "".join(f"<li>{s['name']}: {s['count']} checks</li>" for s in sites[:5])
        return f"<h3>Top Sites</h3><ul>{items}</ul>"
    
    def _format_daily_breakdown_text(self, daily: List[Dict]) -> str:
        if not daily:
            return "  No data available"
        return "\n".join(f"  - {d['date']}: {d['total']} checked, {d['live']} live" for d in daily)
    
    def _format_cards_text(self, cards: List[str]) -> str:
        if not cards:
            return "  No cards found"
        return "\n".join(f"  - {self._mask_card(c)}" for c in cards[:50])
    
    def _format_cards_html(self, cards: List[str]) -> str:
        if not cards:
            return "<p>No cards found</p>"
        items = "".join(f'<div class="card-item">{self._mask_card(c)}</div>' for c in cards[:50])
        return items
    
    def _format_errors_text(self, errors: List[Dict]) -> str:
        if not errors:
            return "  No errors"
        return "\n".join(f"  - [{e.get('time', 'N/A')}] {e.get('message', 'Unknown error')}" for e in errors[:20])
    
    def _format_errors_html(self, errors: List[Dict]) -> str:
        if not errors:
            return "<p>No errors to report</p>"
        items = "".join(
            f'<div class="error-item"><strong>{e.get("time", "N/A")}</strong>: {e.get("message", "Unknown error")}</div>'
            for e in errors[:20]
        )
        return items
    
    def _mask_card(self, card: str) -> str:
        """Mask card number for display."""
        if len(card) >= 12:
            return f"{card[:6]}******{card[-4:]}"
        return card[:4] + "****" if len(card) >= 4 else "****"
    
    async def test_connection(self) -> bool:
        """
        Test SMTP connection.
        
        Returns:
            True if connection is successful
        """
        if not self.config:
            logger.error("SMTP not configured")
            return False
        
        try:
            if self.config.use_tls:
                smtp = aiosmtplib.SMTP(
                    hostname=self.config.host,
                    port=self.config.port,
                    use_tls=True,
                    timeout=10,
                )
            else:
                smtp = aiosmtplib.SMTP(
                    hostname=self.config.host,
                    port=self.config.port,
                    start_tls=self.config.use_starttls,
                    timeout=10,
                )
            
            await smtp.connect()
            await smtp.login(self.config.username, self.config.password)
            await smtp.quit()
            
            logger.info("SMTP connection test successful")
            return True
            
        except Exception as e:
            logger.error(f"SMTP connection test failed: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get email sending statistics."""
        return {
            **self._stats,
            "configured": self.config is not None,
        }
