#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Dashboard : interface web (résumé, graphiques, historique des runs).
Sert une page avec cartes succès/échec, graphique par jour, tableau des derniers runs.
"""

import csv
import io
import json
from datetime import datetime as _dt
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional
from urllib.parse import parse_qs, urlparse

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_server: Optional[HTTPServer] = None

_METRICS_PATH = _BASE_DIR / "data" / "addon_monitoring_metrics.json"


def _load_metrics() -> dict:
    """Charge les métriques depuis addon_monitoring_metrics.json."""
    data: dict = {"runs": [], "success_count": 0, "failure_count": 0}
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass
    return data


def _filter_runs(
    runs: list,
    profile: Optional[str],
    status: Optional[str],
    period_days: Optional[int],
    url_filter: Optional[str],
) -> list:
    """Filtre les runs selon profil, statut, période et URL."""
    out = list(runs)
    if period_days is not None and period_days > 0:
        try:
            from datetime import timedelta
            cutoff = _dt.now() - timedelta(days=period_days)
            cutoff_ts = cutoff.timestamp()
        except Exception:
            cutoff_ts = 0.0
        def _started_ts(r: dict) -> float:
            s = r.get("started_at") or ""
            if not s:
                return 0.0
            try:
                d = _dt.fromisoformat(s.replace("Z", "+00:00"))
                return d.timestamp()
            except Exception:
                return 0.0
        out = [r for r in out if _started_ts(r) >= cutoff_ts]
    if profile is not None:
        if profile == "__none__":
            out = [r for r in out if (r.get("profile") or "").strip() == ""]
        else:
            out = [r for r in out if (r.get("profile") or "").strip() == profile]
    if status is not None and status != "":
        out = [r for r in out if (r.get("status") or "") == status]
    if url_filter is not None:
        if url_filter == "__none__":
            out = [r for r in out if not ((r.get("urls") or [""])[0] or "").strip()]
        else:
            out = [r for r in out if ((r.get("urls") or [""])[0] or "") == url_filter]
    return out


def _parse_query_params(path: str) -> tuple[str, dict]:
    """Retourne (chemin_sans_query, dict des paramètres)."""
    parsed = urlparse(path)
    path_part = parsed.path or "/"
    params = parse_qs(parsed.query)
    # parse_qs retourne des listes ; on prend la première valeur
    def first(key: str, default: Optional[str] = None) -> Optional[str]:
        if key not in params or not params[key]:
            return default
        val = params[key][0]
        return val.strip() if isinstance(val, str) else str(val).strip()

    profile = first("profile")
    status = first("status")
    period_s = first("period")
    period_days: Optional[int] = None
    if period_s in ("7", "30"):
        period_days = int(period_s)
    url_filter = first("url")
    if url_filter is not None and url_filter == "":
        url_filter = "__none__"
    return path_part, {
        "profile": profile,
        "status": status,
        "period_days": period_days,
        "url": url_filter,
    }

_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Checkout Dashboard</title>
<style>
  * { box-sizing: border-box; }
  body { font-family: system-ui, sans-serif; margin: 1rem 2rem; max-width: 960px; }
  h1 { margin-bottom: 0.5rem; }
  .cards { display: flex; gap: 1rem; margin: 1rem 0; flex-wrap: wrap; }
  .card { padding: 1rem 1.5rem; border-radius: 8px; min-width: 120px; }
  .card.success { background: #d4edda; color: #155724; }
  .card.failure { background: #f8d7da; color: #721c24; }
  .card.running { background: #fff3cd; color: #856404; }
  .card .value { font-size: 1.8rem; font-weight: bold; }
  .card .label { font-size: 0.9rem; opacity: 0.9; }
  .section { margin: 2rem 0; }
  .section h2 { font-size: 1.1rem; margin-bottom: 0.5rem; }
  .chart { display: flex; align-items: flex-end; gap: 4px; height: 120px; margin-top: 0.5rem; }
  .chart-day { flex: 1; display: flex; flex-direction: column; align-items: center; min-width: 0; }
  .chart-bars { display: flex; gap: 2px; align-items: flex-end; height: 100px; }
  .chart-bar { width: 12px; min-height: 4px; border-radius: 2px 2px 0 0; }
  .chart-bar.s { background: #28a745; }
  .chart-bar.f { background: #dc3545; }
  .chart-day span { font-size: 0.7rem; margin-top: 4px; color: #666; }
  table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
  th, td { padding: 0.4rem 0.6rem; text-align: left; border-bottom: 1px solid #eee; }
  th { color: #666; font-weight: 600; }
  .status { padding: 2px 6px; border-radius: 4px; font-size: 0.8rem; }
  .status.success { background: #d4edda; }
  .status.failure { background: #f8d7da; }
  .status.running { background: #fff3cd; }
  .status.finished { background: #e2e3e5; }
  .muted { color: #999; font-size: 0.85rem; }
  .error { color: #dc3545; }
  .filters { margin: 0.5rem 0 1rem; display: flex; align-items: center; gap: 0.5rem; }
  .filters select { padding: 0.3rem 0.6rem; font-size: 0.9rem; min-width: 160px; }
  .refresh-row { margin: 0.5rem 0; display: flex; align-items: center; gap: 0.75rem; }
  .refresh-row button { padding: 0.3rem 0.6rem; font-size: 0.9rem; cursor: pointer; }
  .refresh-row label { display: flex; align-items: center; gap: 0.3rem; cursor: pointer; font-size: 0.9rem; }
</style>
</head>
<body>
<h1 data-i18n="title">Checkout Dashboard</h1>
<p class="muted"><span data-i18n="metrics_line">Métriques addon-monitoring</span> · <a href="/api/status">/api/status</a> (JSON) · <a id="export-csv" href="/api/export/csv" data-i18n="download_csv">Télécharger CSV</a> · <a id="export-json" href="/api/export/json" data-i18n="download_json">Télécharger JSON</a></p>
<p class="muted" id="last-update-line"><span data-i18n="last_update">Dernière mise à jour :</span> <span id="last-update">-</span></p>
<div class="refresh-row">
  <button type="button" id="refresh-btn" data-i18n="refresh_btn">Rafraîchir</button>
  <label><input type="checkbox" id="auto-refresh" /> <span data-i18n="auto_refresh">Rafraîchir auto (30 s)</span></label>
</div>

<div class="filters">
  <label for="filter-profile" data-i18n="filter_profile">Profil :</label>
  <select id="filter-profile">
    <option value="" data-i18n="all">Tous</option>
  </select>
  <label for="filter-status" data-i18n="filter_status">Statut :</label>
  <select id="filter-status">
    <option value="" data-i18n="all">Tous</option>
    <option value="success" data-i18n="success">Succès</option>
    <option value="failure" data-i18n="failure">Échec</option>
    <option value="running" data-i18n="running">En cours</option>
  </select>
  <label for="filter-period" data-i18n="filter_period">Période :</label>
  <select id="filter-period">
    <option value="" data-i18n="period_all">Tous</option>
    <option value="7" data-i18n="period_7d">7 derniers jours</option>
    <option value="30" data-i18n="period_30d">30 derniers jours</option>
  </select>
  <label for="filter-url" data-i18n="filter_url">Site / URL :</label>
  <select id="filter-url">
    <option value="" data-i18n="all">Tous</option>
  </select>
  <span class="muted" id="total-runs-line"><span data-i18n="total_label">Total :</span> <span id="total-runs-count">-</span> <span data-i18n="runs_count">run(s)</span></span>
</div>

<div class="cards">
  <div class="card success"><div class="value" id="cnt-success">-</div><div class="label" data-i18n="success">Succès</div></div>
  <div class="card failure"><div class="value" id="cnt-failure">-</div><div class="label" data-i18n="failures">Échecs</div></div>
  <div class="card running"><div class="value" id="cnt-running">-</div><div class="label" data-i18n="running">En cours</div></div>
</div>

<div class="section">
  <h2 data-i18n="activity_7d">Activité (7 derniers jours)</h2>
  <div class="chart" id="chart"></div>
</div>

<div class="section">
  <h2 data-i18n="last_runs_30">Derniers runs (30)</h2>
  <table><thead><tr><th data-i18n="th_profile">Profil</th><th data-i18n="th_url">URL</th><th data-i18n="th_start">Début</th><th data-i18n="th_status">Statut</th><th data-i18n="th_duration">Durée</th></tr></thead>
  <tbody id="runs"></tbody></table>
</div>

<script>
(function() {
  var params = new URLSearchParams(window.location.search);
  var locale = (params.get('locale') || 'fr').toLowerCase();
  if (locale !== 'en') locale = 'fr';
  var t = {
    fr: { title: 'Checkout Dashboard', metrics_line: 'Métriques addon-monitoring', download_csv: 'Télécharger CSV', download_json: 'Télécharger JSON', last_update: 'Dernière mise à jour :', refresh_btn: 'Rafraîchir', auto_refresh: 'Rafraîchir auto (30 s)', filter_profile: 'Profil :', filter_status: 'Statut :', filter_period: 'Période :', filter_url: 'Site / URL :', period_all: 'Tous', period_7d: '7 derniers jours', period_30d: '30 derniers jours', total_label: 'Total :', runs_count: 'run(s)', all: 'Tous', success: 'Succès', failures: 'Échecs', failure: 'Échec', running: 'En cours', activity_7d: 'Activité (7 derniers jours)', last_runs_30: 'Derniers runs (30)', th_profile: 'Profil', th_url: 'URL', th_start: 'Début', th_status: 'Statut', th_duration: 'Durée', no_runs: 'Aucun run', no_profile: '(sans profil)', no_url: '(sans URL)', error: 'Erreur : ' },
    en: { title: 'Checkout Dashboard', metrics_line: 'addon-monitoring metrics', download_csv: 'Download CSV', download_json: 'Download JSON', last_update: 'Last update:', refresh_btn: 'Refresh', auto_refresh: 'Auto refresh (30 s)', filter_profile: 'Profile:', filter_status: 'Status:', filter_period: 'Period:', filter_url: 'Site / URL:', period_all: 'All', period_7d: 'Last 7 days', period_30d: 'Last 30 days', total_label: 'Total:', runs_count: 'run(s)', all: 'All', success: 'Success', failures: 'Failures', failure: 'Failure', running: 'Running', activity_7d: 'Activity (last 7 days)', last_runs_30: 'Last runs (30)', th_profile: 'Profile', th_url: 'URL', th_start: 'Start', th_status: 'Status', th_duration: 'Duration', no_runs: 'No runs', no_profile: '(no profile)', no_url: '(no URL)', error: 'Error: ' }
  };
  window.dashboardLocale = locale;
  window.dashboardI18n = t[locale];
  if (t[locale].title) document.title = t[locale].title;
  document.querySelectorAll('[data-i18n]').forEach(function(el) { var k = el.getAttribute('data-i18n'); if (t[locale][k]) el.textContent = t[locale][k]; });
  var refreshBtn = document.getElementById('refresh-btn');
  if (refreshBtn && t[locale].refresh_btn) refreshBtn.setAttribute('aria-label', t[locale].refresh_btn);
  var fp = document.getElementById('filter-profile');
  if (fp && t[locale].filter_profile) fp.setAttribute('aria-label', t[locale].filter_profile);
  var fs = document.getElementById('filter-status');
  if (fs && t[locale].filter_status) fs.setAttribute('aria-label', t[locale].filter_status);
  var fperiod = document.getElementById('filter-period');
  if (fperiod && t[locale].filter_period) fperiod.setAttribute('aria-label', t[locale].filter_period);
  var furl = document.getElementById('filter-url');
  if (furl && t[locale].filter_url) furl.setAttribute('aria-label', t[locale].filter_url);
  var autoCb = document.getElementById('auto-refresh');
  if (autoCb && t[locale].auto_refresh) autoCb.setAttribute('aria-label', t[locale].auto_refresh);
})();
</script>
<script>
(function() {
  var allRuns = [];

  function fmtDate(iso) {
    if (!iso) return '-';
    var d = new Date(iso);
    return d.toLocaleDateString() + ' ' + d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
  }
  function shortUrl(u) {
    if (!u || !u[0]) return '-';
    var s = u[0];
    return s.length > 50 ? s.slice(0, 47) + '...' : s;
  }
  function duration(start, end) {
    if (!start || !end) return '-';
    var a = new Date(start).getTime(), b = new Date(end).getTime();
    var sec = Math.round((b - a) / 1000);
    if (sec < 60) return sec + ' s';
    return Math.floor(sec / 60) + ' min ' + (sec % 60) + ' s';
  }

  function buildExportQuery() {
    var profile = (document.getElementById('filter-profile').value || '').trim();
    var status = (document.getElementById('filter-status').value || '').trim();
    var period = (document.getElementById('filter-period').value || '').trim();
    var urlFilter = (document.getElementById('filter-url').value || '').trim();
    var q = [];
    if (profile) q.push('profile=' + encodeURIComponent(profile));
    if (status) q.push('status=' + encodeURIComponent(status));
    if (period) q.push('period=' + encodeURIComponent(period));
    if (urlFilter) q.push('url=' + encodeURIComponent(urlFilter));
    return q.length ? '?' + q.join('&') : '';
  }
  function updateExportLinks() {
    var q = buildExportQuery();
    var csvEl = document.getElementById('export-csv');
    var jsonEl = document.getElementById('export-json');
    if (csvEl) csvEl.href = '/api/export/csv' + q;
    if (jsonEl) jsonEl.href = '/api/export/json' + q;
  }
  function applyFilter() {
    var profile = (document.getElementById('filter-profile').value || '').trim();
    var status = (document.getElementById('filter-status').value || '').trim();
    var period = (document.getElementById('filter-period').value || '').trim();
    var runs = allRuns.slice();
    if (period === '7' || period === '30') {
      var days = parseInt(period, 10);
      var cutoff = new Date();
      cutoff.setDate(cutoff.getDate() - days);
      var cutoffMs = cutoff.getTime();
      runs = runs.filter(function(r) {
        var started = r.started_at || '';
        if (!started) return false;
        var t = new Date(started).getTime();
        return t >= cutoffMs;
      });
    }
    if (profile) {
      if (profile === '__none__') runs = runs.filter(function(r) { return (r.profile || '').trim() === ''; });
      else runs = runs.filter(function(r) { return (r.profile || '').trim() === profile; });
    }
    if (status) runs = runs.filter(function(r) { return (r.status || '') === status; });
    var urlFilter = (document.getElementById('filter-url').value || '').trim();
    if (urlFilter) {
      if (urlFilter === '__none__') runs = runs.filter(function(r) { var u = (r.urls || [])[0]; return !u || (u + '').trim() === ''; });
      else runs = runs.filter(function(r) { return ((r.urls || [])[0] || '') === urlFilter; });
    }
    var successCount = runs.filter(function(r) { return r.status === 'success'; }).length;
    var failureCount = runs.filter(function(r) { return r.status === 'failure'; }).length;
    var runningCount = runs.filter(function(r) { return r.status === 'running'; }).length;

    document.getElementById('cnt-success').textContent = successCount;
    document.getElementById('cnt-failure').textContent = failureCount;
    document.getElementById('cnt-running').textContent = runningCount;
    var totalEl = document.getElementById('total-runs-count');
    if (totalEl) totalEl.textContent = runs.length;
    updateExportLinks();

    var now = new Date();
    var dayKeys = [];
    for (var i = 0; i < 7; i++) {
      var d = new Date(now);
      d.setDate(d.getDate() - (6 - i));
      dayKeys.push(d.toISOString().slice(0, 10));
    }
    var byDay = {};
    dayKeys.forEach(function(k) { byDay[k] = { date: k, success: 0, failure: 0 }; });
    runs.forEach(function(r) {
      var day = (r.started_at || '').slice(0, 10);
      if (byDay[day] !== undefined) {
        if (r.status === 'success') byDay[day].success++;
        else if (r.status === 'failure') byDay[day].failure++;
      }
    });
    var maxVal = 1;
    dayKeys.forEach(function(k) { var o = byDay[k]; maxVal = Math.max(maxVal, o.success + o.failure); });
    var chartHtml = '';
    dayKeys.forEach(function(k) {
      var o = byDay[k];
      var label = k.slice(5);
      var sh = maxVal ? (100 * o.success / maxVal) : 0;
      var fh = maxVal ? (100 * o.failure / maxVal) : 0;
      chartHtml += '<div class="chart-day"><div class="chart-bars"><div class="chart-bar s" style="height:' + sh + 'px"></div><div class="chart-bar f" style="height:' + fh + 'px"></div></div><span>' + label + '</span></div>';
    });
    document.getElementById('chart').innerHTML = chartHtml;

    var last = runs.slice(-30).reverse();
    var tbody = '';
    last.forEach(function(r) {
      var statusClass = r.status || 'finished';
      tbody += '<tr><td>' + (r.profile || '-') + '</td><td class="muted">' + shortUrl(r.urls) + '</td><td>' + fmtDate(r.started_at) + '</td><td><span class="status ' + statusClass + '">' + (r.status || '?') + '</span></td><td>' + duration(r.started_at, r.finished_at) + '</td></tr>';
    });
    var noRuns = (window.dashboardI18n && window.dashboardI18n.no_runs) ? window.dashboardI18n.no_runs : 'Aucun run';
    document.getElementById('runs').innerHTML = tbody || '<tr><td colspan="5" class="muted">' + noRuns + '</td></tr>';
  }

  function buildProfileOptions() {
    var sel = document.getElementById('filter-profile');
    var curProfile = sel.value;
    var profiles = [];
    var seen = {};
    allRuns.forEach(function(r) {
      var raw = (r.profile || '').trim();
      var p = raw === '' ? '\x00none' : raw;
      if (!seen[p]) { seen[p] = true; profiles.push(p); }
    });
    profiles.sort();
    var noProfile = (window.dashboardI18n && window.dashboardI18n.no_profile) ? window.dashboardI18n.no_profile : '(sans profil)';
    var allLabel = (window.dashboardI18n && window.dashboardI18n.all) ? window.dashboardI18n.all : 'Tous';
    sel.innerHTML = '<option value="" data-i18n="all">' + allLabel + '</option>';
    profiles.forEach(function(p) {
      var opt = document.createElement('option');
      opt.value = p === '\x00none' ? '__none__' : p;
      opt.textContent = p === '\x00none' ? noProfile : p;
      sel.appendChild(opt);
    });
    if (curProfile && Array.prototype.slice.call(sel.options).some(function(o) { return o.value === curProfile; })) sel.value = curProfile;
  }

  function buildUrlOptions() {
    var sel = document.getElementById('filter-url');
    var curUrl = sel.value;
    var urls = [];
    var seen = {};
    allRuns.forEach(function(r) {
      var u = ((r.urls || [])[0] || '').trim();
      var key = u === '' ? '\x00none' : u;
      if (!seen[key]) { seen[key] = true; urls.push(key); }
    });
    urls.sort();
    var noUrl = (window.dashboardI18n && window.dashboardI18n.no_url) ? window.dashboardI18n.no_url : '(sans URL)';
    var allLabel = (window.dashboardI18n && window.dashboardI18n.all) ? window.dashboardI18n.all : 'Tous';
    sel.innerHTML = '<option value="" data-i18n="all">' + allLabel + '</option>';
    urls.forEach(function(u) {
      var opt = document.createElement('option');
      opt.value = u === '\x00none' ? '__none__' : u;
      opt.textContent = u === '\x00none' ? noUrl : (u.length > 50 ? u.slice(0, 47) + '...' : u);
      sel.appendChild(opt);
    });
    if (curUrl && Array.prototype.slice.call(sel.options).some(function(o) { return o.value === curUrl; })) sel.value = curUrl;
  }

  function applyParamsToFilters() {
    var params = new URLSearchParams(window.location.search);
    var profile = params.get('profile');
    if (profile !== null && profile !== '') {
      var sel = document.getElementById('filter-profile');
      if (sel && Array.prototype.slice.call(sel.options).some(function(o) { return o.value === profile; })) sel.value = profile;
    } else if (params.get('profile') === '' || params.has('profile')) {
      var selP = document.getElementById('filter-profile');
      if (selP && Array.prototype.slice.call(selP.options).some(function(o) { return o.value === '__none__'; })) selP.value = '__none__';
    }
    var status = params.get('status');
    if (status !== null && status !== '') {
      var selS = document.getElementById('filter-status');
      if (selS && Array.prototype.slice.call(selS.options).some(function(o) { return o.value === status; })) selS.value = status;
    }
    var period = params.get('period');
    if (period !== null && period !== '') {
      var selPer = document.getElementById('filter-period');
      if (selPer && (period === '7' || period === '30')) selPer.value = period;
    }
    var url = params.get('url');
    if (url !== null && url !== '') {
      var selU = document.getElementById('filter-url');
      if (selU) {
        var decoded = decodeURIComponent(url);
        if (Array.prototype.slice.call(selU.options).some(function(o) { return o.value === decoded; })) selU.value = decoded;
      }
    } else if (params.get('url') === '' || params.has('url')) {
      var selU2 = document.getElementById('filter-url');
      if (selU2 && Array.prototype.slice.call(selU2.options).some(function(o) { return o.value === '__none__'; })) selU2.value = '__none__';
    }
  }

  function loadData() {
    fetch('/api/status').then(function(r) { return r.json(); }).then(function(d) {
      allRuns = d.runs || [];
      buildProfileOptions();
      buildUrlOptions();
      if (!window._dashboardParamsApplied) { applyParamsToFilters(); window._dashboardParamsApplied = true; }
      applyFilter();
      updateExportLinks();
      var el = document.getElementById('last-update');
      if (el) el.textContent = new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', second:'2-digit'});
    }).catch(function(e) {
      var errLabel = (window.dashboardI18n && window.dashboardI18n.error) ? window.dashboardI18n.error : 'Erreur : ';
      document.getElementById('runs').innerHTML = '<tr><td colspan="5" class="error">' + errLabel + e.message + '</td></tr>';
    });
  }

  document.getElementById('refresh-btn').addEventListener('click', loadData);
  var autoRefreshEl = document.getElementById('auto-refresh');
  autoRefreshEl.addEventListener('change', function() {
    if (window._refreshInterval) clearInterval(window._refreshInterval);
    window._refreshInterval = null;
    if (autoRefreshEl.checked) window._refreshInterval = setInterval(loadData, 30000);
  });

  document.getElementById('filter-profile').addEventListener('change', applyFilter);
  document.getElementById('filter-status').addEventListener('change', applyFilter);
  document.getElementById('filter-period').addEventListener('change', applyFilter);
  document.getElementById('filter-url').addEventListener('change', applyFilter);
  loadData();
})();
</script>
</body></html>
"""


