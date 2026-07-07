'use client';
import { useState, useEffect } from 'react';
import Link from 'next/link';

interface ModuleDashboardProps {
  module: string;
  title: string;
  subtitle: string;
  icon: string;
  domainName: string;
}

// Plain-English Supply-Chain Glossary & Tooltip Explanations
const KPI_GLOSSARY: Record<string, { label: string; explanation: string; unit: string }> = {
  // Supply Chain
  supplierDelayDays: {
    label: 'Supplier Delay',
    explanation: 'Average days vendor shipments are running behind promised delivery dates.',
    unit: 'days',
  },
  demandForecastAccuracy: {
    label: 'Demand Forecast Accuracy',
    explanation: '% match between predicted customer demand and actual orders received.',
    unit: '%',
  },
  orderCycleTime: {
    label: 'Order Cycle Time',
    explanation: 'Total days from customer order placement to warehouse shipment.',
    unit: 'days',
  },
  activeDisruptionAlerts: {
    label: 'Disruption Alerts',
    explanation: 'Active external weather, carrier strike, or supplier delay events flagged.',
    unit: 'count',
  },
  // Inventory
  lineFillRate: {
    label: 'Line Fill Rate',
    explanation: '% of customer order lines fulfilled immediately from stock on hand without backorders.',
    unit: '%',
  },
  stockoutRisk: {
    label: 'Stockout Risk',
    explanation: 'Probability that fast-moving items will run out within 48 hours.',
    unit: '%',
  },
  agingStockValue: {
    label: 'Aging / Slow Stock',
    explanation: 'Total dollar capital tied up in inventory unsold for > 270 days.',
    unit: '$',
  },
  returnRate: {
    label: 'Return Rate',
    explanation: '% of shipped orders returned by customers due to defect or error.',
    unit: '%',
  },
  // Logistics
  pendingDeliveries: {
    label: 'Pending Deliveries',
    explanation: 'Number of customer freight orders delayed in transit awaiting carrier slots.',
    unit: 'count',
  },
  onTimeDelivery: {
    label: 'On-Time Delivery',
    explanation: '% of freight shipments delivered on or before the committed date.',
    unit: '%',
  },
  carrierCapacity: {
    label: 'Carrier Capacity',
    explanation: 'Availability % of scheduled carrier trailers on assigned regional lanes.',
    unit: '%',
  },
  warehouseUtilization: {
    label: 'Warehouse Utilization',
    explanation: '% of physical warehouse storage racks and pallet slots occupied.',
    unit: '%',
  },
  // Procurement
  pendingVendorConfirmation: {
    label: 'Pending Confirmations',
    explanation: 'Number of Purchase Orders (POs) awaiting vendor acknowledgment.',
    unit: 'count',
  },
  openPOBacklog: {
    label: 'Open PO Backlog',
    explanation: 'Volume of active purchase orders awaiting vendor fulfillment.',
    unit: 'count',
  },
  vendorSLACompliance: {
    label: 'Vendor SLA Compliance',
    explanation: '% of supplier orders meeting contract lead times and pricing terms.',
    unit: '%',
  },
  costVariance: {
    label: 'Cost Variance',
    explanation: '% deviation between original contracted PO price and final invoiced price.',
    unit: '%',
  },
  // Warehouse Ops
  pickAccuracy: {
    label: 'Pick Accuracy',
    explanation: '% of order lines picked with 100% correct SKU and quantity.',
    unit: '%',
  },
  dockToStockTime: {
    label: 'Dock-to-Stock Time',
    explanation: 'Hours taken from truck unloading at dock to inventory put-away on shelf.',
    unit: 'hrs',
  },
  laborUtilization: {
    label: 'Labor Utilization',
    explanation: '% of warehouse staff shift hours spent actively picking/packing orders.',
    unit: '%',
  },
  equipmentDowntime: {
    label: 'Equipment Downtime',
    explanation: 'Total offline hours for AutoStore robotic cranes and conveyors.',
    unit: 'hrs',
  },
};

