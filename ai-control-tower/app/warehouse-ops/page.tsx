'use client';
import ModuleDashboardView from '../components/ModuleDashboardView';

export default function WarehouseOpsDashboard() {
  return (
    <ModuleDashboardView
      module="warehouse-ops"
      title="Warehouse Operations Twin"
      subtitle="Chicago DC AutoStore throughput, pick accuracy optimization, and equipment uptime monitoring."
      icon="🏭"
      domainName="Warehouse Operations"
    />
  );
}
