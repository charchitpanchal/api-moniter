"""
Email template renderers for HTML and Plaintext notifications.
Designed with high contrast, responsive inline CSS, and professional branding.
"""

def render_incident_alert_email(
    api_name: str,
    api_url: str,
    severity: str,
    failure_count: int,
    last_error: str | None,
    started_at: str,
    dashboard_url: str = "http://localhost:5173/dashboard",
) -> tuple[str, str]:
    text_content = (
        f"[CRITICAL OUTAGE ALERT] API Outage Detected: {api_name}\n\n"
        f"API Name: {api_name}\n"
        f"Target URL: {api_url}\n"
        f"Severity: {severity}\n"
        f"Consecutive Failures: {failure_count}\n"
        f"Error Details: {last_error or 'Connection timed out / 5xx error'}\n"
        f"Incident Started: {started_at}\n\n"
        f"View active incident and AI root cause analysis:\n"
        f"{dashboard_url}\n\n"
        f"--\nAPI Monitor SaaS Automated Alert System"
    )

    html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Outage Alert: {api_name}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1e293b;">
  <table width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #f8fafc; padding: 32px 16px;">
    <tr>
      <td align="center">
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
          <!-- Header -->
          <tr>
            <td style="padding: 24px; background-color: #ef4444; color: #ffffff;">
              <table width="100%" border="0" cellspacing="0" cellpadding="0">
                <tr>
                  <td>
                    <span style="display: inline-block; padding: 4px 10px; background-color: rgba(255,255,255,0.2); border-radius: 9999px; font-size: 11px; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;">Service Outage</span>
                    <h1 style="margin: 12px 0 4px 0; font-size: 20px; font-weight: 700; color: #ffffff;">Outage Detected: {api_name}</h1>
                    <p style="margin: 0; font-size: 13px; color: #fee2e2;">Target service failed health checks and is unreachable.</p>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Body -->
          <tr>
            <td style="padding: 28px 24px;">
              <table width="100%" border="0" cellspacing="0" cellpadding="0" style="font-size: 14px; line-height: 1.6;">
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b; width: 140px;"><strong>Endpoint:</strong></td>
                  <td style="padding-bottom: 12px; font-family: monospace; color: #0f172a; word-break: break-all;">{api_url}</td>
                </tr>
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b;"><strong>Severity:</strong></td>
                  <td style="padding-bottom: 12px;"><span style="display: inline-block; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 12px; background-color: #fee2e2; color: #991b1b;">{severity}</span></td>
                </tr>
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b;"><strong>Failed Probes:</strong></td>
                  <td style="padding-bottom: 12px; color: #0f172a; font-weight: 600;">{failure_count} consecutive failures</td>
                </tr>
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b;"><strong>Failure Reason:</strong></td>
                  <td style="padding-bottom: 12px; font-family: monospace; font-size: 12px; color: #dc2626; background: #fef2f2; padding: 6px 10px; border-radius: 6px; border: 1px solid #fecaca; word-break: break-all;">{last_error or 'Probe timed out / returned 5xx'}</td>
                </tr>
                <tr>
                  <td style="padding-bottom: 16px; color: #64748b;"><strong>Detected At:</strong></td>
                  <td style="padding-bottom: 16px; color: #0f172a;">{started_at} UTC</td>
                </tr>
              </table>

              <!-- Action button -->
              <div style="margin-top: 24px; text-align: center;">
                <a href="{dashboard_url}" style="display: inline-block; padding: 12px 28px; background-color: #ef4444; color: #ffffff; text-decoration: none; font-weight: 600; font-size: 14px; border-radius: 8px;">View Incident & AI Diagnostics &rarr;</a>
              </div>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding: 20px 24px; background-color: #f8fafc; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; text-align: center;">
              This is an automated notification from your API Monitor SaaS platform.<br/>
              Ensure you white-list this sender to ensure uninterrupted alert delivery.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return text_content, html_content


