'use client';
import ModuleDashboardView from '../components/ModuleDashboardView';

export default function ProcurementDashboard() {
  return (
    <ModuleDashboardView
      module="procurement"
      title="Procurement & Sourcing Twin"
      subtitle="Vendor SLA compliance, Nordholt Fittings PO confirmations, and FX currency adjustments."
      icon="🧾"
      domainName="Procurement & Sourcing"
    />
  );
}
