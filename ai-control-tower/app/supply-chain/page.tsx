'use client';
import ModuleDashboardView from '../components/ModuleDashboardView';

export default function SupplyChainDashboard() {
  return (
    <ModuleDashboardView
      module="supply-chain"
      title="Supply Chain Network Twin"
      subtitle="Supplier delay forecasting, Rheem water heater disruptions, and dynamic replenishment re-timing."
      icon="🌐"
      domainName="Supply Chain"
    />
  );
}