def _send_cors_headers(handler: BaseHTTPRequestHandler) -> None:
    """En-têtes CORS pour appels depuis un autre domaine."""
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_OPTIONS(self):
        """Réponse CORS preflight."""
        path_part, _ = _parse_query_params(self.path)
        if path_part in ("/", "/index.html", "/api/health", "/api/status", "/api/export/csv", "/api/export/json"):
            self.send_response(204)
            _send_cors_headers(self)
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        path_part, qparams = _parse_query_params(self.path)
        if path_part == "/" or path_part == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(_HTML.encode("utf-8"))
        elif path_part == "/api/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(
                json.dumps({"status": "ok", "service": "addon-dashboard"}, ensure_ascii=False).encode("utf-8")
            )
        elif path_part == "/api/status":
            data = _load_metrics()
            runs = data.get("runs", [])
            runs = _filter_runs(
                runs,
                qparams.get("profile"),
                qparams.get("status"),
                qparams.get("period_days"),
                qparams.get("url"),
            )
            out = {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
            }
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(json.dumps(out, ensure_ascii=False, indent=2).encode("utf-8"))
        elif path_part == "/api/export/csv":
            data = _load_metrics()
            runs = data.get("runs", [])
            runs = _filter_runs(
                runs,
                qparams.get("profile"),
                qparams.get("status"),
                qparams.get("period_days"),
                qparams.get("url"),
            )
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["profile", "url", "started_at", "status", "finished_at", "duration_sec"])
            for r in runs:
                url = (r.get("urls") or [""])[0] if r.get("urls") else ""
                started = r.get("started_at") or ""
                finished = r.get("finished_at") or ""
                dur = ""
                if started and finished:
                    try:
                        a = _dt.fromisoformat(started.replace("Z", "+00:00"))
                        b = _dt.fromisoformat(finished.replace("Z", "+00:00"))
                        dur = str(int((b - a).total_seconds()))
                    except Exception:
                        pass
                writer.writerow([
                    r.get("profile") or "",
                    url,
                    started,
                    r.get("status") or "",
                    finished,
                    dur,
                ])
            csv_content = buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="dashboard_metrics.csv"')
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(csv_content.encode("utf-8-sig"))
        elif path_part == "/api/export/json":
            data = _load_metrics()
            runs = data.get("runs", [])
            runs = _filter_runs(
                runs,
                qparams.get("profile"),
                qparams.get("status"),
                qparams.get("period_days"),
                qparams.get("url"),
            )
            out = {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
            }
            json_content = json.dumps(out, ensure_ascii=False, indent=2)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="dashboard_metrics.json"')
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(json_content.encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()


def run_dashboard_server(host: str = "127.0.0.1", port: int = 8766):
    """Lance le serveur dashboard (page + /api/status, /api/export/csv, /api/export/json)."""
    global _server
    _server = HTTPServer((host, port), _Handler)
    _server.serve_forever()


def stop_dashboard_server() -> None:
    """Arrête le serveur dashboard proprement (shutdown + server_close)."""
    global _server
    if _server is not None:
        _server.shutdown()
        _server.server_close()
        _server = None


def register(register_hook):
    """Enregistrement add-on ; le serveur est démarré via scripts/run_dashboard.py ou Launcher [11]."""
    pass
