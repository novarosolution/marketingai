"use client";

import { Drawer } from "@/components/ui/drawer";
import { Tabs, TabPanel } from "@/components/ui/tabs";
import { PanelSkeleton } from "@/components/ui/skeleton";
import type { RecordDetailTab } from "@/components/records/record-detail-primitives";

type TabDef = { id: RecordDetailTab; label: string; badge?: number };

type RecordDetailShellProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  testId: string;
  loading?: boolean;
  headerMeta?: React.ReactNode;
  headerActions?: React.ReactNode;
  footer?: React.ReactNode;
  tabs: TabDef[];
  activeTab: RecordDetailTab;
  onTabChange: (tab: RecordDetailTab) => void;
  panels: Partial<Record<RecordDetailTab, React.ReactNode>>;
};

/** Shared drawer shell — header, tabs, skeleton loading, tab panels. */
export function RecordDetailShell({
  open,
  onClose,
  title,
  subtitle,
  testId,
  loading,
  headerMeta,
  headerActions,
  footer,
  tabs,
  activeTab,
  onTabChange,
  panels,
}: RecordDetailShellProps) {
  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={title}
      subtitle={subtitle}
      testId={testId}
      footer={footer}
      headerMeta={headerMeta}
      headerActions={headerActions}
      width="max-w-xl"
    >
      {loading ? (
        <PanelSkeleton rows={8} />
      ) : (
        <>
          <Tabs
            tabs={tabs}
            value={activeTab}
            onChange={onTabChange}
            className="mb-4 w-full"
            aria-label="Record sections"
          />
          {tabs.map((tab) => (
            <TabPanel
              key={tab.id}
              id={`tab-${tab.id}`}
              labelledBy={`tab-${tab.id}`}
              hidden={activeTab !== tab.id}
            >
              {panels[tab.id]}
            </TabPanel>
          ))}
        </>
      )}
    </Drawer>
  );
}
