import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { InkOverlay } from '../theme/InkOverlay';

export const AppShell: React.FC = () => {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[var(--color-canvas)] text-[var(--color-text-primary)] flex">
      {/* Ink bleed transition canvas overlay */}
      <InkOverlay />

      {/* Main navigation sidebar */}
      <Sidebar
        isOpen={isMobileMenuOpen}
        onClose={() => setIsMobileMenuOpen(false)}
      />

      {/* Main content wrapper */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-[240px]">
        {/* Fixed header bar */}
        <Header onOpenMobileMenu={() => setIsMobileMenuOpen(true)} />

        {/* Route content outlet */}
        <main className="relative pt-14 flex-1 w-full bg-[var(--color-canvas)]">
          <div className="max-w-[1200px] mx-auto px-4 sm:px-6 w-full">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
};
