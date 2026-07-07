'use client';
import ModuleDashboardView from '../components/ModuleDashboardView';

export default function InventoryDashboard() {
  return (
    <ModuleDashboardView
      module="inventory"
      title="Inventory & Line Fill Twin"
      subtitle="Network fill rate optimization, AutoStore hub draws, and automated dead-stock matching."
      icon="📦"
      domainName="Inventory Management"
    />
  );
}
