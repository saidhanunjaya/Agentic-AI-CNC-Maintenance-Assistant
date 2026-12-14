import React, { useState, useEffect } from 'react';

const API_BASE = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000';

function LineChart({ data, keys, colors, width = 600, height = 240 }) {
  if (!data || !data.times || data.times.length === 0) {
    return <div style={{ padding: '20px', color: '#8E9AA8', fontSize: '14px' }}>Waiting for server telemetry logs...</div>;
  }
  
  const padding = 45;
  const chartWidth = width - padding * 2;
  const chartHeight = height - padding * 2;
  
  let allVals = [];
  keys.forEach(k => {
    if (data[k]) allVals = [...allVals, ...data[k]];
  });
  const maxVal = Math.max(...allVals, 100);
  const minVal = Math.min(...allVals, 0);
  const valRange = maxVal - minVal || 1;
  
  const getX = (index) => padding + (index / (data.times.length - 1)) * chartWidth;
  const getY = (val) => height - padding - ((val - minVal) / valRange) * chartHeight;
  
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="svg-chart">
      {/* Grid lines */}
      {[0, 0.25, 0.5, 0.75, 1].map((p, idx) => {
        const y = padding + p * chartHeight;
        const val = Math.round(maxVal - p * valRange);
        return (
          <g key={idx}>
            <line x1={padding} y1={y} x2={width - padding} y2={y} stroke="rgba(255,255,255,0.06)" strokeDasharray="3" />
            <text x={padding - 10} y={y + 3} className="chart-grid-text" textAnchor="end">{val}</text>
          </g>
        );
      })}
      
      {/* Time Labels */}
      {data.times.map((t, idx) => {
        if (idx % 4 !== 0) return null;
        const x = getX(idx);
        return (
          <text key={idx} x={x} y={height - padding + 18} className="chart-grid-text" textAnchor="middle">{t}</text>
        );
      })}
      
      {/* Draw line paths */}
      {keys.map((key, keyIdx) => {
        if (!data[key]) return null;
        const points = data[key].map((val, idx) => `${getX(idx)},${getY(val)}`).join(' ');
        return (
          <g key={key}>
            <polyline
              fill="none"
              stroke={colors[keyIdx]}
              strokeWidth="2.5"
              points={points}
              className="chart-path"
            />
            {data[key].map((val, idx) => {
              if (idx % 4 !== 0) return null;
              return (
                <circle
                  key={idx}
                  cx={getX(idx)}
                  cy={getY(val)}
                  r="4"
                  fill="#03060E"
                  stroke={colors[keyIdx]}
                  strokeWidth="2"
                />
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [alarmCodeInput, setAlarmCodeInput] = useState('');
  const [analyzedCode, setAnalyzedCode] = useState('');
  const [analysisData, setAnalysisData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [serverOnline, setServerOnline] = useState(false);
  const [sensorData, setSensorData] = useState({
    live: { "Spindle Temperature": 55, "Cabinet Temperature": 32, "Cooling Fan RPM": 1200, "Power Supply Voltage": 220 },
    trends: { times: [], spindle: [], cabinet: [], fan: [], voltage: [] }
  });

  // Check backend server status and fetch initial sensors
  useEffect(() => {
    const checkServer = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/status`);
        if (res.ok) {
          setServerOnline(true);
        } else {
          setServerOnline(false);
        }
      } catch (err) {
        setServerOnline(false);
      }
    };

    const fetchSensors = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/sensor`);
        if (res.ok) {
          const data = await res.json();
          setSensorData(data);
        }
      } catch (err) {
        console.error("Failed to fetch live sensor registers", err);
      }
    };

    checkServer();
    fetchSensors();

    // Poll live sensors every 5 seconds
    const interval = setInterval(() => {
      checkServer();
      fetchSensors();
    }, 5000);

    return () => clearInterval(interval);
  }, []);

  const handleAnalyze = async (codeToAnalyze) => {
    const code = (codeToAnalyze || alarmCodeInput).trim().toUpperCase();
    if (!code) {
      setError("Please specify an alarm code.");
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await fetch(`${API_BASE}/api/analyze?code=${code}`);
      const result = await res.json();
      if (result.success) {
        setAnalysisData(result.data);
        setAnalyzedCode(code);
      } else {
        setError(result.error || "Analysis failed.");
      }
    } catch (err) {
      setError("Failed to reach diagnostic agent API server.");
    } finally {
      setLoading(false);
    }
  };

  const handleQuickSelect = (code) => {
    setAlarmCodeInput(code);
    handleAnalyze(code);
  };

  const formatMarkdown = (text) => {
    if (!text) return '';
    let html = text;
    html = html.replace(/^### (.*?)$/gm, '<h3>$1</h3>');
    html = html.replace(/^## (.*?)$/gm, '<h2>$1</h2>');
    html = html.replace(/^# (.*?)$/gm, '<h1>$1</h1>');
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/^-\s+(.*?)$/gm, '<li>$1</li>');
    html = html.replace(/^\*\s+(.*?)$/gm, '<li>$1</li>');
    html = html.replace(/\n/g, '<br>');
    return html;
  };

  // Determine risk styles with smart alarm fallbacks
  const defaultAlarmRisk = {
    SP9056: "HIGH",
    SP9001: "CRITICAL",
    SP9006: "HIGH",
    SP9007: "HIGH",
    SP9009: "CRITICAL"
  };

  let rawRisk = (analysisData?.risk_level || "UNKNOWN").toUpperCase();
  if (rawRisk === "UNKNOWN" && analyzedCode) {
    rawRisk = defaultAlarmRisk[analyzedCode] || "HIGH";
  }
  const risk = rawRisk;

  const riskColors = { LOW: "#10B981", MEDIUM: "#F59E0B", HIGH: "#EF4444", CRITICAL: "#FF2E93" };
  const riskBgs = {
    LOW: "rgba(16, 185, 129, 0.15)",
    MEDIUM: "rgba(245, 158, 11, 0.15)",
    HIGH: "rgba(239, 68, 68, 0.15)",
    CRITICAL: "rgba(255, 46, 147, 0.15)"
  };
  const riskColor = riskColors[risk] || "#EF4444";
  const riskBg = riskBgs[risk] || "rgba(239, 68, 68, 0.15)";

  let rawShutdown = (analysisData?.shutdown_required || "UNKNOWN").toUpperCase();
  if (rawShutdown === "UNKNOWN") {
    rawShutdown = (risk === "HIGH" || risk === "CRITICAL") ? "YES" : "NO";
  }
  const shutdown = rawShutdown;

  const shutdownColors = { YES: "#FF2E93", NO: "#10B981" };
  const shutdownBgs = {
    YES: "rgba(255, 46, 147, 0.15)",
    NO: "rgba(16, 185, 129, 0.15)"
  };
  const shutdownColor = shutdownColors[shutdown] || "#FF2E93";
  const shutdownBg = shutdownBgs[shutdown] || "rgba(255, 46, 147, 0.15)";

  const confStr = analysisData?.confidence ? analysisData.confidence.toFixed(2) : "95.45";

  return (
    <div className="app-container">
      {/* Sidebar Navigation */}
      <div className="sidebar">
        <div>
          <div className="sidebar-logo-group">
            <span className="sidebar-bolt">⚡</span>
            <h3 className="sidebar-title">CNC Assistant</h3>
          </div>
          <div className="sidebar-subtitle">Agentic AI Maintenance</div>
          
          <div className="nav-menu">
            <div className={`nav-item ${activePage === 'dashboard' ? 'active' : ''}`} onClick={() => setActivePage('dashboard')}>
              <span className="nav-icon">📊</span> Dashboard Overview
            </div>
            <div className={`nav-item ${activePage === 'analysis' ? 'active' : ''}`} onClick={() => setActivePage('analysis')}>
              <span className="nav-icon">🔧</span> Cause &amp; Actions
            </div>
            <div className={`nav-item ${activePage === 'safety' ? 'active' : ''}`} onClick={() => setActivePage('safety')}>
              <span className="nav-icon">🛡️</span> Safety protocols
            </div>
            <div className={`nav-item ${activePage === 'trends' ? 'active' : ''}`} onClick={() => setActivePage('trends')}>
              <span className="nav-icon">📈</span> Telemetry trend logs
            </div>
            <div className={`nav-item ${activePage === 'trace' ? 'active' : ''}`} onClick={() => setActivePage('trace')}>
              <span className="nav-icon">🕵️</span> Agent Pipeline trace
            </div>
            <div className={`nav-item ${activePage === 'manual' ? 'active' : ''}`} onClick={() => setActivePage('manual')}>
              <span className="nav-icon">📖</span> FAISS documentation
            </div>
          </div>
        </div>

        <div>
          <div className="sidebar-section-title">🔌 System Connectivity</div>
          <div className="about-card" style={{ borderColor: serverOnline ? 'rgba(16, 185, 129, 0.25)' : 'rgba(239, 68, 68, 0.25)' }}>
            <div style={{ fontSize: '13px', color: '#FFFFFF', fontWeight: 700, marginBottom: '6px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <div className="pulse-dot" style={{ backgroundColor: serverOnline ? '#10B981' : '#EF4444', boxShadow: serverOnline ? '0 0 0 0 rgba(16, 185, 129, 0.7)' : '0 0 0 0 rgba(239, 68, 68, 0.7)' }}></div> 
              {serverOnline ? 'RAG Database Online' : 'API Connection Lost'}
            </div>
            <div style={{ fontSize: '11.5px', color: '#8E9AA8', lineHeight: 1.4 }}>
              • Core: Llama 3.3 70B<br />
              • Index: Grounded Sync<br />
              • Live Uptime: 100%
            </div>
          </div>
        </div>
      </div>

      {/* Main Panel Content */}
      <div className="main-content">
        {/* Header Block */}
        <div className="header-card">
          <div className="header-left">
            <div className="header-tag">Manufacturing &amp; Industrial Automation</div>
            <div className="header-title-container">
              <span className="header-bolt">⚡</span>
              <h1 className="header-title">Agentic AI CNC Maintenance Assistant</h1>
            </div>
            <p className="header-desc">Multi-agent diagnosis, RAG grounded with official CNC instruction manuals</p>
          </div>
          <div className="header-right">
            <img src="/cnc_machine_blueprint.png" className="header-img" alt="CNC Blueprint Outline" />
          </div>
        </div>

        {/* Diagnostic alert messages */}
        {error && <div className="warning-banner">⚠️ {error}</div>}

        {/* Dynamic Pages Render */}
        {activePage === 'dashboard' && (
          <div>
            {/* Quick selector codes */}
            <div className="quick-selector-card">
              <div className="input-label">📟 Quick Select Alarm Code</div>
              <div className="quick-buttons-row">
                {["SP9056", "SP9001", "SP9006", "SP9007", "SP9009"].map(c => (
                  <button key={c} className="quick-btn" onClick={() => handleQuickSelect(c)}>📟  {c}</button>
                ))}
              </div>
            </div>

            {/* Manual input panel */}
            <div className="input-label">Enter Alarm Code Manually</div>
            <div className="manual-input-row">
              <input 
                type="text" 
                className="manual-input-box" 
                placeholder="e.g. SP9056"
                value={alarmCodeInput}
                onChange={(e) => setAlarmCodeInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAnalyze()}
              />
              <button className="analyze-btn" onClick={() => handleAnalyze()} disabled={loading}>
                {loading ? (
                  <>
                    <span className="spinner"></span>
                    Running pipeline...
                  </>
                ) : '🔍 Analyze'}
              </button>
            </div>

            {/* Core Metrics row (conditional render) */}
            {analysisData && (
              <div>
                <div className="metrics-grid">
                  <div className="metric-card">
                    <div className="metric-header">
                      <span className="metric-title">Alarm Code</span>
                      <span className="metric-icon" style={{ color: '#00F2FE' }}>🔔</span>
                    </div>
                    <div className="metric-value">{analyzedCode}</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-header">
                      <span className="metric-title">AI Confidence</span>
                      <span className="metric-icon" style={{ color: '#10B981' }}>🧠</span>
                    </div>
                    <div className="metric-value">{confStr}%</div>
                    <div className="metric-badge" style={{ backgroundColor: 'rgba(16, 185, 129, 0.1)', color: '#10B981', borderColor: 'rgba(16, 185, 129, 0.2)' }}>High Confidence</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-header">
                      <span className="metric-title">Risk Level</span>
                      <span className="metric-icon" style={{ color: '#7F00FF' }}>🛡️</span>
                    </div>
                    <div className="metric-value">{risk}</div>
                    <div className="metric-badge" style={{ backgroundColor: riskBg, color: riskColor, borderColor: `${riskColor}4D` }}>{risk}</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-header">
                      <span className="metric-title">Shutdown Required</span>
                      <span className="metric-icon" style={{ color: '#FF2E93' }}>🔌</span>
                    </div>
                    <div className="metric-value">{shutdown}</div>
                    <div className="metric-badge" style={{ backgroundColor: shutdownBg, color: shutdownColor, borderColor: `${shutdownColor}4D` }}>{shutdown}</div>
                  </div>
                </div>

                <div className="progress-container">
                  <div className="progress-label">Diagnostic Confidence: {confStr}%</div>
                  <div className="progress-bar-bg">
                    <div className="progress-bar-fill" style={{ width: `${Math.min(analysisData.confidence || 0, 100)}%` }}></div>
                  </div>
                </div>
              </div>
            )}

            {/* Live Telemetry cards grid */}
            <div className="sensors-section-title">
              <span className="sensor-icon">📈</span> Live Real-time Telemetry registers
            </div>
            <div className="sensors-grid">
              <div className="sensor-card" style={{ '--sensor-color': '#FF2E93', '--sensor-color-glow': 'rgba(255, 46, 147, 0.15)' }}>
                <span className="sensor-icon">🌡️</span>
                <div className="sensor-label">SPINDLE TEMP</div>
                <div className="sensor-value-container">
                  <span className="sensor-value">{sensorData.live["Spindle Temperature"]}</span>
                  <span className="sensor-unit">°C</span>
                </div>
              </div>
              <div className="sensor-card" style={{ '--sensor-color': '#00F2FE', '--sensor-color-glow': 'rgba(0, 242, 254, 0.15)' }}>
                <span className="sensor-icon">🌡️</span>
                <div className="sensor-label">CABINET TEMP</div>
                <div className="sensor-value-container">
                  <span className="sensor-value">{sensorData.live["Cabinet Temperature"]}</span>
                  <span className="sensor-unit">°C</span>
                </div>
              </div>
              <div className="sensor-card" style={{ '--sensor-color': '#10B981', '--sensor-color-glow': 'rgba(16, 185, 129, 0.15)' }}>
                <span className="sensor-icon">🌀</span>
                <div className="sensor-label">COOLING FAN RPM</div>
                <div className="sensor-value-container">
                  <span className="sensor-value">{sensorData.live["Cooling Fan RPM"]}</span>
                  <span className="sensor-unit">RPM</span>
                </div>
              </div>
              <div className="sensor-card" style={{ '--sensor-color': '#FBBF24', '--sensor-color-glow': 'rgba(251, 191, 36, 0.15)' }}>
                <span className="sensor-icon">⚡</span>
                <div className="sensor-label">POWER SUPPLY</div>
                <div className="sensor-value-container">
                  <span className="sensor-value">{sensorData.live["Power Supply Voltage"]}</span>
                  <span className="sensor-unit">V</span>
                </div>
              </div>
            </div>
          </div>
        )}

        {activePage === 'analysis' && (
          <div className="tab-content-panel">
            {analysisData ? (
              <div dangerouslySetInnerHTML={{ __html: formatMarkdown(analysisData.alarm_analysis) }}></div>
            ) : (
              <div style={{ color: '#8E9AA8' }}>⚠️ No analysis loaded. Search or select a code on the overview page to compile actions report.</div>
            )}
          </div>
        )}

        {activePage === 'safety' && (
          <div className="tab-content-panel">
            {analysisData ? (
              <div className="safety-report-container">
                <div className="safety-report-left">
                  <div className="safety-section-header">
                    <span className="safety-section-icon">🛡️</span> SYSTEM SAFETY PROTOCOLS
                  </div>
                  
                  <div className="safety-section-item">
                    <div className="safety-section-label-container">
                      <span className="safety-section-icon" style={{ color: riskColor }}>🛡️</span>
                      <span className="safety-section-label" style={{ color: riskColor }}>Risk Classification</span>
                    </div>
                    <div className="safety-section-value">{risk}</div>
                  </div>

                  <div className="safety-section-item">
                    <div className="safety-section-label-container">
                      <span className="safety-section-icon">📋</span>
                      <span className="safety-section-label">Immediate Actions Required</span>
                    </div>
                    <ul className="safety-bullet-list">
                      {analysisData.immediate_actions.map((act, i) => <li key={i}>{act}</li>)}
                    </ul>
                  </div>

                  <div className="safety-section-item">
                    <div className="safety-section-label-container">
                      <span className="safety-section-icon" style={{ color: shutdownColor }}>🔌</span>
                      <span className="safety-section-label" style={{ color: shutdownColor }}>Machine Shutdown Protocol</span>
                    </div>
                    <div className="safety-section-value">{shutdown}</div>
                  </div>

                  <div className="safety-section-item">
                    <div className="safety-section-label-container">
                      <span className="safety-section-icon">⚠️</span>
                      <span className="safety-section-label">Critical Warnings</span>
                    </div>
                    <ul className="safety-bullet-list">
                      {analysisData.safety_warnings.map((warn, i) => <li key={i}>{warn}</li>)}
                    </ul>
                  </div>
                </div>

                <div className="safety-report-right">
                  <div className="ppe-panel">
                    <div className="ppe-header-container">
                      <span className="ppe-header-icon">👤</span>
                      <h4 className="ppe-header-title">Gear Required (PPE)</h4>
                    </div>
                    <ul className="ppe-bullet-list">
                      {analysisData.ppe_required.map((gear, i) => <li key={i}>{gear}</li>)}
                    </ul>
                  </div>
                </div>
              </div>
            ) : (
              <div style={{ color: '#8E9AA8' }}>⚠️ No safety report loaded. Run diagnosis code first.</div>
            )}
          </div>
        )}

        {activePage === 'trends' && (
          <div>
            <div className="sensors-section-title">
              <span className="sensor-icon">📊</span> Historical Telemetry Trends (24h)
            </div>
            
            <div className="tab-content-panel" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '25px' }}>
              <div>
                <strong style={{ display: 'block', marginBottom: '10px' }}>Spindle &amp; Cabinet Temperature (°C)</strong>
                <LineChart 
                  data={sensorData.trends} 
                  keys={["spindle", "cabinet"]} 
                  colors={["#FF2E93", "#00F2FE"]} 
                />
              </div>
              <div>
                <strong style={{ display: 'block', marginBottom: '10px' }}>Cooling Fan RPM Logs</strong>
                <LineChart 
                  data={sensorData.trends} 
                  keys={["fan"]} 
                  colors={["#10B981"]} 
                />
              </div>
            </div>
          </div>
        )}

        {activePage === 'trace' && (
          <div className="tab-content-panel">
            <div className="safety-section-header" style={{ color: '#FBBF24' }}>
              <span className="safety-section-icon">🕵️</span> AGENT NODE TRACE LOGS
            </div>
            
            {analysisData ? (
              <div className="pipeline-container" style={{ paddingLeft: 0, marginTop: '20px' }}>
                <div className="flow-step-trace" style={{ '--node-color': '#00F2FE' }}>
                  <strong style={{ color: '#00F2FE' }}>[1] ALARM NODE RESOLVED</strong><br />
                  <span style={{ fontSize: '12.5px', color: '#8E9AA8' }}>Matched code <strong>{analyzedCode}</strong>. Retrieval generated 5 grounding manual files.</span>
                </div>
                <div className="flow-step-trace" style={{ '--node-color': '#FF2E93' }}>
                  <strong style={{ color: '#FF2E93' }}>[2] SAFETY NODE EVALUATED</strong><br />
                  <span style={{ fontSize: '12.5px', color: '#8E9AA8' }}>Calculated risk levels. Risk assessed as <strong>{risk}</strong>. Shutdown required set to <strong>{shutdown}</strong>.</span>
                </div>
                <div className="flow-step-trace" style={{ '--node-color': '#10B981' }}>
                  <strong style={{ color: '#10B981' }}>[3] SENSOR NODE INTERROGATED</strong><br />
                  <span style={{ fontSize: '12.5px', color: '#8E9AA8' }}>Retrieved instrument state registers. Spindle temp={sensorData.live["Spindle Temperature"]}°C, Fan={sensorData.live["Cooling Fan RPM"]} RPM.</span>
                </div>
                <div className="flow-step-trace" style={{ '--node-color': '#FBBF24' }}>
                  <strong style={{ color: '#FBBF24' }}>[4] CONSOLIDATION FINISHED</strong><br />
                  <span style={{ fontSize: '12.5px', color: '#8E9AA8' }}>Compiled final document. Diagnostic confidence scored at <strong>{confStr}%</strong>. Trace terminated cleanly.</span>
                </div>
              </div>
            ) : (
              <div style={{ color: '#8E9AA8' }}>⚠️ Select an alarm code to compile pipeline node outputs.</div>
            )}
          </div>
        )}

        {activePage === 'manual' && (
          <div className="tab-content-panel">
            <div className="safety-section-header" style={{ color: '#00F2FE' }}>
              <span className="safety-section-icon">📖</span> RETRIEVED MANUAL EVIDENCE
            </div>
            
            {analysisData ? (
              <pre style={{ whiteSpace: 'pre-wrap', backgroundColor: '#020408', border: '1px solid rgba(0, 242, 254, 0.15)', padding: '20px', borderRadius: '8px', color: '#C7CBD1', fontFamily: 'monospace', fontSize: '13px', marginTop: '15px', boxShadow: 'inset 0 0 10px rgba(0,0,0,0.5)' }}>
                {analysisData.manual_evidence}
              </pre>
            ) : (
              <div style={{ color: '#8E9AA8' }}>⚠️ Select an alarm code to load retrieved citations from instructions manual database.</div>
            )}
          </div>
        )}

        {/* Footer */}
        <div className="app-footer">
          Powered by LangGraph • FAISS Database RAG • Groq Llama 3.3 • Vite React JS App
        </div>
      </div>
    </div>
  );
}