def render_recovery_email(
    api_name: str,
    api_url: str,
    downtime_seconds: int,
    resolved_at: str,
    dashboard_url: str = "http://localhost:5173/dashboard",
) -> tuple[str, str]:
    text_content = (
        f"[RESOLVED] API Recovery: {api_name} is operational\n\n"
        f"API Name: {api_name}\n"
        f"URL: {api_url}\n"
        f"Status: Healthy (200 OK)\n"
        f"Total Downtime: {downtime_seconds} seconds\n"
        f"Resolved At: {resolved_at}\n\n"
        f"Dashboard: {dashboard_url}\n\n"
        f"--\nAPI Monitor SaaS Automated Alert System"
    )

    html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Service Recovered: {api_name}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1e293b;">
  <table width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #f8fafc; padding: 32px 16px;">
    <tr>
      <td align="center">
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
          <!-- Header -->
          <tr>
            <td style="padding: 24px; background-color: #10b981; color: #ffffff;">
              <span style="display: inline-block; padding: 4px 10px; background-color: rgba(255,255,255,0.2); border-radius: 9999px; font-size: 11px; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;">Incident Resolved</span>
              <h1 style="margin: 12px 0 4px 0; font-size: 20px; font-weight: 700; color: #ffffff;">Service Recovered: {api_name}</h1>
              <p style="margin: 0; font-size: 13px; color: #d1fae5;">Endpoint has resumed returning expected HTTP responses.</p>
            </td>
          </tr>

          <!-- Body -->
          <tr>
            <td style="padding: 28px 24px;">
              <table width="100%" border="0" cellspacing="0" cellpadding="0" style="font-size: 14px; line-height: 1.6;">
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b; width: 140px;"><strong>Endpoint:</strong></td>
                  <td style="padding-bottom: 12px; font-family: monospace; color: #0f172a; word-break: break-all;">{api_url}</td>
                </tr>
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b;"><strong>Current Status:</strong></td>
                  <td style="padding-bottom: 12px;"><span style="display: inline-block; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 12px; background-color: #d1fae5; color: #065f46;">ONLINE / OPERATIONAL</span></td>
                </tr>
                <tr>
                  <td style="padding-bottom: 12px; color: #64748b;"><strong>Total Downtime:</strong></td>
                  <td style="padding-bottom: 12px; color: #0f172a; font-weight: 600;">{downtime_seconds} seconds</td>
                </tr>
                <tr>
                  <td style="padding-bottom: 16px; color: #64748b;"><strong>Resolved At:</strong></td>
                  <td style="padding-bottom: 16px; color: #0f172a;">{resolved_at} UTC</td>
                </tr>
              </table>

              <div style="margin-top: 24px; text-align: center;">
                <a href="{dashboard_url}" style="display: inline-block; padding: 12px 28px; background-color: #10b981; color: #ffffff; text-decoration: none; font-weight: 600; font-size: 14px; border-radius: 8px;">View Telemetry Overview &rarr;</a>
              </div>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding: 20px 24px; background-color: #f8fafc; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; text-align: center;">
              API Monitor SaaS Automated Alert System &bull; All systems monitored 24/7.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return text_content, html_content


def render_test_email(app_name: str, sent_at: str, to_email: str) -> tuple[str, str]:
    text_content = (
        f"API Monitor - Test Email Verification\n\n"
        f"Hi there,\n\n"
        f"This is a test notification from your {app_name} instance to confirm that SMTP email delivery is correctly configured.\n\n"
        f"Recipient: {to_email}\n"
        f"Timestamp: {sent_at} UTC\n"
        f"Status: Delivery Succeeded\n\n"
        f"--\nAPI Monitor SaaS"
    )

    html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>API Monitor - SMTP Test</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1e293b;">
  <table width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #f8fafc; padding: 32px 16px;">
    <tr>
      <td align="center">
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="max-width: 600px; background-color: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
          <!-- Header -->
          <tr>
            <td style="padding: 24px; background-color: #4f46e5; color: #ffffff;">
              <span style="display: inline-block; padding: 4px 10px; background-color: rgba(255,255,255,0.2); border-radius: 9999px; font-size: 11px; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;">Configuration Check</span>
              <h1 style="margin: 12px 0 4px 0; font-size: 20px; font-weight: 700; color: #ffffff;">SMTP Email Delivery Test</h1>
              <p style="margin: 0; font-size: 13px; color: #e0e7ff;">Your notification pipeline is connected and operational.</p>
            </td>
          </tr>

          <!-- Body -->
          <tr>
            <td style="padding: 28px 24px;">
              <p style="margin-top: 0; font-size: 14px; line-height: 1.6; color: #334155;">
                Congratulations! If you are reading this email, your SMTP configuration (host, port, credentials, and TLS handshake) in <strong>{app_name}</strong> is functional.
              </p>

              <div style="background-color: #f1f5f9; border-radius: 8px; padding: 16px; margin: 20px 0; font-size: 13px;">
                <p style="margin: 0 0 8px 0; color: #475569;"><strong>Destination:</strong> {to_email}</p>
                <p style="margin: 0 0 8px 0; color: #475569;"><strong>Dispatched At:</strong> {sent_at} UTC</p>
                <p style="margin: 0; color: #16a34a; font-weight: 600;">&check; TLS Authentication Successful</p>
              </div>

              <p style="font-size: 13px; color: #64748b; line-height: 1.5;">
                You will receive real-time incident warnings and recovery alerts whenever monitored endpoints experience latency spikes or downtime.
              </p>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="padding: 20px 24px; background-color: #f8fafc; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; text-align: center;">
              Sent by API Monitor SaaS &bull; Platform Test Diagnostic
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return text_content, html_content
