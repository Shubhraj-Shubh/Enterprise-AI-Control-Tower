'use client';
import { useState, useEffect } from 'react';
import Link from 'next/link';

export default function Home() {
  const [resetStatus, setResetStatus] = useState('');
  const [currentTime, setCurrentTime] = useState('');

  useEffect(() => {
    const updateTime = () => {
      const d = new Date();
      setCurrentTime(d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) + ' ET');
    };
    updateTime();
    const timer = setInterval(updateTime, 1000);
    return () => clearInterval(timer);
  }, []);

  const handleReset = async () => {
    if (!confirm('Are you sure you want to reset all live databases to their master baseline state?')) return;
    
    setResetStatus('Resetting databases...');
    try {
      const res = await fetch('/api/reset', { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        setResetStatus('✓ Master Baseline Restored');
        setTimeout(() => setResetStatus(''), 3500);
      } else {
        setResetStatus('❌ Reset Failed');
      }
    } catch {
      setResetStatus('❌ Connection Error');
    }
  };

  const modules = [
    {
      id: 'supply-chain',
      name: 'Supply Chain',
      icon: '🌐',
      category: 'Network Operations',
      description: 'Monitors supplier delays, lead-free heater shipments, demand forecast accuracy, and external disruption signals.',
      kpis: ['Supplier Delay (Days)', 'Forecast Accuracy (%)', 'Active Disruption Alerts'],
      status: 'Active Monitoring',
      href: '/supply-chain'
    },
    {
      id: 'inventory',
      name: 'Inventory Management',
      icon: '📦',
      category: 'Stock & Fulfillment',
      description: 'Tracks network line fill rates, stockout exposure, safety stock levels, and automated lateral transfer candidates.',
      kpis: ['Line Fill Rate (%)', 'Stockout Risk Level', 'Cash in Slow Stock'],
      status: 'Active Monitoring',
      href: '/inventory'
    },
    {
      id: 'logistics',
      name: 'Logistics & Dispatch',
      icon: '🚚',
      category: 'Transportation',
      description: 'Oversees carrier capacity shortfalls, Midwest LTL re-routing, on-time delivery rates, and pending dispatches.',
      kpis: ['On-Time Delivery (%)', 'Pending Deliveries', 'Transit Variance (Days)'],
      status: 'Active Monitoring',
      href: '/logistics'
    },
    {
      id: 'procurement',
      name: 'Procurement & Sourcing',
      icon: '🧾',
      category: 'Vendor Relations',
      description: 'Tracks vendor confirmations, purchase order backlogs, FX rate currency adjustments, and invoice cost variance.',
      kpis: ['Pending Vendor Confirms', 'PO Backlog Volume', 'Invoice Variance ($)'],
      status: 'Active Monitoring',
      href: '/procurement'
    },
    {
      id: 'warehouse-ops',
      name: 'Warehouse Operations',
      icon: '🏭',
      category: 'Facility & DC',
      description: 'Supervises AutoStore pick accuracy, dock-to-stock turnaround, worker productivity, and critical equipment uptime.',
      kpis: ['Pick Accuracy (%)', 'Dock-to-Stock (Hrs)', 'Equipment Downtime'],
      status: 'Active Monitoring',
      href: '/warehouse-ops'
    }
  ];

  return (
    <div className="min-h-screen bg-[#F4F6FA] text-[#0B1E3F] font-sans antialiased pb-16">
      {/* ============ TOPBAR ============ */}
      <header className="sticky top-0 z-50 bg-white/95 backdrop-blur-md border-b border-[#E5E9F0] shadow-sm px-6 py-3.5">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#0B1E3F] to-[#15396b] flex items-center justify-center text-white font-black text-lg shadow-sm">
              CT
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-bold text-base tracking-tight text-[#0B1E3F]">Enterprise AI Control Tower</h1>
                <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-cyan-50 text-cyan-700 border border-cyan-200">
                  Digital Twin
                </span>
              </div>
              <p className="text-xs text-[#64748B]">Autonomous Supply-Chain Operations · Human-In-The-Loop Architecture</p>
            </div>
          </div>

          <div className="flex items-center gap-6">
            <div className="hidden lg:flex items-center gap-6 border-r border-[#E5E9F0] pr-6">
              <div>
                <div className="text-[9.5px] uppercase tracking-wider text-[#94A3B8] font-bold">System Time</div>
                <div className="font-mono text-xs font-semibold text-[#0B1E3F]">{currentTime || '10:42:08 ET'}</div>
              </div>
              <div>
                <div className="text-[9.5px] uppercase tracking-wider text-[#94A3B8] font-bold">Network Fill</div>
                <div className="font-mono text-xs font-semibold text-emerald-600">94.2%</div>
              </div>
              <div>
                <div className="text-[9.5px] uppercase tracking-wider text-[#94A3B8] font-bold">Execution Engine</div>
                <div className="font-mono text-xs font-semibold text-cyan-700">LangGraph + FastMCP</div>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                SYSTEM LIVE
              </span>

              <button
                onClick={handleReset}
                className="bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 px-3.5 py-1.5 rounded-lg text-xs font-semibold shadow-sm transition-all flex items-center gap-1.5"
                title="Restore all 5 module databases to clean master baseline"
              >
                <span>⟳</span> Reset Baseline
              </button>
            </div>
          </div>
        </div>
      </header>

      {resetStatus && (
        <div className="max-w-7xl mx-auto px-6 pt-4">
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold px-4 py-2.5 rounded-lg shadow-sm flex items-center justify-between">
            <span>{resetStatus}</span>
            <span className="text-[10px] text-emerald-600 font-mono">Master datasets synchronised</span>
          </div>
        </div>
      )}

      {/* ============ EXECUTIVE KPI STRIP ============ */}
      <section className="max-w-7xl mx-auto px-6 pt-6">
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white border border-[#E5E9F0] rounded-xl p-4 shadow-sm flex flex-col justify-between">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-[#64748B]">Orders Today</div>
            <div className="font-mono text-2xl font-bold text-[#0B1E3F] mt-2">8,420</div>
            <div className="text-[10.5px] text-emerald-600 font-semibold mt-1 flex items-center gap-1">
              <span>▲ 1.2%</span> <span className="text-[#94A3B8] font-normal">vs yesterday</span>
            </div>
          </div>

          <div className="bg-white border border-[#E5E9F0] rounded-xl p-4 shadow-sm flex flex-col justify-between">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-[#64748B]">Line Fill Rate</div>
            <div className="font-mono text-2xl font-bold text-[#0B1E3F] mt-2">94.2%</div>
            <div className="text-[10.5px] text-amber-600 font-semibold mt-1 flex items-center gap-1">
              <span>▼ 1.8pp</span> <span className="text-[#94A3B8] font-normal">7-day avg</span>
            </div>
          </div>

          <div className="bg-amber-50/70 border border-amber-200/80 rounded-xl p-4 shadow-sm flex flex-col justify-between">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-amber-800">Stockout Risks</div>
            <div className="font-mono text-2xl font-bold text-amber-700 mt-2">3 Modules</div>
            <div className="text-[10.5px] text-amber-700 font-medium mt-1 truncate">
              Gulf · Hughes-S · Midwest
            </div>
          </div>

          <div className="bg-red-50/70 border border-red-200/80 rounded-xl p-4 shadow-sm flex flex-col justify-between">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-red-800">$ at Risk Now</div>
            <div className="font-mono text-2xl font-bold text-red-700 mt-2">$312K</div>
            <div className="text-[10.5px] text-red-600 font-normal mt-1">
              Lost sales + expedite
            </div>
          </div>

          <div className="bg-white border border-[#E5E9F0] rounded-xl p-4 shadow-sm flex flex-col justify-between">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-[#64748B]">Cash in Slow Stock</div>
            <div className="font-mono text-2xl font-bold text-[#0B1E3F] mt-2">$4.8M</div>
            <div className="text-[10.5px] text-[#64748B] mt-1 font-normal">
              Aging &gt; 270 days
            </div>
          </div>

          <div className="bg-cyan-50/70 border border-cyan-200/80 rounded-xl p-4 shadow-sm flex flex-col justify-between">
            <div className="text-[10.5px] font-bold uppercase tracking-wider text-cyan-800">Agent Decisions</div>
            <div className="font-mono text-2xl font-bold text-cyan-700 mt-2">168 / hr</div>
            <div className="text-[10.5px] text-emerald-600 font-semibold mt-1">
              ● Closed-loop HITL
            </div>
          </div>
        </div>
      </section>

      {/* ============ MAIN MODULES GRID ============ */}
      <main className="max-w-7xl mx-auto px-6 pt-8">
        <div className="flex items-center justify-between mb-4">
          <div>
            <div className="text-[10.5px] uppercase font-bold tracking-wider text-cyan-700">Digital Twin Operations</div>
            <h2 className="text-xl font-bold text-[#0B1E3F]">Control Tower Domains</h2>
          </div>
          <span className="text-xs text-[#64748B]">Select a domain to inspect live telemetry &amp; resolve breaches</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {modules.map((m) => (
            <Link key={m.id} href={m.href} className="group">
              <div className="h-full bg-white border border-[#E5E9F0] hover:border-cyan-500/80 rounded-xl p-5 shadow-sm hover:shadow-md transition-all duration-200 flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between mb-3">
                    <div className="w-12 h-12 rounded-xl bg-slate-100/90 group-hover:bg-cyan-50 border border-slate-200/70 group-hover:border-cyan-200 flex items-center justify-center text-2xl transition-colors">
                      {m.icon}
                    </div>
                    <span className="text-[10px] font-bold font-mono tracking-wider px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 group-hover:bg-cyan-50 group-hover:text-cyan-700 transition-colors">
                      {m.category}
                    </span>
                  </div>

                  <h3 className="text-base font-bold text-[#0B1E3F] group-hover:text-cyan-700 transition-colors">
                    {m.name}
                  </h3>
                  <p className="text-xs text-[#64748B] mt-1.5 leading-relaxed line-clamp-2">
                    {m.description}
                  </p>

                  <div className="mt-4 pt-3 border-t border-slate-100">
                    <div className="text-[9.5px] uppercase font-bold tracking-wider text-[#94A3B8] mb-1.5">Monitored Telemetry</div>
                    <div className="flex flex-wrap gap-1.5">
                      {m.kpis.map((k, i) => (
                        <span key={i} className="text-[10.5px] font-mono px-2 py-0.5 bg-slate-50 border border-slate-200 rounded text-slate-700">
                          {k}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-cyan-700 group-hover:text-cyan-800">
                  <span className="flex items-center gap-1.5 text-slate-500 font-normal">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> 1s live sync
                  </span>
                  <span className="flex items-center gap-1 group-hover:translate-x-0.5 transition-transform">
                    Launch Console →
                  </span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </main>

      {/* ============ EXECUTIVE ARCHITECTURE & HITL VALUE ============ */}
      <section className="max-w-7xl mx-auto px-6 pt-10">
        <div className="bg-gradient-to-br from-[#0B1E3F] to-[#15396b] rounded-2xl p-7 text-white shadow-lg">
          <div className="text-[10px] uppercase font-bold tracking-widest text-cyan-300 mb-1">
            Enterprise Architecture Briefing
          </div>
          <h2 className="text-xl font-bold tracking-tight mb-2">
            The Middle Path: Escaping the Manual &amp; Black-Box Trap
          </h2>
          <p className="text-xs text-slate-300 max-w-3xl leading-relaxed mb-6">
            Adopting fully autonomous AI creates an untrusted &ldquo;black box&rdquo; that acts fast but lacks auditability. 
            The Enterprise AI Control Tower delivers the speed of LangGraph AI while retaining 100% human operational authority.
          </p>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-white/10 backdrop-blur-sm border border-white/10 rounded-xl p-4">
              <div className="text-amber-300 font-bold text-xs uppercase tracking-wider mb-1">
                1. Step-by-Step HITL Gates
              </div>
              <p className="text-xs text-slate-200 leading-relaxed">
                The agent halts at LangGraph <code className="font-mono text-cyan-200">interrupt_before</code> boundaries. Operators inspect tool payloads and approve each step individually.
              </p>
            </div>

            <div className="bg-white/10 backdrop-blur-sm border border-white/10 rounded-xl p-4">
              <div className="text-cyan-300 font-bold text-xs uppercase tracking-wider mb-1">
                2. BAmF Safety Validation
              </div>
              <p className="text-xs text-slate-200 leading-relaxed">
                Maker-Input-Checker pattern enforces Pydantic schema validation and automatic argument sanitization to prevent hallucinations.
              </p>
            </div>

            <div className="bg-white/10 backdrop-blur-sm border border-white/10 rounded-xl p-4">
              <div className="text-emerald-300 font-bold text-xs uppercase tracking-wider mb-1">
                3. FastMCP Subprocess Isolation
              </div>
              <p className="text-xs text-slate-200 leading-relaxed">
                Tools run in isolated <code className="font-mono text-cyan-200">stdio</code> subprocesses. Read-only chatbots are hard-isolated from mutating database operations.
              </p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}