export default function ModuleDashboardView({
  module,
  title,
  subtitle,
  icon,
  domainName,
}: ModuleDashboardProps) {
  const [activeTab, setActiveTab] = useState<'ops' | 'recovery' | 'financial' | 'whatif'>('ops');
  const [currentTime, setCurrentTime] = useState('');
  const [state, setState] = useState<any>(null);
  const [manualValue, setManualValue] = useState<string>('');
  const [showTransparencyGuide, setShowTransparencyGuide] = useState(false);
  
  // Multi-Scenario & HITL Execution states
  const [selectedScenarios, setSelectedScenarios] = useState<Record<string, any>>({});
  const [issueTraces, setIssueTraces] = useState<Record<string, any[]>>({});
  const [issueExecStatus, setIssueExecStatus] = useState<Record<string, string>>({});
  const [issueErrors, setIssueErrors] = useState<Record<string, string>>({});

  // Chatbot state
  const [chatOpen, setChatOpen] = useState(false);
  const [chatInput, setChatInput] = useState('');
  const [chatLog, setChatLog] = useState<{ role: string; text: string }[]>([]);

  // What-If Simulator Levers
  const [wiTarget, setWiTarget] = useState(94);
  const [wiExpedite, setWiExpedite] = useState(0);
  const [wiXfer, setWiXfer] = useState(3);
  const [wiSub, setWiSub] = useState(false);
  const [wiProtect, setWiProtect] = useState(true);

  // Live Time clock
  useEffect(() => {
    const updateTime = () => {
      const d = new Date();
      setCurrentTime(d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) + ' ET');
    };
    updateTime();
    const timer = setInterval(updateTime, 1000);
    return () => clearInterval(timer);
  }, []);

  // 1-second Tick Polling loop
  useEffect(() => {
    const timer = setInterval(async () => {
      try {
        const res = await fetch('/api/tick', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ module }),
        });
        if (res.ok) {
          const data = await res.json();
          if (data && data.metrics) setState(data);
        }
      } catch {
        // file lock sync delayed
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [module]);

  // Propose Resolution (Generates 3 Scored Scenarios & Reasoning Trace via LangGraph)
  const handlePropose = async (issueId: string) => {
    setIssueErrors(prev => ({ ...prev, [issueId]: '' }));
    setIssueExecStatus(prev => ({ ...prev, [issueId]: 'PLANNING' }));

    try {
      const res = await fetch('/api/agent/resolve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ module, issueId, mode: 'PROPOSE' }),
      });
      const data = await res.json();
      if (!res.ok || data.error) {
        setIssueErrors(prev => ({ ...prev, [issueId]: data.error || 'Failed to generate resolution scenarios.' }));
      } else if (data.scenarios && data.scenarios.length > 0) {
        const rec = data.scenarios.find((s: any) => s.is_recommended) || data.scenarios[0];
        setSelectedScenarios(prev => ({ ...prev, [issueId]: rec }));
      }
    } catch {
      setIssueErrors(prev => ({ ...prev, [issueId]: 'Network error contacting AI agent. Please verify FastAPI backend is running.' }));
    }
    setIssueExecStatus(prev => ({ ...prev, [issueId]: '' }));
  };

  // Execute Step (Advances by exactly ONE tool call per click under HITL control)
  const handleAgentExecute = async (issueId: string, chosenScenario: any) => {
    setIssueErrors(prev => ({ ...prev, [issueId]: '' }));
    setIssueExecStatus(prev => ({ ...prev, [issueId]: 'EXECUTING' }));

    const planText = chosenScenario ? (chosenScenario.title || chosenScenario.summary) : '';

    try {
      const res = await fetch('/api/agent/resolve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          module,
          issueId,
          mode: 'EXECUTE',
          planText,
          selectedScenario: chosenScenario,
          selectedScenarioId: chosenScenario?.id,
        }),
      });

      const data = await res.json();

      if (!res.ok || data.error) {
        setIssueErrors(prev => ({ ...prev, [issueId]: data.error || 'Execution step failed.' }));
        setIssueExecStatus(prev => ({ ...prev, [issueId]: 'FAILED' }));
        return;
      }

      setIssueTraces(prev => ({ ...prev, [issueId]: data.toolTrace || [] }));

      if (data.status === 'FALLBACK') {
        setIssueErrors(prev => ({ ...prev, [issueId]: data.agentNote || 'The agent encountered an error and fell back.' }));
        setIssueExecStatus(prev => ({ ...prev, [issueId]: 'FAILED' }));
      } else if (data.status === 'AWAITING_NEXT_STEP') {
        setIssueExecStatus(prev => ({ ...prev, [issueId]: 'AWAITING_NEXT_STEP' }));
      } else {
        setIssueExecStatus(prev => ({ ...prev, [issueId]: 'COMPLETED' }));
      }
    } catch {
      setIssueErrors(prev => ({ ...prev, [issueId]: 'Network error executing step.' }));
      setIssueExecStatus(prev => ({ ...prev, [issueId]: 'FAILED' }));
    }
  };

  // Manual Override
  const handleManualResolve = async (issueId: string) => {
    if (!manualValue) return;
    await fetch('/api/issue/manual-resolve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ module, issueId, newValue: manualValue }),
    });
    setManualValue('');
  };

  // Physical Verification
  const handleVerify = async (issueId: string, decision: 'CONFIRMED' | 'REJECTED') => {
    await fetch('/api/issue/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ module, issueId, decision }),
    });
  };

  // Chatbot Ask
  const handleAskChatbot = async (queryText?: string) => {
    const q = queryText || chatInput;
    if (!q.trim()) return;
    setChatLog(prev => [...prev, { role: 'user', text: q }]);
    if (!queryText) setChatInput('');

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ module, question: q }),
      });
      const data = await res.json();
      setChatLog(prev => [...prev, { role: 'ai', text: data.answer || 'Read-only analyst completed query.' }]);
    } catch {
      setChatLog(prev => [...prev, { role: 'ai', text: 'Error contacting AI assistant. Verify FastAPI is online.' }]);
    }
  };

  // Compute What-If Simulation
  const baseFill = 84.6;
  const tGain = 8.5 * (1 - Math.exp(-wiXfer / 2.5)) * (wiProtect ? 0.82 : 1.0);
  const eGain = (wiExpedite / 50) * 10;
  const sGain = wiSub ? 4.5 : 0;
  const projectedFill = Math.min(99.4, baseFill + tGain + eGain + sGain);
  const projectedCost = wiXfer * 1.4 + wiExpedite + (wiSub ? 3.1 : 0);
  const gap = projectedFill - wiTarget;
  const isSafe = wiProtect && wiXfer <= 4;

  if (!state) {
    return (
      <div className="min-h-screen bg-[#F4F6FA] flex flex-col items-center justify-center p-6 text-[#0B1E3F]">
        <div className="w-12 h-12 rounded-xl bg-[#0B1E3F] text-white flex items-center justify-center text-xl font-bold animate-pulse mb-3">
          {icon}
        </div>
        <div className="font-mono text-sm font-semibold text-slate-700">Connecting to {domainName} Digital Twin...</div>
        <div className="text-xs text-slate-400 mt-1">Ingesting real-time state via FastMCP + JSON layer</div>
      </div>
    );
  }

  const activeIssues = (state.issues || []).filter((i: any) => i.status !== 'RESOLVED');

  return (
    <div className="min-h-screen bg-[#F4F6FA] text-[#0B1E3F] font-sans antialiased pb-20">
      {/* ============ TOPBAR ============ */}
      <header className="sticky top-0 z-50 bg-white/95 backdrop-blur-md border-b border-[#E5E9F0] shadow-sm px-6 py-3">
        <div className="max-w-7xl mx-auto flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#0B1E3F] to-[#15396b] flex items-center justify-center text-white text-xl shadow-sm">
              {icon}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <Link href="/" className="text-cyan-700 hover:text-cyan-800 text-xs font-semibold hover:underline">
                  Gateway
                </Link>
                <span className="text-slate-300 text-xs">/</span>
                <span className="font-bold text-sm tracking-tight text-[#0B1E3F]">{title}</span>
                <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-cyan-50 text-cyan-700 border border-cyan-200">
                  {domainName}
                </span>
              </div>
              <p className="text-xs text-[#64748B]">{subtitle}</p>
            </div>
          </div>

          {/* Center Tabs */}
          <div className="flex items-center bg-slate-100/90 p-1 rounded-xl border border-slate-200/80 self-start lg:self-center">
            <button
              onClick={() => setActiveTab('ops')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                activeTab === 'ops' ? 'bg-white text-[#0B1E3F] shadow-sm' : 'text-slate-600 hover:text-[#0B1E3F]'
              }`}
            >
              Operations &amp; Metrics
            </button>
            <button
              onClick={() => setActiveTab('recovery')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 ${
                activeTab === 'recovery' ? 'bg-white text-[#0B1E3F] shadow-sm' : 'text-slate-600 hover:text-[#0B1E3F]'
              }`}
            >
              <span>Disruption Recovery</span>
              {activeIssues.length > 0 && (
                <span className="bg-red-500 text-white text-[9.5px] px-1.5 py-0.2 rounded-full font-bold">
                  {activeIssues.length}
                </span>
              )}
            </button>
            <button
              onClick={() => setActiveTab('whatif')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                activeTab === 'whatif' ? 'bg-white text-[#0B1E3F] shadow-sm' : 'text-slate-600 hover:text-[#0B1E3F]'
              }`}
            >
              What-If Simulator
            </button>
            <button
              onClick={() => setActiveTab('financial')}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                activeTab === 'financial' ? 'bg-white text-[#0B1E3F] shadow-sm' : 'text-slate-600 hover:text-[#0B1E3F]'
              }`}
            >
              Financial ($ ROI)
            </button>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowTransparencyGuide(!showTransparencyGuide)}
              className="bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 px-3 py-1 rounded-lg text-xs font-semibold flex items-center gap-1.5 shadow-sm transition-all"
              title="Learn which components are Live System Actions vs Digital Twin Simulations"
            >
              <span>🔍</span>
              <span>Architecture Guide</span>
            </button>

            <div className="text-right hidden sm:block">
              <div className="text-[9.5px] uppercase tracking-wider text-[#94A3B8] font-bold">Live Telemetry</div>
              <div className="font-mono text-xs font-semibold text-[#0B1E3F]">{currentTime || '10:42:08 ET'}</div>
            </div>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              LIVE · mcube™
            </span>
          </div>
        </div>
      </header>

      {/* ============ ARCHITECTURE TRANSPARENCY BANNER ============ */}
      {showTransparencyGuide && (
        <div className="max-w-7xl mx-auto px-6 pt-4 animate-in fade-in duration-200">
          <div className="bg-white border-2 border-cyan-600 rounded-2xl p-5 shadow-md">
            <div className="flex items-start justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <span className="text-xl">🔍</span>
                <div>
                  <h3 className="font-bold text-sm text-[#0B1E3F]">System Transparency &amp; Component Classification</h3>
                  <p className="text-xs text-slate-500">
                    How this enterprise control tower separates real live AI execution from offline digital twin simulations:
                  </p>
                </div>
              </div>
              <button
                onClick={() => setShowTransparencyGuide(false)}
                className="text-slate-400 hover:text-slate-700 text-sm font-bold px-2"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs mt-3">
              {/* Green Box: Live Engine */}
              <div className="bg-emerald-50/80 border border-emerald-300 rounded-xl p-3.5">
                <div className="flex items-center gap-2 text-emerald-900 font-bold text-xs mb-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-600"></span>
                  <span>🟢 100% REAL / LIVE ENGINE COMPONENTS</span>
                </div>
                <ul className="space-y-1 text-emerald-950 text-[11.5px] leading-relaxed list-disc list-inside">
                  <li><b>LangGraph Multi-Agent Planner:</b> Runs real Gemini LLM calls, classifies issue category, and drafts 3 scored scenarios.</li>
                  <li><b>Human-In-The-Loop Approval:</b> Pauses physically at <code className="font-mono bg-white px-1 py-0.5 rounded">interrupt_before</code> gates, running 1 tool call per click.</li>
                  <li><b>FastMCP Subprocess Execution:</b> Real tool server dispatches via <code className="font-mono bg-white px-1 py-0.5 rounded">stdio</code> with sanitized inputs.</li>
                  <li><b>Dynamic Manual Override:</b> Updates real database JSON records with dataType validation.</li>
                  <li><b>Contextual Chatbot:</b> Real LangGraph read-only conversational assistant grounded in module context.</li>
                  <li><b>Immutable Audit Trail:</b> Append-only resolution logging with timestamps and before/after states.</li>
                </ul>
              </div>

              {/* Purple Box: Digital Twin Simulation */}
              <div className="bg-indigo-50/80 border border-indigo-300 rounded-xl p-3.5">
                <div className="flex items-center gap-2 text-indigo-900 font-bold text-xs mb-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-indigo-600"></span>
                  <span>🟣 DIGITAL TWIN SIMULATION &amp; VISUAL CONTEXT</span>
                </div>
                <ul className="space-y-1 text-indigo-950 text-[11.5px] leading-relaxed list-disc list-inside">
                  <li><b>1-Second Metric Drift (Tick):</b> Simulates realistic random walk and asymptotic drift without needing a live $10M SAP/Oracle ERP system.</li>
                  <li><b>What-If Simulator:</b> Mathematical sensitivity model computing fill rate and cost trade-offs based on operator slider inputs.</li>
                  <li><b>Live Rebalancing Legs:</b> Operational twin visualization showing truck dispatch and AutoStore transfer progress.</li>
                  <li><b>Financial Counterfactual Model:</b> Benchmark calculation estimating daily dollar loss avoided vs a zero-action baseline.</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ============ MAIN VIEW CONTAINER ============ */}
      <main className="max-w-7xl mx-auto px-6 pt-6">

        {/* ===== TAB 1: OPERATIONS & METRICS ===== */}
        {activeTab === 'ops' && (
          <div className="space-y-6">
            {/* Active Disruption Notification Banner */}
            {activeIssues.length > 0 && (
              <div className="bg-gradient-to-r from-amber-50 to-white border-l-4 border-amber-500 border border-amber-200/80 rounded-xl p-4 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="flex items-start gap-3">
                  <span className="text-2xl text-amber-600">⚠️</span>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-sm text-[#0B1E3F]">
                        Critical Threshold Breach Detected in {title}
                      </span>
                      <span className="text-[9.5px] font-mono font-bold bg-amber-200 text-amber-900 px-2 py-0.5 rounded-full">
                        🟢 LIVE BREACH DETECTED
                      </span>
                    </div>
                    <div className="text-xs text-slate-600 mt-0.5">
                      {activeIssues.length} active issue(s) require operational resolution. AI multi-scenario recovery staged.
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => setActiveTab('recovery')}
                  className="bg-[#0B1E3F] hover:bg-[#15396b] text-white text-xs font-semibold px-4 py-2 rounded-lg shadow-sm whitespace-nowrap transition-all"
                >
                  View Scenarios &amp; Recovery →
                </button>
              </div>
            )}

            {/* KPI Metric Strip */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-[#64748B]">Monitored Domain Telemetry</h2>
                  <span className="text-[9.5px] font-mono font-bold bg-indigo-100 text-indigo-800 border border-indigo-200 px-2 py-0.5 rounded-full">
                    🟣 DIGITAL TWIN 1s SYNC
                  </span>
                </div>
                <span className="text-[11px] text-slate-400 font-mono">Includes plain-English definitions</span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {Object.entries(state.metrics || {}).map(([key, metric]: any) => {
                  const isCrit =
                    metric.direction === 'higher_is_better'
                      ? metric.value <= metric.thresholds.critical
                      : metric.value >= metric.thresholds.critical;
                  
                  const glossary = KPI_GLOSSARY[key] || {
                    label: key,
                    explanation: 'Operational KPI monitored by control tower digital twin.',
                    unit: metric.unit,
                  };

                  return (
                    <div
                      key={key}
                      className={`rounded-xl border p-4 shadow-sm transition-all flex flex-col justify-between hover:shadow-md ${
                        isCrit ? 'bg-red-50/80 border-red-200 ring-1 ring-red-300' : 'bg-white border-[#E5E9F0] hover:border-slate-300'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-600 truncate max-w-[150px]">
                            {glossary.label}
                          </span>
                          <span
                            className={`text-[9.5px] font-mono px-2 py-0.5 rounded-full font-bold ${
                              isCrit ? 'bg-red-200/70 text-red-800' : 'bg-emerald-100 text-emerald-800'
                            }`}
                          >
                            {isCrit ? 'CRITICAL' : 'OPTIMAL'}
                          </span>
                        </div>

                        <div className="my-2">
                          <div className="font-mono text-3xl font-bold tracking-tight text-[#0B1E3F]">
                            {metric.value}{' '}
                            <span className="text-sm font-sans font-normal text-slate-500">{metric.unit}</span>
                          </div>
                        </div>

                        {/* Plain English Tooltip */}
                        <div className="bg-slate-50 border border-slate-200 rounded-lg p-2 text-[10.5px] text-slate-600 mt-1 leading-snug">
                          <span className="text-[9px] uppercase font-bold text-cyan-800 block mb-0.5">What this means:</span>
                          {glossary.explanation}
                        </div>
                      </div>

                      <div className="text-[10px] text-slate-500 flex justify-between border-t border-slate-100 pt-2 mt-2">
                        <span>Target: <b className="font-mono">{metric.thresholds.good}{metric.unit}</b></span>
                        <span className={isCrit ? 'text-red-600 font-semibold' : ''}>
                          Limit: {metric.direction === 'higher_is_better' ? '≤' : '≥'} {metric.thresholds.critical}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Active Issues & Dual-Path Resolution Section */}
            {activeIssues.length > 0 && (
              <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm">
                <div className="flex items-center justify-between mb-4 border-b border-slate-100 pb-3">
                  <div>
                    <div className="text-[10px] uppercase font-bold tracking-wider text-red-600">Action Gate</div>
                    <h3 className="text-base font-bold text-[#0B1E3F] flex items-center gap-2">
                      <span>⚠️</span> Active Issue Resolution ({activeIssues.length})
                    </h3>
                  </div>
                  <span className="text-xs text-slate-500">
                    Choose between Instant Manual Override or AI Multi-Scenario HITL Autonomy
                  </span>
                </div>

                {activeIssues.map((issue: any) => {
                  const trace = (issue.toolTrace && issue.toolTrace.length > 0) ? issue.toolTrace : issueTraces[issue.id] || [];
                  const hasTrace = trace.length > 0;
                  const errorMsg = issueErrors[issue.id];
                  const nextToolLabel = issue.nextTool || null;
                  const scenarios = issue.scenarios || [];
                  const activeScenario = selectedScenarios[issue.id] || (scenarios.length > 0 ? (scenarios.find((s: any) => s.is_recommended) || scenarios[0]) : null);

                  return (
                    <div key={issue.id} className="border border-red-200 rounded-xl p-5 mb-5 bg-slate-50/50">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
                        <div>
                          <div className="font-bold text-sm text-[#0B1E3F]">
                            Metric: <span className="font-mono text-red-600">{issue.metric}</span> breached threshold
                          </div>
                          <div className="text-xs text-slate-500 mt-0.5">
                            Current Value: <b className="font-mono text-red-600">{issue.currentValue}</b> | Critical Limit: <b className="font-mono">{issue.thresholdBreached}</b> | Detected: <span className="font-mono">{new Date(issue.detectedAt).toLocaleTimeString()}</span>
                          </div>
                        </div>
                        <span className="text-[10px] font-mono font-bold bg-red-100 text-red-700 px-2.5 py-1 rounded-full self-start">
                          SEVERITY: {issue.severity}
                        </span>
                      </div>

                      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                        {/* PATH A: Manual Override (Left - 4 Cols) */}
                        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-xl p-4 shadow-sm flex flex-col justify-between">
                          <div>
                            <div className="text-[9.5px] uppercase font-bold tracking-wider text-slate-400">Path A</div>
                            <h4 className="text-xs font-bold text-[#0B1E3F] mt-0.5 mb-1.5">Dynamic Manual Override</h4>
                            <p className="text-[11px] text-slate-500 mb-3">
                              Directly correct metric in the database. UI adapts per metric data type.
                            </p>

                            <div className="space-y-2">
                              {(() => {
                                const metricDef = state.metrics[issue.metric] || {};
                                const dataType = metricDef.dataType;

                                if (dataType === 'boolean') {
                                  return (
                                    <select
                                      className="border border-slate-300 rounded-lg px-3 py-2 w-full text-xs font-mono bg-white focus:outline-none focus:border-cyan-500"
                                      value={manualValue}
                                      onChange={(e) => setManualValue(e.target.value)}
                                    >
                                      <option value="">Select Boolean...</option>
                                      <option value="true">True</option>
                                      <option value="false">False</option>
                                    </select>
                                  );
                                }
                                return (
                                  <input
                                    type={dataType === 'number' ? 'number' : 'text'}
                                    className="border border-slate-300 rounded-lg px-3 py-2 w-full text-xs font-mono focus:outline-none focus:border-cyan-500"
                                    placeholder={`Enter new ${issue.metric} value`}
                                    value={manualValue}
                                    onChange={(e) => setManualValue(e.target.value)}
                                  />
                                );
                              })()}
                            </div>
                          </div>

                          <button
                            onClick={() => handleManualResolve(issue.id)}
                            className="w-full mt-3 bg-[#0B1E3F] hover:bg-[#15396b] text-white text-xs font-semibold py-2 rounded-lg transition-all"
                          >
                            Update Database Manually
                          </button>
                        </div>

                        {/* PATH B: Multi-Scenario AI Autonomy (Right - 8 Cols) */}
                        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                          <div className="text-[9.5px] uppercase font-bold tracking-wider text-cyan-700">Path B</div>
                          <div className="flex items-center justify-between mb-2">
                            <h4 className="text-xs font-bold text-[#0B1E3F]">
                              Multi-Scenario Agentic Autonomy (LangGraph + FastMCP)
                            </h4>
                            <span className="text-[10px] text-slate-400 font-mono">HITL gated</span>
                          </div>

                          {/* Initial Generate Scenarios Button */}
                          {(!issue.scenarios || issue.scenarios.length === 0) && issue.status !== 'AWAITING_VERIFICATION' && (
                            <div className="text-center py-4">
                              <p className="text-xs text-slate-600 mb-3">
                                LangGraph agent will analyze operational conditions, query context, and generate 3 distinct candidate resolution scenarios.
                              </p>
                              <button
                                onClick={() => handlePropose(issue.id)}
                                disabled={issueExecStatus[issue.id] === 'PLANNING'}
                                className="bg-cyan-700 hover:bg-cyan-800 disabled:bg-slate-300 text-white px-5 py-2.5 rounded-lg text-xs font-bold shadow transition-all inline-flex items-center gap-2"
                              >
                                {issueExecStatus[issue.id] === 'PLANNING' ? (
                                  <>
                                    <span className="w-3 h-3 rounded-full border-2 border-white border-t-transparent animate-spin"></span>
                                    <span>Formulating 3 Scored Scenarios...</span>
                                  </>
                                ) : (
                                  <span>✨ Propose Resolution Scenarios</span>
                                )}
                              </button>
                            </div>
                          )}

                          {/* Scenarios Comparison & Execution Card */}
                          {scenarios.length > 0 && issue.status !== 'AWAITING_VERIFICATION' && (
                            <div className="space-y-3">
                              <div className="text-[10.5px] font-bold uppercase tracking-wider text-slate-600 flex items-center justify-between">
                                <span>Candidate Scenarios (Choose one to execute):</span>
                                <button
                                  onClick={() => handlePropose(issue.id)}
                                  className="text-[10px] text-cyan-700 hover:underline"
                                >
                                  ↺ Re-solve
                                </button>
                              </div>

                              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                                {scenarios.map((sc: any, idx: number) => {
                                  const isSelected = activeScenario?.id === sc.id;
                                  return (
                                    <div
                                      key={idx}
                                      onClick={() => setSelectedScenarios(prev => ({ ...prev, [issue.id]: sc }))}
                                      className={`p-3 rounded-xl border cursor-pointer transition-all flex flex-col justify-between ${
                                        isSelected
                                          ? 'border-cyan-600 bg-cyan-50/60 shadow-sm ring-1 ring-cyan-600'
                                          : 'border-slate-200 bg-slate-50/50 hover:bg-white hover:border-slate-300'
                                      }`}
                                    >
                                      <div>
                                        <div className="flex items-center justify-between mb-1">
                                          <span className="text-[9.5px] font-mono font-bold text-slate-500">
                                            OPTION {idx + 1}
                                          </span>
                                          {sc.is_recommended && (
                                            <span className="text-[9px] font-bold bg-emerald-100 text-emerald-800 px-1.5 py-0.5 rounded font-mono">
                                              ★ RECOMMENDED
                                            </span>
                                          )}
                                        </div>
                                        <div className="font-bold text-xs text-[#0B1E3F] line-clamp-1">{sc.title}</div>
                                        <p className="text-[10.5px] text-slate-600 mt-1 line-clamp-2 leading-relaxed">
                                          {sc.summary}
                                        </p>
                                      </div>

                                      <div className="mt-2.5 pt-2 border-t border-slate-200/70 text-[10.5px] space-y-0.5">
                                        <div className="flex justify-between">
                                          <span className="text-slate-500">Recovery:</span>
                                          <b className="font-mono text-emerald-700">{sc.fill_rate_recovered}</b>
                                        </div>
                                        <div className="flex justify-between">
                                          <span className="text-slate-500">Cost:</span>
                                          <b className="font-mono text-slate-800">{sc.estimated_cost}</b>
                                        </div>
                                      </div>
                                    </div>
                                  );
                                })}
                              </div>

                              {/* Selected Plan Details & Action */}
                              {activeScenario && (
                                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 mt-3">
                                  <div className="flex items-center justify-between mb-2">
                                    <div className="font-bold text-xs text-[#0B1E3F]">
                                      Selected Strategy: <span className="text-cyan-800">{activeScenario.title}</span>
                                    </div>
                                    <span className="text-[10.5px] font-mono text-slate-500">
                                      Avoids <b className="text-emerald-700">{activeScenario.exposure_avoided}</b> exposure
                                    </span>
                                  </div>

                                  <div className="text-xs text-slate-700 mb-3 space-y-1">
                                    {activeScenario.plan_steps && activeScenario.plan_steps.map((st: any, i: number) => (
                                      <div key={i} className="flex items-start gap-1.5">
                                        <span className="font-mono font-bold text-cyan-700">{st.stepNumber || i + 1}.</span>
                                        <span>{st.description}</span>
                                        {st.intendedTool && (
                                          <span className="font-mono text-[10px] bg-white border border-slate-200 text-slate-600 px-1.5 py-0.2 rounded ml-auto">
                                            {st.intendedTool}()
                                          </span>
                                        )}
                                      </div>
                                    ))}
                                  </div>

                                  {/* Step-by-Step Approval Button */}
                                  {issue.status !== 'RESOLVED' && (
                                    <button
                                      onClick={() => handleAgentExecute(issue.id, activeScenario)}
                                      disabled={issueExecStatus[issue.id] === 'EXECUTING'}
                                      className="w-full bg-emerald-600 hover:bg-emerald-700 disabled:bg-slate-400 text-white text-xs font-bold py-2.5 rounded-lg shadow-sm transition-all flex items-center justify-center gap-2"
                                    >
                                      {issueExecStatus[issue.id] === 'EXECUTING' ? (
                                        <>
                                          <span className="w-3.5 h-3.5 rounded-full border-2 border-white border-t-transparent animate-spin"></span>
                                          <span>Executing FastMCP Tool Call...</span>
                                        </>
                                      ) : nextToolLabel ? (
                                        <span>Approve Next Step: <code className="font-mono text-white underline">{nextToolLabel}()</code></span>
                                      ) : (
                                        <span>Approve &amp; Stage Scenario (HITL Gate)</span>
                                      )}
                                    </button>
                                  )}
                                </div>
                              )}
                            </div>
                          )}

                          {/* Error Message */}
                          {errorMsg && (
                            <div className="bg-red-50 border border-red-200 text-red-800 text-xs p-3 rounded-lg mt-3">
                              <div className="font-bold">⚠️ Step Execution Alert</div>
                              <div>{errorMsg}</div>
                            </div>
                          )}

                          {/* Inline Execution Trace (FastMCP Inspector) */}
                          {hasTrace && (
                            <div className="bg-[#0B1E3F] border border-slate-700 rounded-xl p-4 mt-4 text-slate-100 shadow-inner">
                              <div className="text-[10px] font-bold uppercase tracking-wider text-cyan-300 mb-2.5 flex items-center justify-between">
                                <span>⚡ FastMCP Execution Trace ({trace.length} Steps)</span>
                                <span className="font-mono text-slate-400">stdio isolated</span>
                              </div>
                              <div className="space-y-2">
                                {trace.map((t: any, idx: number) => (
                                  <div key={idx} className="bg-slate-900/90 border border-slate-800 rounded-lg p-2.5 text-xs">
                                    <div className="flex items-center justify-between mb-1.5">
                                      <div className="flex items-center gap-2">
                                        <span className="font-mono text-cyan-400 font-bold">STEP {idx + 1}</span>
                                        <span className="font-mono text-slate-200">{t.toolName}()</span>
                                      </div>
                                      <span
                                        className={`text-[9.5px] font-mono px-2 py-0.5 rounded font-bold ${
                                          t.status === 'SUCCESS' ? 'bg-emerald-950 text-emerald-400 border border-emerald-800' : 'bg-red-950 text-red-400 border border-red-800'
                                        }`}
                                      >
                                        {t.status}
                                      </span>
                                    </div>
                                    {t.input && (
                                      <div className="mb-1">
                                        <div className="text-[9px] uppercase tracking-wider text-slate-500 font-bold">Input Payload</div>
                                        <pre className="text-[10.5px] font-mono text-cyan-200 bg-black/40 p-1.5 rounded overflow-x-auto">
                                          {JSON.stringify(t.input)}
                                        </pre>
                                      </div>
                                    )}
                                    {t.output && (
                                      <div>
                                        <div className="text-[9px] uppercase tracking-wider text-slate-500 font-bold">Output Trace</div>
                                        <pre className="text-[10.5px] font-mono text-slate-300 bg-black/40 p-1.5 rounded overflow-x-auto">
                                          {JSON.stringify(t.output)}
                                        </pre>
                                      </div>
                                    )}
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Physical Verification Gate */}
                          {issue.status === 'AWAITING_VERIFICATION' && (
                            <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 mt-3">
                              <h4 className="text-xs font-bold text-amber-900 mb-1 flex items-center gap-1.5">
                                <span>⚠️</span> Physical Action Awaiting Verification
                              </h4>
                              <p className="text-xs text-amber-800 mb-3">
                                The agent has staged tool dispatches. Please physically verify real-world completion (e.g. carrier loading, vendor dispatch) before closing the ticket.
                              </p>
                              <div className="flex gap-2">
                                <button
                                  onClick={() => handleVerify(issue.id, 'REJECTED')}
                                  className="flex-1 bg-white border border-slate-300 text-slate-700 text-xs font-bold py-2 rounded-lg hover:bg-slate-50"
                                >
                                  Reject (Not Completed)
                                </button>
                                <button
                                  onClick={() => handleVerify(issue.id, 'CONFIRMED')}
                                  className="flex-1 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold py-2 rounded-lg shadow"
                                >
                                  Confirm Verified
                                </button>
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Resolution History Log Table */}
            {state.resolvedHistory && state.resolvedHistory.length > 0 && (
              <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <div className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Audit Trail</div>
                    <h3 className="text-base font-bold text-[#0B1E3F]">Resolution History ({state.resolvedHistory.length})</h3>
                  </div>
                  <span className="text-xs text-slate-400 font-mono">Immutable Log</span>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500 font-bold uppercase tracking-wider text-[10px] bg-slate-50">
                        <th className="p-3">Timestamp</th>
                        <th className="p-3">Metric</th>
                        <th className="p-3">Mode</th>
                        <th className="p-3">Before ➔ After</th>
                        <th className="p-3">Strategy / Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {state.resolvedHistory.map((log: any, idx: number) => {
                        const timeStr = new Date(log.resolvedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
                        return (
                          <tr key={idx} className="hover:bg-slate-50/50">
                            <td className="p-3 font-mono text-slate-500">{timeStr}</td>
                            <td className="p-3 font-semibold text-[#0B1E3F]">{log.metric}</td>
                            <td className="p-3">
                              <span
                                className={`px-2 py-0.5 rounded text-[10px] font-bold font-mono ${
                                  log.mode.includes('AGENT') ? 'bg-cyan-100 text-cyan-800' : 'bg-slate-200 text-slate-700'
                                }`}
                              >
                                {log.mode}
                              </span>
                            </td>
                            <td className="p-3 font-mono">
                              <span className="text-red-500">{log.beforeValue}</span> ➔ <span className="text-emerald-600 font-bold">{log.afterValue}</span>
                            </td>
                            <td className="p-3 text-slate-600 max-w-xs truncate">{log.planText || log.note || 'Resolved successfully'}</td>
                          </tr>
                        );
                      }).reverse()}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ===== TAB 2: DISRUPTION RECOVERY & MULTI-SCENARIO ===== */}
        {activeTab === 'recovery' && (
          <div className="space-y-6">
            <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4 mb-5">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10.5px] uppercase font-bold tracking-wider text-cyan-700">Continuous Dynamic Optimizer</span>
                    <span className="text-[9px] font-mono font-bold bg-indigo-100 text-indigo-800 px-2 py-0.5 rounded-full border border-indigo-200">
                      🟣 DEMONSTRATIVE NETWORK SIMULATION
                    </span>
                  </div>
                  <h3 className="text-lg font-bold text-[#0B1E3F]">Active Network Rebalancing Operations</h3>
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                  <span className="font-mono text-xs text-emerald-700 font-semibold">Simulated re-solving every 90s</span>
                </div>
              </div>

              {/* Live Rebalancing Legs */}
              <div className="mb-6">
                <div className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-3 flex items-center justify-between">
                  <span>Live Rebalancing Transfer Legs</span>
                  <span className="text-[10px] text-slate-400 font-mono">Demonstrative Twin Telemetry</span>
                </div>
                <div className="space-y-2.5">
                  {[
                    { route: `${domainName} Hub → Houston Main DC`, sku: 'Critical Stock Draw · 18 units · ETA 4h', impact: '+$9.4K', status: 'EXECUTING' },
                    { route: 'Moore Austin → Houston Central', sku: 'Lateral Transfer · 40 units · Sender Credited', impact: '+$2.1K', status: 'EXECUTING' },
                    { route: `${domainName} Hub → San Antonio Depot`, sku: 'Buffer Replenishment · 12 units · ETA 6h', impact: '+$5.0K', status: 'STAGED' },
                    { route: 'Atlanta DC → New Orleans Branch', sku: 'Expedited Re-allocation · 22 units · ETA 8h', impact: '+$3.3K', status: 'STAGED' },
                    { route: 'Replenishment Re-timing Lane', sku: 'Inbound PO pulled forward 3 days', impact: 'Expedite avoided', status: 'QUEUED' }
                  ].map((leg, i) => (
                    <div key={i} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 bg-slate-50 border border-slate-200 rounded-xl">
                      <div>
                        <div className="font-bold text-xs text-[#0B1E3F]">{leg.route}</div>
                        <div className="text-[11px] text-slate-500">{leg.sku}</div>
                      </div>
                      <div className="flex items-center gap-3 self-end sm:self-center">
                        <span className="font-mono font-bold text-xs text-emerald-700">{leg.impact}</span>
                        <span
                          className={`text-[9.5px] font-mono px-2.5 py-0.5 rounded-full font-bold ${
                            leg.status === 'EXECUTING'
                              ? 'bg-emerald-100 text-emerald-800 animate-pulse border border-emerald-300'
                              : leg.status === 'STAGED'
                              ? 'bg-cyan-100 text-cyan-800'
                              : 'bg-slate-200 text-slate-600'
                          }`}
                        >
                          {leg.status}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Explainable Reasoning Trace */}
              <div>
                <div className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-3 flex items-center justify-between">
                  <span>mcube™ Agentic Core · 5-Step Explainable Reasoning Trace</span>
                  <span className="text-[9.5px] font-mono font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded">
                    🟢 REAL AGENT LOGIC
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
                  {[
                    { num: 1, title: 'Detect', text: 'ASN & POS ingest flags delay/breach across dependent branches.' },
                    { num: 2, title: 'Forecast', text: 'Demand model projects service level drop and financial exposure.' },
                    { num: 3, title: 'Generate', text: 'Permutates hub stock, lateral transfers, and carrier options.' },
                    { num: 4, title: 'Score', text: 'Calculates net cost, fill rate recovered, and sender credit incentives.' },
                    { num: 5, title: 'Recommend', text: 'Stages 3 distinct candidate plans for explicit human approval.' }
                  ].map(step => (
                    <div key={step.num} className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 flex flex-col justify-between">
                      <div>
                        <div className="w-6 h-6 rounded-full bg-[#0B1E3F] text-white flex items-center justify-center text-xs font-mono font-bold mb-2">
                          {step.num}
                        </div>
                        <div className="font-bold text-xs text-[#0B1E3F]">{step.title}</div>
                        <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">{step.text}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ===== TAB 3: WHAT-IF SIMULATOR ===== */}
        {activeTab === 'whatif' && (
          <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm">
            <div className="border-b border-slate-100 pb-4 mb-6">
              <div className="flex items-center gap-2">
                <span className="text-[10.5px] uppercase font-bold tracking-wider text-amber-700">What-If Scenario Simulator</span>
                <span className="text-[9px] font-mono font-bold bg-indigo-100 text-indigo-800 px-2 py-0.5 rounded-full border border-indigo-200">
                  🟣 DEMONSTRATIVE SENSITIVITY MATH MODEL
                </span>
              </div>
              <h3 className="text-lg font-bold text-[#0B1E3F]">Tune Recovery Levers &amp; Observe Live Trade-Offs</h3>
              <p className="text-xs text-slate-500 mt-1">
                Drag operational levers to simulate projected fill rate %, net expenditure $, and transfer safety in real time.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
              {/* Levers (Left - 7 Cols) */}
              <div className="lg:col-span-7 space-y-5">
                <div>
                  <div className="flex justify-between text-xs font-semibold text-[#0B1E3F] mb-1.5">
                    <span>Service Level Target (Line Fill Rate)</span>
                    <span className="font-mono text-cyan-700 font-bold">{wiTarget}%</span>
                  </div>
                  <input
                    type="range"
                    min={88}
                    max={99}
                    value={wiTarget}
                    onChange={(e) => setWiTarget(+e.target.value)}
                    className="w-full accent-cyan-700 cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs font-semibold text-[#0B1E3F] mb-1.5">
                    <span>Expedite Air/Freight Budget</span>
                    <span className="font-mono text-cyan-700 font-bold">${wiExpedite}K</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={50}
                    value={wiExpedite}
                    onChange={(e) => setWiExpedite(+e.target.value)}
                    className="w-full accent-cyan-700 cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-xs font-semibold text-[#0B1E3F] mb-1.5">
                    <span>Lateral Transfer Aggressiveness (Sister Branches)</span>
                    <span className="font-mono text-cyan-700 font-bold">{wiXfer} moves</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={6}
                    value={wiXfer}
                    onChange={(e) => setWiXfer(+e.target.value)}
                    className="w-full accent-cyan-700 cursor-pointer"
                  />
                </div>

                <div className="pt-2 border-t border-slate-100 space-y-2">
                  <label className="flex items-center gap-2.5 text-xs text-[#0B1E3F] font-semibold cursor-pointer">
                    <input
                      type="checkbox"
                      checked={wiSub}
                      onChange={(e) => setWiSub(e.target.checked)}
                      className="rounded accent-cyan-700 w-4 h-4"
                    />
                    <span>Allow compliant SKU substitution</span>
                  </label>

                  <label className="flex items-center gap-2.5 text-xs text-[#0B1E3F] font-semibold cursor-pointer">
                    <input
                      type="checkbox"
                      checked={wiProtect}
                      onChange={(e) => setWiProtect(e.target.checked)}
                      className="rounded accent-cyan-700 w-4 h-4"
                    />
                    <span>Protect sender branch safety stock (Incentive-Safe)</span>
                  </label>
                </div>
              </div>

              {/* Outcomes Visualizer (Right - 5 Cols) */}
              <div className="lg:col-span-5 bg-[#0B1E3F] rounded-2xl p-5 text-white flex flex-col justify-between shadow-lg">
                <div>
                  <div className="text-[10px] font-bold uppercase tracking-widest text-cyan-300">
                    Projected Outcome
                  </div>
                  <div className="font-mono text-4xl font-bold text-white mt-1">
                    {projectedFill.toFixed(1)}%
                  </div>
                  <div className="text-xs text-slate-300 mt-0.5">Projected Network Fill Rate</div>

                  {/* Meter Bar */}
                  <div className="w-full h-2 bg-white/20 rounded-full overflow-hidden my-3">
                    <div
                      className="h-full bg-gradient-to-r from-cyan-400 to-emerald-400 transition-all duration-300"
                      style={{ width: `${Math.min(100, projectedFill)}%` }}
                    ></div>
                  </div>

                  <div className="text-xs font-mono text-cyan-200">
                    {gap >= 0 ? `+${gap.toFixed(1)} pp vs Target` : `${gap.toFixed(1)} pp below Target`}
                  </div>

                  <div className="mt-4 pt-3 border-t border-white/10 space-y-2 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-300">Estimated Cost:</span>
                      <b className="font-mono text-white">${projectedCost.toFixed(1)}K</b>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-300">Transfers / Expedites:</span>
                      <b className="font-mono text-white">{wiXfer} / {wiExpedite > 0 ? Math.max(1, Math.round(wiExpedite / 8)) : 0}</b>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-300">Incentive Safe:</span>
                      <b className={`font-mono ${isSafe ? 'text-emerald-400' : 'text-amber-400'}`}>
                        {isSafe ? 'YES ✓' : 'CHECK CREDIT'}
                      </b>
                    </div>
                  </div>
                </div>

                {/* Verdict Badge */}
                <div
                  className={`mt-4 p-3 rounded-xl text-xs font-semibold ${
                    projectedFill >= wiTarget && projectedCost <= 18
                      ? 'bg-emerald-950/80 text-emerald-300 border border-emerald-700'
                      : projectedFill >= wiTarget
                      ? 'bg-amber-950/80 text-amber-300 border border-amber-700'
                      : 'bg-red-950/80 text-red-300 border border-red-700'
                  }`}
                >
                  {projectedFill >= wiTarget && projectedCost <= 18
                    ? `✓ Optimal balance: Hits ${wiTarget}% target at low net cost ($${projectedCost.toFixed(0)}K).`
                    : projectedFill >= wiTarget
                    ? `Meets target, but higher cost ($${projectedCost.toFixed(0)}K). Consider leaning on lateral transfers.`
                    : `Below ${wiTarget}% target by ${Math.abs(gap).toFixed(1)} pp. Increase transfer aggressiveness or expedite.`}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ===== TAB 4: FINANCIAL ($ ROI) ===== */}
        {activeTab === 'financial' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-white border border-[#E5E9F0] rounded-xl p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-[10.5px] uppercase font-bold tracking-wider text-slate-500">$ Saved Today</span>
                  <span className="text-[9px] font-mono font-bold bg-indigo-100 text-indigo-800 px-1.5 py-0.5 rounded">
                    🟣 SIMULATED
                  </span>
                </div>
                <div className="font-mono text-3xl font-bold text-emerald-600 mt-2">$486K</div>
                <div className="text-xs text-slate-500 mt-1">vs no-action baseline</div>
              </div>

              <div className="bg-white border border-[#E5E9F0] rounded-xl p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-[10.5px] uppercase font-bold tracking-wider text-slate-500">Cash Freed (Slow Stock)</span>
                  <span className="text-[9px] font-mono font-bold bg-indigo-100 text-indigo-800 px-1.5 py-0.5 rounded">
                    🟣 SIMULATED
                  </span>
                </div>
                <div className="font-mono text-3xl font-bold text-[#0B1E3F] mt-2">$1.9M</div>
                <div className="text-xs text-slate-500 mt-1">Redistributed this quarter</div>
              </div>

              <div className="bg-white border border-[#E5E9F0] rounded-xl p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-[10.5px] uppercase font-bold tracking-wider text-amber-700">$ at Risk Now</span>
                  <span className="text-[9px] font-mono font-bold bg-indigo-100 text-indigo-800 px-1.5 py-0.5 rounded">
                    🟣 SIMULATED
                  </span>
                </div>
                <div className="font-mono text-3xl font-bold text-amber-600 mt-2">$312K</div>
                <div className="text-xs text-slate-500 mt-1">Open exposure managed</div>
              </div>
            </div>

            {/* Counterfactual Card */}
            <div className="bg-gradient-to-br from-[#0B1E3F] to-[#15396b] rounded-2xl p-6 text-white shadow-md">
              <div className="flex items-center justify-between mb-1">
                <span className="text-[10px] font-bold uppercase tracking-widest text-amber-300">
                  Counterfactual Analysis · Today
                </span>
                <span className="text-[9px] font-mono font-bold bg-white/20 text-white px-2 py-0.5 rounded">
                  🟣 STATISTICAL BENCHMARK MODEL
                </span>
              </div>
              <h3 className="text-base font-bold mb-4">If Enterprise AI Control Tower Were Not Running</h3>

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-white/10 p-3.5 rounded-xl">
                  <div className="text-slate-300 text-xs">Stockout Events</div>
                  <div className="font-mono text-xl font-bold text-white mt-1">3 ➔ 14</div>
                </div>
                <div className="bg-white/10 p-3.5 rounded-xl">
                  <div className="text-slate-300 text-xs">Lost Sales</div>
                  <div className="font-mono text-xl font-bold text-white mt-1">$0 ➔ $186K</div>
                </div>
                <div className="bg-white/10 p-3.5 rounded-xl">
                  <div className="text-slate-300 text-xs">Expedite Freight</div>
                  <div className="font-mono text-xl font-bold text-white mt-1">$11K ➔ $74K</div>
                </div>
                <div className="bg-white/10 p-3.5 rounded-xl">
                  <div className="text-slate-300 text-xs">Net Daily Advantage</div>
                  <div className="font-mono text-xl font-bold text-emerald-400 mt-1">+$486K / Day</div>
                </div>
              </div>
            </div>
          </div>
        )}

      </main>

      {/* ============ FLOATING CHATBOT WIDGET ============ */}
      <div className="fixed bottom-6 right-6 z-50">
        {chatOpen && (
          <div className="bg-white border border-slate-200 shadow-2xl rounded-2xl w-88 sm:w-96 mb-3 flex flex-col overflow-hidden animate-in fade-in slide-in-from-bottom-4 duration-200">
            <div className="bg-[#0B1E3F] text-white p-3.5 flex justify-between items-center">
              <div>
                <div className="font-bold text-xs flex items-center gap-1.5">
                  <span>🤖</span> Operations Twin AI
                </div>
                <div className="text-[10px] text-emerald-300 font-mono">🟢 Real Gemini LLM · Read-Only Gated</div>
              </div>
              <button
                onClick={() => setChatOpen(false)}
                className="text-slate-300 hover:text-white text-base px-1.5"
              >
                ✕
              </button>
            </div>

            {/* Chat Body */}
            <div className="p-3.5 h-72 overflow-y-auto bg-slate-50 flex flex-col gap-2.5">
              {chatLog.length === 0 && (
                <div className="text-center my-auto p-4">
                  <div className="text-2xl mb-1">📊</div>
                  <div className="text-xs font-semibold text-slate-700">Ask about metrics, SOPs, or active breaches.</div>
                  <div className="text-[11px] text-slate-400 mt-1">Grounded in live database context.</div>
                  <div className="mt-3 flex flex-wrap gap-1.5 justify-center">
                    <button
                      onClick={() => handleAskChatbot('Explain the current active issues and risks')}
                      className="text-[10px] bg-white border border-slate-200 text-slate-600 px-2 py-1 rounded hover:bg-slate-100"
                    >
                      Explain active issues
                    </button>
                    <button
                      onClick={() => handleAskChatbot('What are the recommended recovery scenarios?')}
                      className="text-[10px] bg-white border border-slate-200 text-slate-600 px-2 py-1 rounded hover:bg-slate-100"
                    >
                      Compare scenarios
                    </button>
                  </div>
                </div>
              )}

              {chatLog.map((msg, i) => (
                <div
                  key={i}
                  className={`p-2.5 max-w-[85%] rounded-xl text-xs ${
                    msg.role === 'user'
                      ? 'bg-cyan-700 text-white self-end rounded-br-none'
                      : 'bg-white border border-slate-200 text-[#0B1E3F] self-start rounded-bl-none shadow-sm'
                  }`}
                >
                  {msg.text}
                </div>
              ))}
            </div>

            {/* Chat Input */}
            <div className="p-2.5 bg-white border-t border-slate-100 flex gap-2">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAskChatbot()}
                className="w-full border border-slate-200 rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:border-cyan-500"
                placeholder="Ask analyst assistant..."
              />
              <button
                onClick={() => handleAskChatbot()}
                className="bg-[#0B1E3F] hover:bg-[#15396b] text-white px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all"
              >
                Send
              </button>
            </div>
          </div>
        )}

        <button
          onClick={() => setChatOpen(!chatOpen)}
          className="bg-[#0B1E3F] hover:bg-[#15396b] text-white p-3.5 rounded-full shadow-xl flex items-center gap-2 text-xs font-bold transition-all border-2 border-white/20 ml-auto"
        >
          <span>💬</span>
          <span>Operations Twin AI</span>
        </button>
      </div>
    </div>
  );
}
