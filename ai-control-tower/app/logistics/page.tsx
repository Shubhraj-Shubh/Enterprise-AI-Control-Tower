'use client';
import ModuleDashboardView from '../components/ModuleDashboardView';

export default function LogisticsDashboard() {
  return (
    <ModuleDashboardView
      module="logistics"
      title="Logistics & Transportation Twin"
      subtitle="Midwest LTL capacity management, alternative carrier dispatch, and on-time delivery tracking."
      icon="🚚"
      domainName="Logistics & Dispatch"
    />
  );
}
